package venue

import (
	"encoding/json"
	"fmt"
	"path/filepath"
	"testing"
	"time"

	"github.com/bynhack/rc-control/server/internal/store"
	"github.com/bynhack/rc-control/server/internal/timing"
)

type clock struct{ t time.Time }

func (c *clock) now() time.Time { return c.t }

func open(t *testing.T, path string, c *clock) (*store.Store, *Venue) {
	t.Helper()
	st, err := store.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	if err := st.EnsureTracks(2); err != nil {
		t.Fatal(err)
	}
	v, err := New(st, c.now)
	if err != nil {
		t.Fatal(err)
	}
	if err := v.MapArch("a1", 1); err != nil {
		t.Fatal(err)
	}
	return st, v
}

// line sends an arch line for car at arch time tms, arriving 20 ms later.
func line(v *Venue, c *clock, base time.Time, car int, tms int64) {
	c.t = base.Add(time.Duration(tms+20) * time.Millisecond)
	v.ArchLine("a1", fmt.Appendf(nil, `{"ev":"lap","car":%d,"t_ms":%d,"frames":3,"span_ms":30}`, car, tms))
}

func TestSessionSurvivesRestart(t *testing.T) {
	path := filepath.Join(t.TempDir(), "v.db")
	base := time.Date(2026, 11, 18, 14, 0, 0, 0, time.Local)
	c := &clock{base}
	st, v := open(t, path, c)

	ch, stop, err := v.Subscribe(1)
	if err != nil {
		t.Fatal(err)
	}
	<-ch

	c.t = base.Add(time.Second)
	rec, err := v.CreateSession(1, NewSession{Kind: timing.Practice, DurationS: 60,
		Entries: []timing.Entry{{Car: 1, Driver: "小明"}, {Car: 2, Driver: "小华"}}, Start: true})
	if err != nil {
		t.Fatal(err)
	}
	if _, err := v.CreateSession(1, NewSession{Kind: timing.Practice, Open: true}); err != ErrBusy {
		t.Fatalf("second session: %v", err)
	}
	for _, p := range []struct {
		car int
		t   int64
	}{{1, 2000}, {2, 2500}, {1, 10000}, {2, 11000}, {1, 17800}, {3, 18000}} {
		line(v, c, base, p.car, p.t)
	}
	var snap Snapshot
	for len(ch) > 0 {
		json.Unmarshal(<-ch, &snap)
	}
	if snap.Session == nil || snap.Session.ID != rec.ID || len(snap.Standings) != 2 {
		t.Fatalf("snapshot: %+v", snap)
	}
	if s := snap.Standings[0]; s.Car != 1 || s.BestMs != 7800 || s.Laps != 2 {
		t.Fatalf("leader: %+v", s)
	}
	stop()
	before, _ := v.Snapshot(1)
	st.Close()

	// restart: same database, the session carries on
	c.t = base.Add(20 * time.Second)
	st2, v2 := open(t, path, c)
	defer st2.Close()
	after, _ := v2.Snapshot(1)
	if after.Session == nil || after.Session.State != timing.Running {
		t.Fatalf("restored: %+v", after.Session)
	}
	a, b := before.Standings, after.Standings
	if len(a) != len(b) {
		t.Fatalf("standings %d vs %d", len(a), len(b))
	}
	for i := range a {
		if a[i].Car != b[i].Car || a[i].Laps != b[i].Laps || a[i].BestMs != b[i].BestMs || a[i].TotalMs != b[i].TotalMs {
			t.Fatalf("standing %d: %+v vs %+v", i, a[i], b[i])
		}
	}
	if len(after.Today) != 2 || after.Today[0].Driver != "小明" || after.Today[0].Ms != 7800 {
		t.Fatalf("today: %+v", after.Today)
	}

	// time runs out, each car finishes on its next crossing
	c.t = base.Add(61 * time.Second)
	v2.Tick()
	if s, _ := v2.Snapshot(1); s.Session.State != timing.Checkered {
		t.Fatalf("after deadline: %s", s.Session.State)
	}
	line(v2, c, base, 1, 62000)
	line(v2, c, base, 2, 62500)
	s, _ := v2.Snapshot(1)
	if s.Session.State != timing.Finished {
		t.Fatalf("all finished: %s", s.Session.State)
	}
	// a finished session rebuilt from its passes gives the same result
	_, res, err := v2.SessionResult(rec.ID)
	if err != nil || len(res) != 2 || res[0].Laps != s.Standings[0].Laps {
		t.Fatalf("result: %v %+v", err, res)
	}
	if err := v2.Control(rec.ID, Start); err != ErrState {
		t.Fatalf("start a finished session: %v", err)
	}
}

