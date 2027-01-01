// Package venue runs the tracks: it takes arch passes, keeps each track's
// session, saves everything and tells listeners (the big screens, the ops
// page) when something changes.
package venue

import (
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"sync"
	"time"

	"github.com/bynhack/rc-control/server/internal/arch"
	"github.com/bynhack/rc-control/server/internal/store"
	"github.com/bynhack/rc-control/server/internal/timing"
)

var (
	ErrNoTrack   = errors.New("no such track")
	ErrNoSession = errors.New("no such session")
	ErrBusy      = errors.New("the track already has a session that hasn't finished")
	ErrState     = errors.New("the session can't do that in its current state")
)

type track struct {
	store.Track
	rec    *store.Session  // current or last session, nil if none yet
	sess   *timing.Session // its timing, nil when rec is nil
	events []timing.Event  // recent, newest last
	subs   map[chan []byte]struct{}
}

type Venue struct {
	st  *store.Store
	now func() time.Time

	mu      sync.Mutex
	tracks  map[int]*track
	ids     []int
	archMap map[string]int // arch id -> track
	sources map[string]*arch.Source
	unknown map[string]time.Time // arches seen without a track
	onFlag  func()               // a session changed state (OnFlag)
}

func New(st *store.Store, now func() time.Time) (*Venue, error) {
	if now == nil {
		now = time.Now
	}
	v := &Venue{st: st, now: now, tracks: map[int]*track{}, archMap: map[string]int{},
		sources: map[string]*arch.Source{}, unknown: map[string]time.Time{}}
	ts, err := st.Tracks()
	if err != nil {
		return nil, err
	}
	for _, t := range ts {
		tr := &track{Track: t, subs: map[chan []byte]struct{}{}}
		v.tracks[t.ID] = tr
		v.ids = append(v.ids, t.ID)
		if err := v.restore(tr); err != nil {
			return nil, fmt.Errorf("track %d: %w", t.ID, err)
		}
	}
	return v, nil
}

// restore picks up the track's last session after a restart. An unfinished
// one is rebuilt from its passes and keeps running.
func (v *Venue) restore(tr *track) error {
	rec, err := v.st.LatestSession(tr.ID)
	if err != nil || rec == nil {
		return err
	}
	sess, err := v.rebuild(rec)
	if err != nil {
		return err
	}
	tr.rec, tr.sess = rec, sess
	if rec.State == timing.Countdown {
		// the lights went out with the server: staff start it again
		rec.State = timing.Scheduled
		if err := v.st.UpdateSession(rec); err != nil {
			return err
		}
	}
	if rec.State == timing.Running || rec.State == timing.Checkered {
		sess.Tick(v.now())
		v.syncRecord(tr)
		if err := v.st.ReplaceLaps(tr.ID, rec.ID, lapRows(rec.ID, sess)); err != nil {
			return err
		}
		slog.Info("session restored", "track", tr.ID, "session", rec.ID, "state", sess.State())
	}
	return nil
}

// rebuild replays a session from its saved passes.
func (v *Venue) rebuild(rec *store.Session) (*timing.Session, error) {
	sess := timing.New(rec.Config(), rec.Entries)
	if rec.State == timing.Scheduled || rec.State == timing.Countdown || rec.Started.IsZero() {
		return sess, nil
	}
	sess.Start(rec.Started)
	end := rec.Finished
	passes, err := v.st.Passes(rec.Track, rec.Started, end)
	if err != nil {
		return nil, err
	}
	checkered := !rec.Checkered.IsZero()
	for _, p := range passes {
		if checkered && sess.State() == timing.Running && !p.Wall.Before(rec.Checkered) {
			sess.Checker(rec.Checkered)
		}
		sess.Apply(p.Pass)
	}
	if checkered && sess.State() == timing.Running {
		sess.Checker(rec.Checkered)
	}
	switch rec.State {
	case timing.Finished:
		sess.Finish(rec.Finished)
	case timing.Aborted:
		sess.Abort(rec.Finished)
	}
	return sess, nil
}

func lapRows(id int64, sess *timing.Session) []store.LapRow {
	var out []store.LapRow
	for _, st := range sess.Standings() {
		for _, l := range st.Laplist {
			out = append(out, store.LapRow{Session: id, Car: st.Car, Driver: st.Driver, Lap: l.N, Ms: l.Ms, Wall: l.Wall})
		}
	}
	return out
}

