// Package timing turns finish-line crossings into laps and standings for one
// session on one track.
//
// Lap times come from the arch's own clock: a lap is the difference between
// two crossings' t_ms from the same arch boot, so network delay never changes
// a lap time. Wall time (the arch clock plus an offset the ingest estimates)
// is used only for ordering, the session clock and race gaps.
//
// The package is pure: no I/O, no goroutines, no time.Now. Callers feed it
// passes and ticks.
package timing

import (
	"sort"
	"time"
)

type Kind string

const (
	Practice   Kind = "practice"   // ranked by best lap
	Qualifying Kind = "qualifying" // ranked by best lap
	Race       Kind = "race"       // ranked by laps, then who got there first
)

func (k Kind) Valid() bool { return k == Practice || k == Qualifying || k == Race }

type State string

const (
	Scheduled State = "scheduled"
	Countdown State = "countdown" // the lights are on: the green flag comes at GreenAt
	Running   State = "running"   // green flag
	Checkered State = "checkered" // each car's next crossing finishes it
	Finished  State = "finished"
	Aborted   State = "aborted"
)

// Pass is one crossing of the finish line, as the arch reported it.
type Pass struct {
	Arch   string    `json:"arch"`
	Boot   string    `json:"boot"` // lap times are only taken within one boot
	Seq    int64     `json:"seq"`  // 0 when the arch doesn't number its events
	Car    int       `json:"car"`
	TMs    int64     `json:"t_ms"` // the arch's clock
	Frames int       `json:"frames"`
	SpanMs int64     `json:"span_ms"`
	Wall   time.Time `json:"wall"` // the crossing on the server's clock
}

type Entry struct {
	Car    int    `json:"car"`
	Driver string `json:"driver"`
}

type Config struct {
	Kind     Kind
	Duration time.Duration // 0: no time limit
	Laps     int           // race only, 0: no lap limit
	MinLap   time.Duration // crossings closer than this are not laps
	Open     bool          // cars not on the entry list join when they cross
}

type Lap struct {
	N    int       `json:"n"`
	Ms   int64     `json:"ms"`
	Wall time.Time `json:"wall"`
}

type EventKind string

const (
	EvStart   EventKind = "start"    // the car's first crossing: lap 0
	EvLap     EventKind = "lap"      // a counted lap
	EvTooSoon EventKind = "too_soon" // under MinLap, not counted
	EvRestart EventKind = "restart"  // the arch rebooted: no lap, timing restarts
	EvIgnored EventKind = "ignored"  // not in this session, or already finished
)

type Event struct {
	Kind         EventKind `json:"kind"`
	Car          int       `json:"car"`
	Driver       string    `json:"driver,omitempty"`
	Lap          int       `json:"lap,omitempty"`
	Ms           int64     `json:"ms,omitempty"`
	PersonalBest bool      `json:"pb,omitempty"`
	SessionBest  bool      `json:"sb,omitempty"`
	Finished     bool      `json:"finished,omitempty"`
}

type car struct {
	entry    Entry
	crossed  bool
	boot     string
	lastT    int64
	lastWall time.Time
	laps     []Lap
	best     int64
	bestAt   time.Time
	finished bool
	// reachedAt[k] is when the car completed k laps (index 0: its start crossing).
	reachedAt []time.Time
}

type Session struct {
	cfg       Config
	state     State
	green     time.Time // Countdown: when the green flag is due
	started   time.Time
	checkered time.Time
	finished  time.Time
	cars      map[int]*car
	order     []int // entry order, for cars without a lap yet
	best      int64 // session best lap
}

func New(cfg Config, entries []Entry) *Session {
	s := &Session{cfg: cfg, state: Scheduled, cars: map[int]*car{}}
	for _, e := range entries {
		s.add(e)
	}
	return s
}

func (s *Session) add(e Entry) *car {
	if c, ok := s.cars[e.Car]; ok {
		return c
	}
	c := &car{entry: e}
	s.cars[e.Car] = c
	s.order = append(s.order, e.Car)
	return c
}

func (s *Session) Config() Config         { return s.cfg }
func (s *Session) State() State           { return s.state }
func (s *Session) Started() time.Time     { return s.started }
func (s *Session) GreenAt() time.Time     { return s.green }
func (s *Session) CheckeredAt() time.Time { return s.checkered }
func (s *Session) FinishedAt() time.Time  { return s.finished }

func (s *Session) Entries() []Entry {
	out := make([]Entry, 0, len(s.order))
	for _, n := range s.order {
		out = append(out, s.cars[n].entry)
	}
	return out
}

// Flag times are kept to the millisecond, like crossings and the database:
// a crossing in the same millisecond as the green flag counts.
func ms(t time.Time) time.Time { return t.Truncate(time.Millisecond) }