func TestUnknownArchIgnored(t *testing.T) {
	c := &clock{time.Now()}
	st, v := open(t, filepath.Join(t.TempDir(), "v.db"), c)
	defer st.Close()
	v.ArchLine("other", []byte(`{"ev":"lap","car":1,"t_ms":100}`))
	ps, _ := st.RecentPasses(1, 10)
	if len(ps) != 0 {
		t.Fatal("pass from an unmapped arch was saved")
	}
	found := false
	for _, a := range v.Arches() {
		if a.ID == "other" && a.Track == 0 {
			found = true
		}
	}
	if !found {
		t.Fatal("unmapped arch not listed")
	}
}

func TestValidate(t *testing.T) {
	bad := []NewSession{
		{Kind: "drift", Open: true},
		{Kind: timing.Practice},
		{Kind: timing.Race, Open: true},
		{Kind: timing.Practice, Laps: 5, Open: true},
		{Kind: timing.Practice, Entries: []timing.Entry{{Car: 1}, {Car: 1}}},
		{Kind: timing.Practice, Entries: []timing.Entry{{Car: 0}}},
	}
	for _, n := range bad {
		if n.validate() == nil {
			t.Errorf("accepted %+v", n)
		}
	}
}

func TestStartCountdown(t *testing.T) {
	path := filepath.Join(t.TempDir(), "v.db")
	base := time.Date(2026, 12, 30, 14, 0, 0, 0, time.Local)
	c := &clock{base}
	st, v := open(t, path, c)
	flags := make(chan struct{}, 16)
	v.OnFlag(func() { flags <- struct{}{} })

	rec, err := v.CreateSession(1, NewSession{Kind: timing.Race, Laps: 3, CountdownS: 5, Entries: []timing.Entry{{Car: 1}}})
	if err != nil {
		t.Fatal(err)
	}
	<-flags
	if err := v.Control(rec.ID, Start); err != nil {
		t.Fatal(err)
	}
	<-flags
	snap, _ := v.Snapshot(1)
	if snap.Session.State != timing.Countdown || snap.Session.GreenMs != base.Add(5*time.Second).UnixMilli() {
		t.Fatalf("after start: %s, green %d", snap.Session.State, snap.Session.GreenMs)
	}
	if err := v.Control(rec.ID, Start); err != ErrState {
		t.Fatalf("a second start under the lights: %v", err)
	}
	// a new session can't push this one aside
	if _, err := v.CreateSession(1, NewSession{Kind: timing.Practice, Open: true}); err != ErrBusy {
		t.Fatalf("new session under the lights: %v", err)
	}

	// hold, then start again: the lights run from the new start
	if err := v.Control(rec.ID, Hold); err != nil {
		t.Fatal(err)
	}
	<-flags
	if snap, _ = v.Snapshot(1); snap.Session.State != timing.Scheduled || snap.Session.GreenMs != 0 {
		t.Fatalf("held: %s", snap.Session.State)
	}
	if err := v.Control(rec.ID, Hold); err != ErrState {
		t.Fatalf("hold without lights: %v", err)
	}
	c.t = base.Add(10 * time.Second)
	if err := v.Control(rec.ID, Start); err != nil {
		t.Fatal(err)
	}
	<-flags
	c.t = base.Add(14 * time.Second)
	v.Tick()
	if snap, _ = v.Snapshot(1); snap.Session.State != timing.Countdown {
		t.Fatalf("green flag early: %s", snap.Session.State)
	}
	c.t = base.Add(15100 * time.Millisecond)
	v.Tick()
	<-flags
	snap, _ = v.Snapshot(1)
	if snap.Session.State != timing.Running || snap.Session.StartedMs != base.Add(15*time.Second).UnixMilli() || snap.Session.GreenMs != 0 {
		t.Fatalf("after the lights: %s, started %d", snap.Session.State, snap.Session.StartedMs)
	}

	// a server that stops under the lights comes back waiting for a start
	rec2, err := v.CreateSession(2, NewSession{Kind: timing.Race, Laps: 3, CountdownS: 5, Entries: []timing.Entry{{Car: 5}}, Start: true})
	if err != nil {
		t.Fatal(err)
	}
	st.Close()
	st, v = open(t, path, c)
	defer st.Close()
	snap, _ = v.Snapshot(2)
	if snap.Session.ID != rec2.ID || snap.Session.State != timing.Scheduled || snap.Session.CountdownMs != 5000 {
		t.Fatalf("restored: %s, countdown %d", snap.Session.State, snap.Session.CountdownMs)
	}
	if snap, _ = v.Snapshot(1); snap.Session.State != timing.Running {
		t.Fatalf("track 1 restored: %s", snap.Session.State)
	}

	if _, err := v.CreateSession(2, NewSession{Kind: timing.Practice, Open: true, CountdownS: 31}); err == nil {
		t.Fatal("a 31 s countdown passed")
	}
}