// syncRecord copies the timing session's state into its record and saves it
// if anything changed.
func (v *Venue) syncRecord(tr *track) bool {
	rec, s := tr.rec, tr.sess
	changed := rec.State != s.State() || !rec.Checkered.Equal(s.CheckeredAt()) ||
		!rec.Finished.Equal(s.FinishedAt()) || len(rec.Entries) != len(s.Entries())
	if !changed {
		return false
	}
	rec.State, rec.Started, rec.Checkered, rec.Finished = s.State(), s.Started(), s.CheckeredAt(), s.FinishedAt()
	rec.Entries = s.Entries()
	if err := v.st.UpdateSession(rec); err != nil {
		slog.Error("save session", "session", rec.ID, "err", err)
	}
	return true
}

// MapArch puts an arch on a track.
func (v *Venue) MapArch(archID string, trackID int) error {
	v.mu.Lock()
	defer v.mu.Unlock()
	if _, ok := v.tracks[trackID]; !ok {
		return ErrNoTrack
	}
	v.archMap[archID] = trackID
	delete(v.unknown, archID)
	return nil
}

// UnmapArch takes an arch off its track (its device was deleted).
func (v *Venue) UnmapArch(archID string) {
	v.mu.Lock()
	defer v.mu.Unlock()
	delete(v.archMap, archID)
}

// Source is the arch's line reader, made on first use.
func (v *Venue) Source(archID string) *arch.Source {
	v.mu.Lock()
	defer v.mu.Unlock()
	s, ok := v.sources[archID]
	if !ok {
		s = arch.NewSource(archID)
		if last, err := v.st.LastArchPass(archID); err == nil && last != nil {
			s.Resume(last.Boot, last.Seq, last.TMs, last.Wall)
		}
		v.sources[archID] = s
	}
	return s
}

// ArchLine handles one line from an arch, over USB or MQTT.
func (v *Venue) ArchLine(archID string, line []byte) {
	recv := v.now()
	p, ok := v.Source(archID).Handle(line, recv)
	if ok {
		v.Pass(p, recv)
	}
}

// Pass saves a crossing and counts it in the track's session.
func (v *Venue) Pass(p timing.Pass, recv time.Time) {
	v.mu.Lock()
	defer v.mu.Unlock()
	id, ok := v.archMap[p.Arch]
	if !ok {
		if _, seen := v.unknown[p.Arch]; !seen {
			slog.Warn("pass from an arch that isn't on a track", "arch", p.Arch)
		}
		v.unknown[p.Arch] = recv
		return
	}
	tr := v.tracks[id]
	if _, err := v.st.AddPass(id, p, recv); err != nil {
		slog.Error("save pass", "err", err)
	}
	if tr.sess == nil {
		v.broadcast(tr)
		return
	}
	ev := tr.sess.Apply(p)
	if ev.Kind == timing.EvLap {
		if err := v.st.AddLap(id, store.LapRow{Session: tr.rec.ID, Car: ev.Car, Driver: ev.Driver,
			Lap: ev.Lap, Ms: ev.Ms, Wall: p.Wall}); err != nil {
			slog.Error("save lap", "err", err)
		}
	}
	if ev.Kind != timing.EvIgnored {
		tr.events = append(tr.events, ev)
		if len(tr.events) > 20 {
			tr.events = tr.events[len(tr.events)-20:]
		}
	}
	v.syncRecord(tr)
	v.broadcast(tr)
}

// Tick runs the session clocks: flags when time runs out.
func (v *Venue) Tick() {
	v.mu.Lock()
	defer v.mu.Unlock()
	now := v.now()
	for _, id := range v.ids {
		tr := v.tracks[id]
		if tr.sess == nil {
			continue
		}
		tr.sess.Tick(now)
		if v.syncRecord(tr) {
			v.broadcast(tr)
			v.flagged()
		}
	}
}

type NewSession struct {
	Kind      timing.Kind    `json:"kind"`
	Name      string         `json:"name"`
	DurationS int            `json:"duration_s"`
	Laps      int            `json:"laps"`
	Open      bool           `json:"open"`
	Entries   []timing.Entry `json:"entries"`
	Start     bool           `json:"start"`
	// CountdownS is how long the start lights run before the green flag, 0: none.
	CountdownS int `json:"countdown_s"`
}

// MaxCountdownS keeps a typo from locking the cars for minutes.
const MaxCountdownS = 30

func (n NewSession) validate() error {
	if !n.Kind.Valid() {
		return fmt.Errorf("unknown session kind %q", n.Kind)
	}
	if n.DurationS < 0 || n.Laps < 0 {
		return errors.New("duration and laps can't be negative")
	}
	if n.CountdownS < 0 || n.CountdownS > MaxCountdownS {
		return fmt.Errorf("the start countdown is 0 to %d seconds", MaxCountdownS)
	}
	if n.Kind != timing.Race && n.Laps > 0 {
		return errors.New("a lap limit is only for races")
	}
	if n.DurationS == 0 && n.Laps == 0 && n.Kind == timing.Race {
		return errors.New("a race needs a time or a lap limit")
	}
	if len(n.Entries) == 0 && !n.Open {
		return errors.New("no cars: add entries or make the session open")
	}
	seen := map[int]bool{}
	for _, e := range n.Entries {
		if e.Car < 1 || e.Car > 255 {
			return fmt.Errorf("car number %d out of range", e.Car)
		}
		if seen[e.Car] {
			return fmt.Errorf("car %d entered twice", e.Car)
		}
		seen[e.Car] = true
	}
	return nil
}

