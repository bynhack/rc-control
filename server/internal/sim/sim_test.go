package sim

import (
	"testing"
	"time"

	"github.com/bynhack/rc-control/server/internal/arch"
	"github.com/bynhack/rc-control/server/internal/timing"
)

// Two tracks, four cars each, 30 laps: the lap engine, fed through the arch
// line parser, must give exactly the generator's lap times. With missed
// crossings, a missed crossing merges two laps into one, as it would at the
// track.
func TestTwoTracksAgainstGroundTruth(t *testing.T) {
	for _, miss := range []float64{0, 0.05} {
		for track, first := range []int{1, 5} {
			cfg := Config{Cars: DefaultCars(first), MissProb: miss, Seed: int64(42 + track)}
			checkTrack(t, cfg, 30)
		}
	}
}

func checkTrack(t *testing.T, cfg Config, laps int) {
	t.Helper()
	g := NewGenerator(cfg, 3000)
	src := arch.NewSource("sim")
	t0 := time.Date(2026, 11, 18, 14, 0, 0, 0, time.UTC)
	var entries []timing.Entry
	for _, c := range cfg.Cars {
		entries = append(entries, timing.Entry{Car: c.Num, Driver: "d"})
	}
	s := timing.New(timing.Config{Kind: timing.Practice, MinLap: 2 * time.Second}, entries)
	s.Start(t0)
	src.Handle(BootLine(), t0)

	// ground truth: per car, the lap times between crossings the arch read
	want := map[int][]int64{}
	lastRead := map[int]int64{}
	crossings := map[int]int{}
	lapNo := map[int]int{}
	for {
		c := g.Next()
		crossings[c.Car]++
		done := true
		for _, k := range cfg.Cars {
			if crossings[k.Num] <= laps+1 {
				done = false
			}
		}
		if done {
			break
		}
		if c.Missed || crossings[c.Car] > laps+1 {
			continue
		}
		recv := t0.Add(time.Duration(c.TMs)*time.Millisecond + 30*time.Millisecond)
		n := 0
		var d int64
		if prev, ok := lastRead[c.Car]; ok {
			d = c.TMs - prev
			want[c.Car] = append(want[c.Car], d)
			lapNo[c.Car]++
			n = lapNo[c.Car]
		}
		lastRead[c.Car] = c.TMs
		p, ok := src.Handle(Line(c, n, d), recv)
		if !ok {
			t.Fatalf("line not read: %s", Line(c, n, d))
		}
		s.Apply(p)
	}

	for _, st := range s.Standings() {
		w := want[st.Car]
		if len(st.Laplist) != len(w) {
			t.Fatalf("miss=%v car %d: %d laps, want %d", cfg.MissProb, st.Car, len(st.Laplist), len(w))
		}
		var best int64
		for i, l := range st.Laplist {
			if l.Ms != w[i] {
				t.Fatalf("miss=%v car %d lap %d: %d ms, want %d", cfg.MissProb, st.Car, i+1, l.Ms, w[i])
			}
			if best == 0 || w[i] < best {
				best = w[i]
			}
		}
		if st.BestMs != best {
			t.Fatalf("car %d best %d, want %d", st.Car, st.BestMs, best)
		}
		if cfg.MissProb == 0 && len(w) != laps {
			t.Fatalf("car %d: %d laps without misses, want %d", st.Car, len(w), laps)
		}
	}
	// standings sorted by best lap
	st := s.Standings()
	for i := 1; i < len(st); i++ {
		if st[i].BestMs < st[i-1].BestMs {
			t.Fatalf("order: %+v", st)
		}
	}
}
