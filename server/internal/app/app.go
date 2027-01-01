// Package app is the venue server as one call: database, MQTT broker, fleet,
// discovery, arches and the web pages. cmd/rcserver runs it from a terminal,
// desktop/ runs it inside the Windows app.
package app

import (
	"context"
	"fmt"
	"log/slog"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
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

// Config is what the server is started with.
type Config struct {
	DB      string   // SQLite database file
	HTTP    string   // web address, ":8080"
	MQTT    string   // MQTT address, ":1883"
	Tracks  int      // number of tracks
	Arches  []string // id=track[:serial port]
	Sim     bool     // one simulated arch per track
	SimMiss float64  // simulated arch: chance of missing a crossing
	SimAuto bool     // with Sim: practice sessions back to back
	Ready   func()   // called once the web address is listening
	// NoDiscover keeps the server from answering devices that look for one
	// on the network: for a demo or a test beside the venue's real server,
	// which must not draw the venue's devices to itself.
	NoDiscover bool
	// Wrap, when set, goes around the web pages: the desktop app adds its
	// own few addresses with it.
	Wrap func(http.Handler) http.Handler
}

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

// DefaultDB is the database file in the user's settings folder
// (Application Support on a Mac, AppData\\Roaming on Windows).
func DefaultDB() string {
	dir, err := os.UserConfigDir()
	if err != nil {
		return "venue.db"
	}
	return filepath.Join(dir, "rc-control", "venue.db")
}

// Run runs the server until ctx ends or a part of it fails to start.
func Run(ctx context.Context, c Config) error {
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	dbPath, httpAddr, mqttAddr, tracks, arches := c.DB, c.HTTP, c.MQTT, c.Tracks, c.Arches
	simOn, simMiss, simAuto := c.Sim, c.SimMiss, c.SimAuto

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
	if err := fl.SetArchTrack(func(id string, track int) {
		if track == 0 {
			v.UnmapArch(id)
		} else if err := v.MapArch(id, track); err != nil {
			slog.Warn("arch not on a track", "id", id, "track", track, "err", err)
		}
	}); err != nil {
		return err
	}
	mqttPort, _ := strconv.Atoi(strings.TrimPrefix(portOf(mqttAddr), ":"))
	fl.SetRace(func(track, car int) *fleet.Race { return raceOf(v, track, car) })
	v.OnFlag(fl.KickInfo)
	go fl.RunInfo(ctx)
	httpPort, _ := strconv.Atoi(strings.TrimPrefix(portOf(httpAddr), ":"))
	if err := fl.SetFirmware(filepath.Join(filepath.Dir(dbPath), "firmware"), httpPort); err != nil {
		return fmt.Errorf("firmware folder: %w", err)
	}
	if c.NoDiscover {
		slog.Info("discovery off: devices will not find this server by themselves")
	} else if err := discover.Serve(ctx, httpPort, mqttPort, slog.Default().With("part", "discover")); err != nil {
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

	pages := web.Handler(v, st, fl, mqttPort)
	if c.Wrap != nil {
		pages = c.Wrap(pages)
	}
	srv := &http.Server{Addr: httpAddr, Handler: pages, ReadHeaderTimeout: 10 * time.Second}
	go func() {
		<-ctx.Done()
		sctx, c := context.WithTimeout(context.Background(), 3*time.Second)
		defer c()
		srv.Shutdown(sctx)
	}()
	slog.Info("web", "addr", httpAddr, "ops", "http://localhost"+portOf(httpAddr)+"/ops",
		"fleet", "http://localhost"+portOf(httpAddr)+"/fleet")
	// listen before serving, so a port that is taken is an error here and
	// Ready means the pages can be opened
	ln, err := net.Listen("tcp", httpAddr)
	if err != nil {
		return fmt.Errorf("web %s: %w", httpAddr, err)
	}
	if c.Ready != nil {
		c.Ready()
	}
	if err := srv.Serve(ln); err != nil && err != http.ErrServerClosed {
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
		EndMs: s.DeadlineMs, GreenMs: s.GreenMs}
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