// CreateSession adds a session to a track, and starts it if asked.
func (v *Venue) CreateSession(trackID int, n NewSession) (*store.Session, error) {
	if err := n.validate(); err != nil {
		return nil, err
	}
	v.mu.Lock()
	defer v.mu.Unlock()
	tr, ok := v.tracks[trackID]
	if !ok {
		return nil, ErrNoTrack
	}
	if tr.rec != nil && (tr.rec.State == timing.Scheduled || tr.rec.State == timing.Countdown || tr.rec.State == timing.Running || tr.rec.State == timing.Checkered) {
		return nil, ErrBusy
	}
	name := n.Name
	if name == "" {
		name = map[timing.Kind]string{timing.Practice: "练习", timing.Qualifying: "排位", timing.Race: "正赛"}[n.Kind]
	}
	rec := &store.Session{
		Track: trackID, Kind: n.Kind, Name: name, DurationMs: int64(n.DurationS) * 1000, Laps: n.Laps,
		Open: n.Open, MinLapMs: tr.MinLapMs, CountdownMs: int64(n.CountdownS) * 1000, Entries: n.Entries, State: timing.Scheduled, Created: v.now(),
	}
	if rec.Entries == nil {
		rec.Entries = []timing.Entry{}
	}
	if err := v.st.CreateSession(rec); err != nil {
		return nil, err
	}
	tr.rec, tr.sess, tr.events = rec, timing.New(rec.Config(), rec.Entries), nil
	if n.Start {
		v.start(tr, v.now())
		v.syncRecord(tr)
	}
	v.broadcast(tr)
	v.flagged()
	return rec, nil
}

// start gives the green flag, or starts the lights when the session has a
// countdown.
func (v *Venue) start(tr *track, now time.Time) {
	if d := time.Duration(tr.rec.CountdownMs) * time.Millisecond; d > 0 {
		tr.sess.Arm(now, d)
		return
	}
	tr.sess.Start(now)
}

// OnFlag sets what to call when a session's state changes, so the P4s hear of
// a start at once and not at their next second.
func (v *Venue) OnFlag(fn func()) {
	v.mu.Lock()
	v.onFlag = fn
	v.mu.Unlock()
}

// flagged tells OnFlag's listener. It runs on its own goroutine: the listener
// may read the venue, which the caller has locked.
func (v *Venue) flagged() {
	if v.onFlag != nil {
		go v.onFlag()
	}
}

type Action string

const (
	Start   Action = "start"
	Hold    Action = "hold" // stop the start countdown
	Checker Action = "checker"
	Finish  Action = "finish"
	Abort   Action = "abort"
)

// Control gives a flag to a track's current session.
func (v *Venue) Control(sessionID int64, a Action) error {
	v.mu.Lock()
	defer v.mu.Unlock()
	var tr *track
	for _, t := range v.tracks {
		if t.rec != nil && t.rec.ID == sessionID {
			tr = t
		}
	}
	if tr == nil {
		return ErrNoSession
	}
	now := v.now()
	before := tr.sess.State()
	switch a {
	case Start:
		if before != timing.Scheduled {
			return ErrState
		}
		v.start(tr, now)
	case Hold:
		tr.sess.Hold()
	case Checker:
		tr.sess.Checker(now)
	case Finish:
		tr.sess.Finish(now)
	case Abort:
		tr.sess.Abort(now)
	default:
		return fmt.Errorf("unknown action %q", a)
	}
	if tr.sess.State() == before {
		return ErrState
	}
	v.syncRecord(tr)
	v.broadcast(tr)
	v.flagged()
	return nil
}

// ---- snapshots ----------------------------------------------------------------

type SessionView struct {
	*store.Session
	GreenMs     int64 `json:"green_ms"` // countdown: when the green flag is due
	StartedMs   int64 `json:"started_ms"`
	DeadlineMs  int64 `json:"deadline_ms"`
	CheckeredMs int64 `json:"checkered_ms"`
	FinishedMs  int64 `json:"finished_ms"`
}