// Start gives the green flag. Crossings before it don't count.
func (s *Session) Start(at time.Time) {
	at = ms(at)
	if s.state == Scheduled || s.state == Countdown {
		s.state = Running
		s.started = at
		s.green = time.Time{}
	}
}

// Arm starts the countdown to the green flag: Tick gives it, d after at.
func (s *Session) Arm(at time.Time, d time.Duration) {
	if s.state == Scheduled {
		s.state = Countdown
		s.green = ms(at).Add(d)
	}
}

// Hold stops the countdown: the session waits for a new start.
func (s *Session) Hold() {
	if s.state == Countdown {
		s.state = Scheduled
		s.green = time.Time{}
	}
}

// Checker shows the checkered flag: every car's next crossing finishes it.
func (s *Session) Checker(at time.Time) {
	at = ms(at)
	if s.state == Running {
		s.state = Checkered
		s.checkered = at
		s.finishIfAllDone(at)
	}
}

// Finish ends the session now; cars still running keep the laps they have.
func (s *Session) Finish(at time.Time) {
	at = ms(at)
	if s.state == Running || s.state == Checkered {
		s.state = Finished
		s.finished = at
	}
}

func (s *Session) Abort(at time.Time) {
	at = ms(at)
	if s.state != Finished {
		s.state = Aborted
		s.finished = at
		s.green = time.Time{}
	}
}

// Deadline is when the time limit runs out, or zero.
func (s *Session) Deadline() time.Time {
	if s.cfg.Duration <= 0 || s.started.IsZero() {
		return time.Time{}
	}
	return s.started.Add(s.cfg.Duration)
}

// Grace is how long after the checkered flag the session waits for the
// slowest car before it ends anyway: three of the slowest best laps, 20 s to
// 2 min.
func (s *Session) Grace() time.Duration {
	var slow int64
	for _, c := range s.cars {
		if c.best > slow {
			slow = c.best
		}
	}
	g := 3 * time.Duration(slow) * time.Millisecond
	if g < 20*time.Second {
		g = 20 * time.Second
	}
	if g > 2*time.Minute {
		g = 2 * time.Minute
	}
	return g
}

// Tick moves the session on with the clock: the checkered flag when the time
// runs out, and the end when the grace after it runs out.
func (s *Session) Tick(now time.Time) {
	if s.state == Countdown && !now.Before(s.green) {
		s.Start(s.green)
	}
	if d := s.Deadline(); s.state == Running && !d.IsZero() && !now.Before(d) {
		s.Checker(d)
	}
	if s.state == Checkered && now.Sub(s.checkered) >= s.Grace() {
		s.Finish(now)
	}
}

// Apply counts one crossing.
func (s *Session) Apply(p Pass) Event {
	ev := Event{Kind: EvIgnored, Car: p.Car}
	if s.state == Countdown || s.state == Running || s.state == Checkered {
		s.Tick(p.Wall)
	}
	if s.state != Running && s.state != Checkered {
		return ev
	}
	if p.Wall.Before(s.started) {
		return ev
	}
	c, ok := s.cars[p.Car]
	if !ok {
		if !s.cfg.Open {
			return ev
		}
		c = s.add(Entry{Car: p.Car})
	}
	ev.Driver = c.entry.Driver
	if c.finished {
		return ev
	}

	switch {
	case !c.crossed:
		c.crossed, c.boot, c.lastT, c.lastWall = true, p.Boot, p.TMs, p.Wall
		c.reachedAt = []time.Time{p.Wall}
		ev.Kind = EvStart
		if s.state == Checkered {
			// Never started and the flag is out: nothing more to count.
			c.finished = true
			ev.Finished = true
			s.finishIfAllDone(p.Wall)
		}
		return ev
	case c.boot != p.Boot || p.TMs < c.lastT:
		// A different arch boot: the two clocks can't be compared.
		c.boot, c.lastT, c.lastWall = p.Boot, p.TMs, p.Wall
		ev.Kind = EvRestart
		return ev
	}

	d := p.TMs - c.lastT
	if time.Duration(d)*time.Millisecond < s.cfg.MinLap {
		ev.Kind = EvTooSoon
		ev.Ms = d
		return ev
	}
	n := len(c.laps) + 1
	c.laps = append(c.laps, Lap{N: n, Ms: d, Wall: p.Wall})
	c.reachedAt = append(c.reachedAt, p.Wall)
	c.lastT, c.lastWall = p.TMs, p.Wall
	ev.Kind, ev.Lap, ev.Ms = EvLap, n, d
	if c.best == 0 || d < c.best {
		c.best, c.bestAt = d, p.Wall
		ev.PersonalBest = true
	}
	if s.best == 0 || d < s.best {
		s.best = d
		ev.SessionBest = true
	}

	if s.state == Running && s.cfg.Kind == Race && s.cfg.Laps > 0 && n >= s.cfg.Laps {
		s.state, s.checkered = Checkered, p.Wall
	}
	if s.state == Checkered {
		c.finished = true
		ev.Finished = true
		s.finishIfAllDone(p.Wall)
	}
	return ev
}

