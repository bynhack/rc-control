// rcserver is the venue server: lap timing, sessions and the big screens.
//
//	rcserver -arch t1=1:/dev/cu.usbmodem1101    an arch on USB, on track 1
//	rcserver -arch t2=2                          an arch over MQTT (rc/arch/t2/...)
//	rcserver -sim                                two simulated arches, 4 cars each
//
// The database lives outside the repository, in the user's Application
// Support folder, unless -db says otherwise.
package main

import (
	"context"
	"flag"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/bynhack/rc-control/server/internal/arch"
	"github.com/bynhack/rc-control/server/internal/broker"
	"github.com/bynhack/rc-control/server/internal/discover"
	"github.com/bynhack/rc-control/server/internal/fleet"
	"github.com/bynhack/rc-control/server/internal/sim"
	"github.com/bynhack/rc-control/server/internal/store"
	"github.com/bynhack/rc-control/server/internal/timing"
	"github.com/bynhack/rc-control/server/internal/venue"
	"github.com/bynhack/rc-control/server/internal/web"
)

type archFlag []string

func (a *archFlag) String() string     { return strings.Join(*a, ",") }
func (a *archFlag) Set(s string) error { *a = append(*a, s); return nil }

// parseArch reads "id=track" or "id=track:/dev/path".
func parseArch(s string) (id string, track int, path string, err error) {
	id, rest, ok := strings.Cut(s, "=")
	if !ok || id == "" {
		return "", 0, "", fmt.Errorf("-arch %q: want id=track[:serial port]", s)
	}
	tr, path, _ := strings.Cut(rest, ":")
	track, err = strconv.Atoi(tr)
	if err != nil || track < 1 {
		return "", 0, "", fmt.Errorf("-arch %q: bad track", s)
	}
	return id, track, path, nil
}

func defaultDB() string {
	dir, err := os.UserConfigDir()
	if err != nil {
		return "venue.db"
	}
	return filepath.Join(dir, "rc-control", "venue.db")
}

func main() {
	var arches archFlag
	dbPath := flag.String("db", defaultDB(), "SQLite database file")
	httpAddr := flag.String("http", ":8080", "web address (big screens and ops on the venue network)")
	mqttAddr := flag.String("mqtt", ":1883", "MQTT address; devices log in with the password given at provisioning")
	tracks := flag.Int("tracks", 2, "number of tracks")
	flag.Var(&arches, "arch", "arch id=track[:serial port], repeatable")
	simOn := flag.Bool("sim", false, "simulate one arch per track (sim1, sim2...), 4 cars each: 1-4, 5-8...")
	simMiss := flag.Float64("sim-miss", 0, "simulated arch: chance of missing a crossing")
	simAuto := flag.Bool("sim-auto", false, "with -sim: run 3-minute practice sessions back to back")
	flag.Parse()

	slog.SetDefault(slog.New(slog.NewTextHandler(os.Stderr, &slog.HandlerOptions{Level: slog.LevelInfo})))
	if err := run(*dbPath, *httpAddr, *mqttAddr, *tracks, arches, *simOn, *simMiss, *simAuto); err != nil {
		slog.Error("rcserver", "err", err)
		os.Exit(1)
	}
}

