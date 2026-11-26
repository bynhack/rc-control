// Package sim is a fake finish-line arch: cars lapping a track, printed in the
// arch firmware's line format. It drives the server without hardware and is
// the ground truth the tests check the lap engine against.
package sim

import (
	"context"
	"fmt"
	"math/rand"
	"sort"
	"time"
)

type Car struct {
	Num      int
	BaseMs   int64 // typical lap
	JitterMs int64 // each lap is BaseMs +- JitterMs
}

type Config struct {
	Cars     []Car
	MissProb float64 // chance the arch misses a crossing
	Seed     int64
}

// DefaultCars are four cars on a small indoor track, numbered from first.
func DefaultCars(first int) []Car {
	return []Car{
		{Num: first, BaseMs: 7800, JitterMs: 500},
		{Num: first + 1, BaseMs: 8100, JitterMs: 600},
		{Num: first + 2, BaseMs: 8400, JitterMs: 700},
		{Num: first + 3, BaseMs: 9000, JitterMs: 900},
	}
}

// Crossing is one time a car crosses the line, on the arch's clock.
type Crossing struct {
	Car    int
	TMs    int64
	Missed bool // the arch didn't read it
}

// Generator produces crossings in time order, forever.
type Generator struct {
	cfg  Config
	rng  *rand.Rand
	next []Crossing // each car's next crossing
}

func NewGenerator(cfg Config, startMs int64) *Generator {
	g := &Generator{cfg: cfg, rng: rand.New(rand.NewSource(cfg.Seed))}
	for i, c := range cfg.Cars {
		// Staggered: the cars leave the grid about 400 ms apart.
		g.next = append(g.next, Crossing{Car: c.Num, TMs: startMs + int64(i)*400 + g.rng.Int63n(200)})
	}
	return g
}

func (g *Generator) Next() Crossing {
	sort.SliceStable(g.next, func(i, j int) bool { return g.next[i].TMs < g.next[j].TMs })
	c := g.next[0]
	c.Missed = g.cfg.MissProb > 0 && g.rng.Float64() < g.cfg.MissProb
	var car Car
	for _, k := range g.cfg.Cars {
		if k.Num == c.Car {
			car = k
		}
	}
	lap := car.BaseMs
	if car.JitterMs > 0 {
		lap += g.rng.Int63n(2*car.JitterMs+1) - car.JitterMs
	}
	g.next[0] = Crossing{Car: c.Car, TMs: c.TMs + lap}
	return c
}

// Line prints a crossing the way firmware/lap-arch does. The server reads
// only the crossing, so "start" for every car's first and "lap" after is
// enough; the lap fields are filled for a human reading the stream.
func Line(c Crossing, lap int, lapMs int64) []byte {
	if lap == 0 {
		return fmt.Appendf(nil, `{"ev":"start","car":%d,"t_ms":%d,"frames":3,"span_ms":32}`, c.Car, c.TMs)
	}
	return fmt.Appendf(nil, `{"ev":"lap","car":%d,"lap":%d,"t_ms":%d,"lap_ms":%d,"frames":3,"span_ms":32}`,
		c.Car, lap, c.TMs, lapMs)
}

// BootLine is what the arch prints when it starts.
func BootLine() []byte {
	return []byte(`{"ev":"boot","inputs":[4],"pass_gap_ms":200,"min_lap_ms":2000,"sim":true}`)
}

// Run plays the cars in real time and hands each line to out, until ctx ends.
func Run(ctx context.Context, cfg Config, out func([]byte)) {
	start := time.Now()
	out(BootLine())
	g := NewGenerator(cfg, 3000)
	laps := map[int]int{}
	last := map[int]int64{}
	for {
		c := g.Next()
		at := start.Add(time.Duration(c.TMs) * time.Millisecond)
		select {
		case <-ctx.Done():
			return
		case <-time.After(time.Until(at)):
		}
		if c.Missed {
			continue
		}
		n := 0
		var d int64
		if t, ok := last[c.Car]; ok {
			laps[c.Car]++
			n, d = laps[c.Car], c.TMs-t
		}
		last[c.Car] = c.TMs
		out(Line(c, n, d))
	}
}
