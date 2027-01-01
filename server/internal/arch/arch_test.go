package arch

import (
	"testing"
	"time"
)

func TestHandle(t *testing.T) {
	s := NewSource("t1")
	base := time.UnixMilli(1_800_000_000_000)
	lines := []string{
		`I (234) lap_arch: something`,
		`{"ev":"boot","inputs":[4],"pass_gap_ms":200,"min_lap_ms":2000}`,
		`{"ev":"start","car":3,"t_ms":12345,"frames":4,"span_ms":38}`,
		`{"ev":"stats","in":0,"frames":10}`,
		`{"ev":"lap","car":3,"lap":1,"t_ms":20579,"lap_ms":8234,"frames":3,"span_ms":30}`,
		`{"ev":"too_soon","car":3,"t_ms":21002,"after_ms":423,"frames":1}`,
		`{"ev":"lap","car":3`,
	}
	// arrival delays: the second crossing arrives 5 ms faster than the first
	recv := []time.Duration{0, 0, 250, 0, 245, 300, 0}
	var got []int64
	var walls []time.Time
	var boot string
	for i, l := range lines {
		tms := []int64{0, 0, 12345, 0, 20579, 21002, 0}[i]
		p, ok := s.Handle([]byte(l), base.Add(time.Duration(tms)*time.Millisecond+recv[i]*time.Millisecond))
		if ok {
			got = append(got, p.TMs)
			walls = append(walls, p.Wall)
			if boot == "" {
				boot = p.Boot
			} else if p.Boot != boot {
				t.Fatal("boot changed without a boot line")
			}
		}
	}
	if len(got) != 3 || got[0] != 12345 || got[1] != 20579 || got[2] != 21002 {
		t.Fatalf("crossings: %v", got)
	}
	// offset is the smallest delay seen so far: 250 ms, then 245 ms
	if d := walls[0].Sub(base.Add(12345 * time.Millisecond)); d != 250*time.Millisecond {
		t.Fatalf("first wall offset %v", d)
	}
	if d := walls[2].Sub(base.Add(21002 * time.Millisecond)); d != 245*time.Millisecond {
		t.Fatalf("later wall offset %v", d)
	}
	s.Handle([]byte(`{"ev":"boot"}`), base)
	p, _ := s.Handle([]byte(`{"ev":"start","car":1,"t_ms":5}`), base)
	if p.Boot == boot {
		t.Fatal("boot line did not start a new boot")
	}
}

func TestSeqDedup(t *testing.T) {
	s := NewSource("t1")
	now := time.Now()
	if _, ok := s.Handle([]byte(`{"ev":"pass","boot_id":"x","seq":1,"car":2,"t_ms":100}`), now); !ok {
		t.Fatal("first")
	}
	if _, ok := s.Handle([]byte(`{"ev":"pass","boot_id":"x","seq":1,"car":2,"t_ms":100}`), now); ok {
		t.Fatal("duplicate accepted")
	}
	if p, ok := s.Handle([]byte(`{"ev":"pass","boot_id":"x","seq":2,"car":2,"t_ms":9000}`), now); !ok || p.Boot != "x" {
		t.Fatal("next")
	}
	if p, ok := s.Handle([]byte(`{"ev":"pass","boot_id":"y","seq":1,"car":2,"t_ms":50}`), now); !ok || p.Boot != "y" {
		t.Fatal("new boot id resets seq")
	}
}

func TestResumeAcrossReconnect(t *testing.T) {
	base := time.UnixMilli(1_800_000_000_000)
	at := func(tms int64) time.Time { return base.Add(time.Duration(tms+20) * time.Millisecond) }
	s := NewSource("t1")
	p1, _ := s.Handle([]byte(`{"ev":"lap","car":1,"t_ms":10000}`), at(10000))
	s.NewBoot("") // the port closed and reopened
	p2, _ := s.Handle([]byte(`{"ev":"lap","car":1,"t_ms":18000}`), at(18000))
	if p2.Boot != p1.Boot {
		t.Fatal("same clock after a reconnect started a new boot")
	}
	s.NewBoot("")
	p3, _ := s.Handle([]byte(`{"ev":"lap","car":1,"t_ms":500}`), at(30000)) // it did reset
	if p3.Boot == p1.Boot {
		t.Fatal("a reset arch kept its old boot")
	}
	// a server restart: the last pass comes from the database
	r := NewSource("t1")
	r.Resume(p3.Boot, p3.Seq, p3.TMs, p3.Wall)
	if p, _ := r.Handle([]byte(`{"ev":"lap","car":1,"t_ms":8500}`), at(38000)); p.Boot != p3.Boot {
		t.Fatal("restart did not resume the boot")
	}
	// a boot line always means a new clock
	r.Handle([]byte(`{"ev":"boot"}`), at(40000))
	if p, _ := r.Handle([]byte(`{"ev":"lap","car":1,"t_ms":16500}`), at(46000)); p.Boot == p3.Boot {
		t.Fatal("boot line ignored")
	}
}

// A crossing sent long after it happened (the arch was offline) lands at the
// time it happened, and one sent twice across a server restart counts once.
func TestLateAndRestart(t *testing.T) {
	s := NewSource("a")
	s.Resume("x", 7, 1000, time.UnixMilli(1_799_999_996_000)) // the arch booted at ...995_000
	recv := time.UnixMilli(1_800_000_060_000)
	if _, ok := s.Handle([]byte(`{"boot_id":"x","seq":7,"car":2,"t_ms":1000,"sent_ms":61000}`), recv); ok {
		t.Fatal("crossing 7 counted twice")
	}
	p, ok := s.Handle([]byte(`{"boot_id":"x","seq":8,"car":2,"t_ms":5000,"sent_ms":6000}`), recv) // sent_ms is stale: MQTT itself sent it again
	if !ok || p.Wall.UnixMilli() != 1_800_000_000_000 {
		t.Fatalf("ok %v, wall %d", ok, p.Wall.UnixMilli())
	}
	if p, ok = s.Handle([]byte(`{"boot_id":"y","seq":1,"car":2,"t_ms":10,"sent_ms":60010}`), recv); !ok || p.Boot != "y" || p.Wall.UnixMilli() != 1_800_000_000_000 {
		t.Fatalf("new boot: ok %v, %+v", ok, p)
	}
}
