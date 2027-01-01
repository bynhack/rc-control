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
	"log/slog"
	"os"
	"os/signal"
	"strings"
	"syscall"

	"github.com/bynhack/rc-control/server/internal/app"
)

type archFlag []string

func (a *archFlag) String() string     { return strings.Join(*a, ",") }
func (a *archFlag) Set(s string) error { *a = append(*a, s); return nil }

func main() {
	var arches archFlag
	dbPath := flag.String("db", app.DefaultDB(), "SQLite database file")
	httpAddr := flag.String("http", ":8080", "web address (big screens and ops on the venue network)")
	mqttAddr := flag.String("mqtt", ":1883", "MQTT address; devices log in with the password given at provisioning")
	tracks := flag.Int("tracks", 2, "number of tracks")
	flag.Var(&arches, "arch", "arch id=track[:serial port], repeatable")
	simOn := flag.Bool("sim", false, "simulate one arch per track (sim1, sim2...), 4 cars each: 1-4, 5-8...")
	simMiss := flag.Float64("sim-miss", 0, "simulated arch: chance of missing a crossing")
	simAuto := flag.Bool("sim-auto", false, "with -sim: run 3-minute practice sessions back to back")
	noDiscover := flag.Bool("no-discover", false, "don't answer device discovery: for a test server beside the real one, so real devices don't come to it")
	flag.Parse()

	slog.SetDefault(slog.New(slog.NewTextHandler(os.Stderr, &slog.HandlerOptions{Level: slog.LevelInfo})))
	ctx, cancel := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer cancel()
	if err := app.Run(ctx, app.Config{DB: *dbPath, HTTP: *httpAddr, MQTT: *mqttAddr, Tracks: *tracks, Arches: arches,
		Sim: *simOn, SimMiss: *simMiss, SimAuto: *simAuto, NoDiscover: *noDiscover}); err != nil {
		slog.Error("rcserver", "err", err)
		os.Exit(1)
	}
}
