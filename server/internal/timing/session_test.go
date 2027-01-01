package timing

import (
	"testing"
	"time"
)

var t0 = time.Date(2026, 11, 18, 14, 0, 0, 0, time.UTC)

// pass at arch time t (ms); the arch clock starts at t0 - 100 s.
func pass(car int, t int64) Pass {
	return Pass{Arch: "a", Boot: "b1", Car: car, TMs: t, Wall: t0.Add(time.Duration(t-100000) * time.Millisecond)}
}

func practice(entries ...Entry) *Session {
	s := New(Config{Kind: Practice, MinLap: 2 * time.Second}, entries)
	s.Start(t0)
	return s
}

func TestLapsAndBest(t *testing.T) {
	s := practice(Entry{1, "A"}, Entry{2, "B"})
	want := []EventKind{EvStart, EvLap, EvTooSoon, EvLap, EvLap}
	got := []Event{
		s.Apply(pass(1, 101000)),
		s.Apply(pass(1, 109000)), // 8000
		s.Apply(pass(1, 110000)), // 1000: too soon
		s.Apply(pass(1, 116500)), // 7500
		s.Apply(pass(1, 124500)), // 8000
	}
	for i, e := range got {
		if e.Kind != want[i] {
			t.Fatalf("event %d: %s, want %s", i, e.Kind, want[i])
		}
	}
	if got[1].Ms != 8000 || got[3].Ms != 7500 || !got[3].PersonalBest || !got[3].SessionBest || got[4].PersonalBest {
		t.Fatalf("lap events wrong: %+v", got)
	}
	st := s.Standings()
	if st[0].Car != 1 || st[0].Laps != 3 || st[0].BestMs != 7500 || st[0].BestLap != 2 || st[0].LastMs != 8000 || st[0].TotalMs != 23500 {
		t.Fatalf("standing: %+v", st[0])
	}
	if st[1].Car != 2 || st[1].Started || st[1].Laps != 0 {
		t.Fatalf("car 2: %+v", st[1])
	}
}

func TestEntriesAndOpen(t *testing.T) {
	s := practice(Entry{1, "A"})
	if e := s.Apply(pass(5, 101000)); e.Kind != EvIgnored {
		t.Fatalf("car not entered: %s", e.Kind)
	}
	o := New(Config{Kind: Practice, Open: true}, nil)
	o.Start(t0)
	if e := o.Apply(pass(5, 101000)); e.Kind != EvStart {
		t.Fatalf("open session: %s", e.Kind)
	}
	if len(o.Entries()) != 1 || o.Entries()[0].Car != 5 {
		t.Fatalf("open entries: %+v", o.Entries())
	}
}

func TestBeforeStartAndScheduled(t *testing.T) {
	s := New(Config{Kind: Practice}, []Entry{{1, "A"}})
	if e := s.Apply(pass(1, 101000)); e.Kind != EvIgnored {
		t.Fatal("scheduled session counted a pass")
	}
	s.Start(t0.Add(5 * time.Second))
	if e := s.Apply(pass(1, 104000)); e.Kind != EvIgnored {
		t.Fatal("pass before the green flag counted")
	}
	if e := s.Apply(pass(1, 106000)); e.Kind != EvStart {
		t.Fatal("first pass after green")
	}
}

func TestPracticeOrderAndGap(t *testing.T) {
	s := practice(Entry{1, "A"}, Entry{2, "B"}, Entry{3, "C"})
	for _, p := range []Pass{
		pass(1, 101000), pass(2, 101500), pass(3, 102000),
		pass(1, 110000), pass(2, 109000), // 9000, 7500
		pass(1, 118000), // 8000
	} {
		s.Apply(p)
	}
	st := s.Standings()
	if st[0].Car != 2 || st[1].Car != 1 || st[2].Car != 3 {
		t.Fatalf("order: %d %d %d", st[0].Car, st[1].Car, st[2].Car)
	}
	if st[1].GapMs != 500 || st[2].GapMs != 0 {
		t.Fatalf("gaps: %+v", st)
	}
}