type Snapshot struct {
	Track     store.Track       `json:"track"`
	NowMs     int64             `json:"now_ms"`
	Session   *SessionView      `json:"session"`
	Standings []timing.Standing `json:"standings"`
	BestMs    int64             `json:"best_ms"`
	Events    []timing.Event    `json:"events"`
	Today     []store.Best      `json:"today"`
}

func msOf(t time.Time) int64 {
	if t.IsZero() {
		return 0
	}
	return t.UnixMilli()
}

func view(rec *store.Session, s *timing.Session) *SessionView {
	return &SessionView{Session: rec, GreenMs: msOf(s.GreenAt()), StartedMs: msOf(s.Started()), DeadlineMs: msOf(s.Deadline()),
		CheckeredMs: msOf(s.CheckeredAt()), FinishedMs: msOf(s.FinishedAt())}
}

func startOfDay(t time.Time) time.Time {
	y, m, d := t.Date()
	return time.Date(y, m, d, 0, 0, 0, 0, t.Location())
}

func (v *Venue) snapshot(tr *track) Snapshot {
	now := v.now()
	snap := Snapshot{Track: tr.Track, NowMs: now.UnixMilli(), Standings: []timing.Standing{}, Events: []timing.Event{}}
	if tr.sess != nil {
		snap.Session = view(tr.rec, tr.sess)
		snap.Standings = tr.sess.Standings()
		snap.BestMs = tr.sess.Best()
		snap.Events = append(snap.Events, tr.events...)
	}
	today, err := v.st.BestLaps(tr.ID, startOfDay(now), 10)
	if err != nil {
		slog.Error("best laps", "err", err)
	}
	snap.Today = today
	if snap.Today == nil {
		snap.Today = []store.Best{}
	}
	return snap
}

func (v *Venue) Snapshot(trackID int) (Snapshot, error) {
	v.mu.Lock()
	defer v.mu.Unlock()
	tr, ok := v.tracks[trackID]
	if !ok {
		return Snapshot{}, ErrNoTrack
	}
	return v.snapshot(tr), nil
}

func (v *Venue) Tracks() []store.Track {
	v.mu.Lock()
	defer v.mu.Unlock()
	out := make([]store.Track, 0, len(v.ids))
	for _, id := range v.ids {
		out = append(out, v.tracks[id].Track)
	}
	return out
}

type ArchInfo struct {
	ID    string `json:"id"`
	Track int    `json:"track"` // 0: not on a track
}

func (v *Venue) Arches() []ArchInfo {
	v.mu.Lock()
	defer v.mu.Unlock()
	var out []ArchInfo
	for id, t := range v.archMap {
		out = append(out, ArchInfo{id, t})
	}
	for id := range v.unknown {
		out = append(out, ArchInfo{id, 0})
	}
	return out
}

// SessionResult rebuilds any session, finished or not, from its passes.
func (v *Venue) SessionResult(id int64) (*SessionView, []timing.Standing, error) {
	v.mu.Lock()
	for _, t := range v.tracks {
		if t.rec != nil && t.rec.ID == id {
			defer v.mu.Unlock()
			return view(t.rec, t.sess), t.sess.Standings(), nil
		}
	}
	v.mu.Unlock()
	rec, err := v.st.Session(id)
	if err != nil {
		return nil, nil, err
	}
	if rec == nil {
		return nil, nil, ErrNoSession
	}
	s, err := v.rebuild(rec)
	if err != nil {
		return nil, nil, err
	}
	return view(rec, s), s.Standings(), nil
}

// ---- listeners ------------------------------------------------------------------

// Subscribe returns a channel of JSON snapshots for a track, starting with
// the current one. Call the returned func to stop.
func (v *Venue) Subscribe(trackID int) (<-chan []byte, func(), error) {
	v.mu.Lock()
	defer v.mu.Unlock()
	tr, ok := v.tracks[trackID]
	if !ok {
		return nil, nil, ErrNoTrack
	}
	ch := make(chan []byte, 8)
	tr.subs[ch] = struct{}{}
	b, _ := json.Marshal(v.snapshot(tr))
	ch <- b
	return ch, func() {
		v.mu.Lock()
		defer v.mu.Unlock()
		if _, ok := tr.subs[ch]; ok {
			delete(tr.subs, ch)
			close(ch)
		}
	}, nil
}

func (v *Venue) broadcast(tr *track) {
	if len(tr.subs) == 0 {
		return
	}
	b, err := json.Marshal(v.snapshot(tr))
	if err != nil {
		slog.Error("snapshot", "err", err)
		return
	}
	for ch := range tr.subs {
		// A slow screen never blocks timing: it skips to the newest snapshot.
		for {
			select {
			case ch <- b:
			default:
				select {
				case <-ch:
				default:
				}
				continue
			}
			break
		}
	}
}