// The session ends early once every car that started has finished.
func (s *Session) finishIfAllDone(at time.Time) {
	if s.state != Checkered {
		return
	}
	for _, c := range s.cars {
		if c.crossed && !c.finished {
			return
		}
	}
	s.Finish(at)
}

type Standing struct {
	Pos     int    `json:"pos"`
	Car     int    `json:"car"`
	Driver  string `json:"driver"`
	Laps    int    `json:"laps"`
	LastMs  int64  `json:"last_ms"`
	BestMs  int64  `json:"best_ms"`
	BestLap int    `json:"best_lap"`
	TotalMs int64  `json:"total_ms"`
	GapMs   int64  `json:"gap_ms"`   // behind the leader; best lap or race time
	GapLaps int    `json:"gap_laps"` // race: laps behind the leader
	IntMs   int64  `json:"int_ms"`   // the same, to the car one place ahead
	IntLaps int    `json:"int_laps"`
	// LastCrossMs is the wall time of the car's last counted crossing (its
	// start or its last lap), 0 before it starts: screens use it to estimate
	// where the car is on the track.
	LastCrossMs int64 `json:"last_cross_ms"`
	Finished    bool  `json:"finished"`
	Started     bool  `json:"started"`
	Laplist     []Lap `json:"laps_list,omitempty"`
}

func (s *Session) Standings() []Standing {
	cars := make([]*car, 0, len(s.cars))
	pos := map[int]int{}
	for i, n := range s.order {
		cars = append(cars, s.cars[n])
		pos[n] = i
	}
	if s.cfg.Kind == Race {
		sort.SliceStable(cars, func(i, j int) bool {
			a, b := cars[i], cars[j]
			if a.crossed != b.crossed {
				return a.crossed
			}
			if len(a.laps) != len(b.laps) {
				return len(a.laps) > len(b.laps)
			}
			if a.crossed {
				ta, tb := a.reachedAt[len(a.laps)], b.reachedAt[len(b.laps)]
				if !ta.Equal(tb) {
					return ta.Before(tb)
				}
			}
			return pos[a.entry.Car] < pos[b.entry.Car]
		})
	} else {
		sort.SliceStable(cars, func(i, j int) bool {
			a, b := cars[i], cars[j]
			if (a.best > 0) != (b.best > 0) {
				return a.best > 0
			}
			if a.best != b.best {
				return a.best < b.best
			}
			if !a.bestAt.Equal(b.bestAt) {
				return a.bestAt.Before(b.bestAt)
			}
			if len(a.laps) != len(b.laps) {
				return len(a.laps) > len(b.laps)
			}
			return pos[a.entry.Car] < pos[b.entry.Car]
		})
	}

	out := make([]Standing, len(cars))
	var lead *car
	if len(cars) > 0 {
		lead = cars[0]
	}
	for i, c := range cars {
		st := Standing{
			Pos: i + 1, Car: c.entry.Car, Driver: c.entry.Driver, Laps: len(c.laps),
			BestMs: c.best, Finished: c.finished, Started: c.crossed,
			Laplist: append([]Lap(nil), c.laps...),
		}
		for _, l := range c.laps {
			st.TotalMs += l.Ms
			if l.Ms == c.best && st.BestLap == 0 {
				st.BestLap = l.N
			}
		}
		if n := len(c.laps); n > 0 {
			st.LastMs = c.laps[n-1].Ms
		}
		if c.crossed {
			st.LastCrossMs = c.reachedAt[len(c.laps)].UnixMilli()
		}
		if i > 0 {
			st.GapMs, st.GapLaps = s.behind(c, lead)
			st.IntMs, st.IntLaps = s.behind(c, cars[i-1])
		}
		out[i] = st
	}
	return out
}

// behind is how far c is behind ahead: best lap difference in practice and
// qualifying; in a race, time at the same lap count, or whole laps.
func (s *Session) behind(c, ahead *car) (ms int64, laps int) {
	if s.cfg.Kind != Race {
		if c.best > 0 && ahead.best > 0 {
			return c.best - ahead.best, 0
		}
		return 0, 0
	}
	if !c.crossed || !ahead.crossed {
		return 0, 0
	}
	n := len(c.laps)
	if n == len(ahead.laps) {
		return c.reachedAt[n].Sub(ahead.reachedAt[n]).Milliseconds(), 0
	}
	return 0, len(ahead.laps) - n
}

// Best is the session's best lap so far, 0 if none.
func (s *Session) Best() int64 { return s.best }