func TestTimeLimit(t *testing.T) {
	s := New(Config{Kind: Practice, Duration: 20 * time.Second, MinLap: 2 * time.Second}, []Entry{{1, "A"}, {2, "B"}})
	s.Start(t0)
	s.Apply(pass(1, 101000))
	s.Apply(pass(2, 102000))
	s.Apply(pass(1, 110000))
	s.Apply(pass(2, 111000))
	s.Tick(t0.Add(19 * time.Second))
	if s.State() != Running {
		t.Fatal("checkered too early")
	}
	s.Tick(t0.Add(20 * time.Second))
	if s.State() != Checkered || !s.CheckeredAt().Equal(t0.Add(20*time.Second)) {
		t.Fatalf("state %s at %v", s.State(), s.CheckeredAt())
	}
	e := s.Apply(pass(1, 121000)) // lap in progress completes, car finishes
	if e.Kind != EvLap || !e.Finished {
		t.Fatalf("finishing lap: %+v", e)
	}
	if e := s.Apply(pass(1, 130000)); e.Kind != EvIgnored {
		t.Fatal("pass after finishing counted")
	}
	s.Apply(pass(2, 122000))
	if s.State() != Finished {
		t.Fatalf("all cars done: %s", s.State())
	}
}

func TestTimeLimitFromPassAlone(t *testing.T) {
	// A pass after the deadline brings the flag out even without a tick.
	s := New(Config{Kind: Practice, Duration: 10 * time.Second}, []Entry{{1, "A"}, {2, "B"}})
	s.Start(t0)
	s.Apply(pass(1, 101000))
	s.Apply(pass(2, 101000))
	e := s.Apply(pass(1, 112000))
	if s.State() != Checkered || !e.Finished {
		t.Fatalf("state %s, %+v", s.State(), e)
	}
}

func TestGraceEndsSession(t *testing.T) {
	s := New(Config{Kind: Practice, Duration: 10 * time.Second}, []Entry{{1, "A"}, {2, "B"}})
	s.Start(t0)
	s.Apply(pass(1, 101000))
	s.Apply(pass(2, 101000))
	s.Tick(t0.Add(10 * time.Second))
	s.Tick(t0.Add(29 * time.Second))
	if s.State() != Checkered {
		t.Fatal("ended before the grace")
	}
	s.Tick(t0.Add(30 * time.Second))
	if s.State() != Finished {
		t.Fatal("grace did not end the session")
	}
}

func TestRaceLapsOrderGap(t *testing.T) {
	s := New(Config{Kind: Race, Laps: 2, MinLap: 2 * time.Second}, []Entry{{1, "A"}, {2, "B"}, {3, "C"}})
	s.Start(t0)
	for _, p := range []Pass{
		pass(1, 101000), pass(2, 101200), pass(3, 101400),
		pass(2, 109000), pass(1, 109300), // lap 1: B leads by 300
		pass(3, 115000), // C lap 1
	} {
		s.Apply(p)
	}
	st := s.Standings()
	if st[0].Car != 2 || st[1].Car != 1 || st[1].GapMs != 300 || st[2].Car != 3 || st[2].GapMs != 6000 {
		t.Fatalf("lap 1: %+v", st)
	}
	if st[1].IntMs != 300 || st[2].IntMs != 5700 {
		t.Fatalf("intervals: %+v", st)
	}
	if st[2].LastCrossMs != pass(3, 115000).Wall.UnixMilli() {
		t.Fatalf("last crossing: %+v", st[2])
	}
	e := s.Apply(pass(1, 117000)) // A wins lap 2
	if !e.Finished || s.State() != Checkered {
		t.Fatalf("winner: %+v %s", e, s.State())
	}
	st = s.Standings()
	if st[0].Car != 1 || st[1].GapLaps != 1 || st[2].GapLaps != 1 {
		t.Fatalf("after win: %+v", st)
	}
	s.Apply(pass(2, 117500))
	s.Apply(pass(3, 123000))
	if s.State() != Finished {
		t.Fatalf("state %s", s.State())
	}
	st = s.Standings()
	if st[0].Car != 1 || st[1].Car != 2 || st[1].GapMs != 500 || st[2].Car != 3 {
		t.Fatalf("final: %+v", st)
	}
}