func run(dbPath, httpAddr, mqttAddr string, tracks int, arches []string, simOn bool, simMiss float64, simAuto bool) error {
	ctx, cancel := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer cancel()

	st, err := store.Open(dbPath)
	if err != nil {
		return fmt.Errorf("database %s: %w", dbPath, err)
	}
	defer st.Close()
	if err := st.EnsureTracks(tracks); err != nil {
		return err
	}
	v, err := venue.New(st, nil)
	if err != nil {
		return err
	}
	slog.Info("database", "path", dbPath)

	var br *broker.Broker
	fl := fleet.New(st, func(topic string, payload []byte) error { return br.Publish(topic, payload) })
	br, err = broker.Start(mqttAddr, fl, fleet.MayPublish, fleet.MaySubscribe, slog.Default().With("part", "mqtt"))
	if err != nil {
		return fmt.Errorf("mqtt %s: %w", mqttAddr, err)
	}
	defer br.Close()
	if err := br.OnArch(v.ArchLine); err != nil {
		return err
	}
	if err := br.OnDevice(fl.Message); err != nil {
		return err
	}
	mqttPort, _ := strconv.Atoi(strings.TrimPrefix(portOf(mqttAddr), ":"))
	fl.SetRace(func(track, car int) *fleet.Race { return raceOf(v, track, car) })
	go fl.RunInfo(ctx)
	httpPort, _ := strconv.Atoi(strings.TrimPrefix(portOf(httpAddr), ":"))
	if err := discover.Serve(ctx, httpPort, mqttPort, slog.Default().With("part", "discover")); err != nil {
		slog.Warn("discovery off: P4s will need the address typed in", "port", discover.Port, "err", err)
	}

	for _, a := range arches {
		id, track, path, err := parseArch(a)
		if err != nil {
			return err
		}
		if err := v.MapArch(id, track); err != nil {
			return fmt.Errorf("-arch %s: %w", a, err)
		}
		if path != "" {
			src := v.Source(id)
			go arch.ReadSerial(ctx, path, src, func(line []byte) { v.ArchLine(id, line) })
		}
		slog.Info("arch", "id", id, "track", track, "serial", path)
	}

	if simOn {
		for t := 1; t <= tracks; t++ {
			id := fmt.Sprintf("sim%d", t)
			if err := v.MapArch(id, t); err != nil {
				return err
			}
			cfg := sim.Config{Cars: sim.DefaultCars(4*(t-1) + 1), MissProb: simMiss, Seed: time.Now().UnixNano() + int64(t)}
			topic := "rc/arch/" + id + "/line"
			go sim.Run(ctx, cfg, func(line []byte) {
				if err := br.Publish(topic, line); err != nil {
					slog.Warn("sim publish", "err", err)
				}
			})
			if simAuto {
				go autoSessions(ctx, v, t, cfg.Cars)
			}
		}
		slog.Info("simulated arches running", "tracks", tracks, "miss", simMiss, "auto", simAuto)
	}

	go func() {
		tick := time.NewTicker(250 * time.Millisecond)
		defer tick.Stop()
		for {
			select {
			case <-ctx.Done():
				return
			case <-tick.C:
				v.Tick()
			}
		}
	}()

	srv := &http.Server{Addr: httpAddr, Handler: web.Handler(v, st, fl, mqttPort), ReadHeaderTimeout: 10 * time.Second}
	go func() {
		<-ctx.Done()
		sctx, c := context.WithTimeout(context.Background(), 3*time.Second)
		defer c()
		srv.Shutdown(sctx)
	}()
	slog.Info("web", "addr", httpAddr, "ops", "http://localhost"+portOf(httpAddr)+"/ops",
		"fleet", "http://localhost"+portOf(httpAddr)+"/fleet")
	if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
		return err
	}
	return nil
}

// raceOf is a car's place in its track's current session, for its P4.
func raceOf(v *venue.Venue, track, car int) *fleet.Race {
	snap, err := v.Snapshot(track)
	if err != nil || snap.Session == nil {
		return nil
	}
	s := snap.Session
	r := &fleet.Race{Session: s.Name, State: string(s.State), Of: len(snap.Standings), BestAllMs: snap.BestMs,
		EndMs: s.DeadlineMs}
	if r.Session == "" {
		r.Session = string(s.Kind)
	}
	for _, st := range snap.Standings {
		if st.Car == car {
			r.Laps, r.LastMs, r.BestMs, r.Pos = st.Laps, st.LastMs, st.BestMs, st.Pos
			return r
		}
	}
	return nil // not in this session
}

func portOf(addr string) string {
	if i := strings.LastIndex(addr, ":"); i >= 0 {
		return addr[i:]
	}
	return ""
}

var simDrivers = []string{"小明", "阿杰", "Lily", "老王", "小美", "大卫", "思思", "Kevin"}

// autoSessions keeps a practice session running on a track, for demos and
// for leaving the big screen up during a soak test.
func autoSessions(ctx context.Context, v *venue.Venue, track int, cars []sim.Car) {
	for ctx.Err() == nil {
		snap, err := v.Snapshot(track)
		if err == nil {
			s := snap.Session
			idle := s == nil || s.State == timing.Finished || s.State == timing.Aborted
			if idle && (s == nil || time.Since(time.UnixMilli(s.FinishedMs)) > 20*time.Second) {
				var entries []timing.Entry
				for _, c := range cars {
					entries = append(entries, timing.Entry{Car: c.Num, Driver: simDrivers[(c.Num-1)%len(simDrivers)]})
				}
				if _, err := v.CreateSession(track, venue.NewSession{Kind: timing.Practice, DurationS: 180,
					Entries: entries, Start: true}); err != nil {
					slog.Warn("auto session", "track", track, "err", err)
				}
			}
		}
		select {
		case <-ctx.Done():
		case <-time.After(2 * time.Second):
		}
	}
}