func TestArchReboot(t *testing.T) {
	s := practice(Entry{1, "A"})
	s.Apply(pass(1, 101000))
	s.Apply(pass(1, 109000))
	p := pass(1, 500)
	p.Boot, p.Wall = "b2", t0.Add(17*time.Second)
	if e := s.Apply(p); e.Kind != EvRestart {
		t.Fatalf("reboot: %s", e.Kind)
	}
	p2 := pass(1, 8500)
	p2.Boot, p2.Wall = "b2", t0.Add(25*time.Second)
	if e := s.Apply(p2); e.Kind != EvLap || e.Ms != 8000 || e.Lap != 2 {
		t.Fatalf("after reboot: %+v", e)
	}
}

func TestClockBackwardsIsRestart(t *testing.T) {
	s := practice(Entry{1, "A"})
	s.Apply(pass(1, 109000))
	if e := s.Apply(pass(1, 101000)); e.Kind != EvRestart {
		t.Fatalf("backwards: %s", e.Kind)
	}
}

func TestAbortAndFinishIgnorePasses(t *testing.T) {
	s := practice(Entry{1, "A"})
	s.Apply(pass(1, 101000))
	s.Abort(t0.Add(time.Second))
	if e := s.Apply(pass(1, 109000)); e.Kind != EvIgnored || s.State() != Aborted {
		t.Fatal("aborted session counted")
	}
}

func TestPassInTheGreenFlagMillisecond(t *testing.T) {
	s := New(Config{Kind: Practice}, []Entry{{1, "A"}})
	s.Start(t0.Add(412734 * time.Microsecond))
	p := pass(1, 100412) // wall t0 + 412 ms, whole milliseconds like every pass
	if e := s.Apply(p); e.Kind != EvStart {
		t.Fatalf("crossing in the green flag's millisecond: %s", e.Kind)
	}
}

func TestCountdown(t *testing.T) {
	s := New(Config{Kind: Race, Laps: 3, MinLap: time.Second}, []Entry{{Car: 1}})
	s.Arm(t0, 5*time.Second)
	if s.State() != Countdown || !s.GreenAt().Equal(t0.Add(5*time.Second)) {
		t.Fatalf("armed: %s, green %v", s.State(), s.GreenAt())
	}
	s.Tick(t0.Add(4999 * time.Millisecond))
	if s.State() != Countdown {
		t.Fatalf("green flag early: %s", s.State())
	}
	// a car that jumps the lights crosses before the green flag: not counted
	if ev := s.Apply(Pass{Arch: "a", Boot: "b", Car: 1, TMs: 100, Wall: t0.Add(3 * time.Second)}); ev.Kind != EvIgnored {
		t.Fatalf("crossing under the lights: %s", ev.Kind)
	}
	s.Tick(t0.Add(5200 * time.Millisecond)) // the tick comes late: the flag is still on time
	if s.State() != Running || !s.Started().Equal(t0.Add(5*time.Second)) || !s.GreenAt().IsZero() {
		t.Fatalf("after the lights: %s, started %v", s.State(), s.Started())
	}
	if ev := s.Apply(Pass{Arch: "a", Boot: "b", Car: 1, TMs: 6000, Wall: t0.Add(6 * time.Second)}); ev.Kind != EvStart {
		t.Fatalf("first crossing after green: %s", ev.Kind)
	}
}

func TestCountdownHoldAndAbort(t *testing.T) {
	s := New(Config{Kind: Practice}, []Entry{{Car: 1}})
	s.Arm(t0, 5*time.Second)
	s.Hold()
	s.Tick(t0.Add(time.Minute))
	if s.State() != Scheduled || !s.GreenAt().IsZero() {
		t.Fatalf("held: %s", s.State())
	}
	s.Hold() // not counting down: nothing
	s.Arm(t0.Add(time.Minute), 3*time.Second)
	s.Abort(t0.Add(61 * time.Second))
	s.Tick(t0.Add(2 * time.Minute))
	if s.State() != Aborted {
		t.Fatalf("aborted under the lights: %s", s.State())
	}
}
