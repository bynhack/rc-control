// Package store keeps the venue's data in one SQLite file.
//
// Raw passes are never deleted: laps and results can always be rebuilt from
// them (after a restart, or when a marshal corrects a lap). The laps table is
// a copy kept for queries such as the day's best laps.
package store

import (
	"database/sql"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"time"

	_ "modernc.org/sqlite"

	"github.com/bynhack/rc-control/server/internal/timing"
)

const schema = `
CREATE TABLE IF NOT EXISTS tracks (
	id         INTEGER PRIMARY KEY,
	name       TEXT NOT NULL,
	min_lap_ms INTEGER NOT NULL DEFAULT 2000
);
CREATE TABLE IF NOT EXISTS passes (
	id      INTEGER PRIMARY KEY,
	track   INTEGER NOT NULL,
	arch    TEXT NOT NULL,
	boot    TEXT NOT NULL,
	seq     INTEGER NOT NULL,
	car     INTEGER NOT NULL,
	t_ms    INTEGER NOT NULL,
	frames  INTEGER NOT NULL,
	span_ms INTEGER NOT NULL,
	wall_ms INTEGER NOT NULL,
	recv_ms INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS passes_track_wall ON passes(track, wall_ms);
CREATE TABLE IF NOT EXISTS sessions (
	id           INTEGER PRIMARY KEY,
	track        INTEGER NOT NULL,
	kind         TEXT NOT NULL,
	name         TEXT NOT NULL,
	duration_ms  INTEGER NOT NULL,
	laps         INTEGER NOT NULL,
	open         INTEGER NOT NULL,
	min_lap_ms   INTEGER NOT NULL,
	entries      TEXT NOT NULL,
	state        TEXT NOT NULL,
	created_ms   INTEGER NOT NULL,
	started_ms   INTEGER NOT NULL DEFAULT 0,
	checkered_ms INTEGER NOT NULL DEFAULT 0,
	finished_ms  INTEGER NOT NULL DEFAULT 0,
	countdown_ms INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS sessions_track ON sessions(track, id);
CREATE TABLE IF NOT EXISTS laps (
	session_id INTEGER NOT NULL,
	track      INTEGER NOT NULL,
	car        INTEGER NOT NULL,
	driver     TEXT NOT NULL,
	lap        INTEGER NOT NULL,
	ms         INTEGER NOT NULL,
	wall_ms    INTEGER NOT NULL,
	PRIMARY KEY (session_id, car, lap)
);
CREATE INDEX IF NOT EXISTS laps_track_wall ON laps(track, wall_ms);
`

type Store struct{ db *sql.DB }

func Open(path string) (*Store, error) {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return nil, err
	}
	db, err := sql.Open("sqlite", "file:"+path+"?_pragma=journal_mode(WAL)&_pragma=busy_timeout(5000)&_pragma=foreign_keys(1)")
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(1) // one writer; SQLite serialises anyway
	if _, err := db.Exec(schema + fleetSchema); err != nil {
		db.Close()
		return nil, fmt.Errorf("schema: %w", err)
	}
	if err := migrate(db); err != nil {
		db.Close()
		return nil, fmt.Errorf("migrate: %w", err)
	}
	return &Store{db: db}, nil
}

func (s *Store) Close() error { return s.db.Close() }

type Track struct {
	ID       int    `json:"id"`
	Name     string `json:"name"`
	MinLapMs int64  `json:"min_lap_ms"`
}

// EnsureTracks makes tracks 1..n exist, named 赛道 N by default.
func (s *Store) EnsureTracks(n int) error {
	for i := 1; i <= n; i++ {
		if _, err := s.db.Exec(`INSERT OR IGNORE INTO tracks (id, name) VALUES (?, ?)`, i, fmt.Sprintf("赛道 %d", i)); err != nil {
			return err
		}
	}
	return nil
}

func (s *Store) Tracks() ([]Track, error) {
	rows, err := s.db.Query(`SELECT id, name, min_lap_ms FROM tracks ORDER BY id`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []Track
	for rows.Next() {
		var t Track
		if err := rows.Scan(&t.ID, &t.Name, &t.MinLapMs); err != nil {
			return nil, err
		}
		out = append(out, t)
	}
	return out, rows.Err()
}

type StoredPass struct {
	timing.Pass
	ID    int64     `json:"id"`
	Track int       `json:"track"`
	Recv  time.Time `json:"recv"`
}

func (s *Store) AddPass(track int, p timing.Pass, recv time.Time) (int64, error) {
	r, err := s.db.Exec(`INSERT INTO passes (track, arch, boot, seq, car, t_ms, frames, span_ms, wall_ms, recv_ms)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		track, p.Arch, p.Boot, p.Seq, p.Car, p.TMs, p.Frames, p.SpanMs, p.Wall.UnixMilli(), recv.UnixMilli())
	if err != nil {
		return 0, err
	}
	return r.LastInsertId()
}

// Passes returns a track's passes with from <= wall < to (to zero: no end),
// oldest first.
func (s *Store) Passes(track int, from, to time.Time) ([]StoredPass, error) {
	end := int64(1 << 62)
	if !to.IsZero() {
		end = to.UnixMilli()
	}
	return s.queryPasses(`SELECT id, track, arch, boot, seq, car, t_ms, frames, span_ms, wall_ms, recv_ms
		FROM passes WHERE track = ? AND wall_ms >= ? AND wall_ms < ? ORDER BY wall_ms, id`, track, from.UnixMilli(), end)
}

// LastArchPass is the newest pass from an arch, or nil.
func (s *Store) LastArchPass(arch string) (*StoredPass, error) {
	ps, err := s.queryPasses(`SELECT id, track, arch, boot, seq, car, t_ms, frames, span_ms, wall_ms, recv_ms
		FROM passes WHERE arch = ? ORDER BY id DESC LIMIT 1`, arch)
	if err != nil || len(ps) == 0 {
		return nil, err
	}
	return &ps[0], nil
}

// RecentPasses returns a track's last n passes, newest first.
func (s *Store) RecentPasses(track, n int) ([]StoredPass, error) {
	return s.queryPasses(`SELECT id, track, arch, boot, seq, car, t_ms, frames, span_ms, wall_ms, recv_ms
		FROM passes WHERE track = ? ORDER BY id DESC LIMIT ?`, track, n)
}

func (s *Store) queryPasses(q string, args ...any) ([]StoredPass, error) {
	rows, err := s.db.Query(q, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []StoredPass
	for rows.Next() {
		var p StoredPass
		var wall, recv int64
		if err := rows.Scan(&p.ID, &p.Track, &p.Arch, &p.Boot, &p.Seq, &p.Car, &p.TMs, &p.Frames, &p.SpanMs, &wall, &recv); err != nil {
			return nil, err
		}
		p.Wall, p.Recv = time.UnixMilli(wall), time.UnixMilli(recv)
		out = append(out, p)
	}
	return out, rows.Err()
}

type Session struct {
	ID         int64          `json:"id"`
	Track      int            `json:"track"`
	Kind       timing.Kind    `json:"kind"`
	Name       string         `json:"name"`
	DurationMs int64          `json:"duration_ms"`
	Laps       int            `json:"laps"`
	Open       bool           `json:"open"`
	MinLapMs   int64          `json:"min_lap_ms"`
	// CountdownMs is how long the start lights run before the green flag; 0: the
	// green flag comes at once.
	CountdownMs int64         `json:"countdown_ms"`
	Entries    []timing.Entry `json:"entries"`
	State      timing.State   `json:"state"`
	Created    time.Time      `json:"-"`
	Started    time.Time      `json:"-"`
	Checkered  time.Time      `json:"-"`
	Finished   time.Time      `json:"-"`
}

func (r Session) Config() timing.Config {
	return timing.Config{
		Kind: r.Kind, Duration: time.Duration(r.DurationMs) * time.Millisecond, Laps: r.Laps,
		MinLap: time.Duration(r.MinLapMs) * time.Millisecond, Open: r.Open,
	}
}

func ms(t time.Time) int64 {
	if t.IsZero() {
		return 0
	}
	return t.UnixMilli()
}

func fromMs(v int64) time.Time {
	if v == 0 {
		return time.Time{}
	}
	return time.UnixMilli(v)
}

func (s *Store) CreateSession(r *Session) error {
	e, _ := json.Marshal(r.Entries)
	res, err := s.db.Exec(`INSERT INTO sessions (track, kind, name, duration_ms, laps, open, min_lap_ms, entries, state, created_ms, countdown_ms)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		r.Track, r.Kind, r.Name, r.DurationMs, r.Laps, r.Open, r.MinLapMs, string(e), r.State, ms(r.Created), r.CountdownMs)
	if err != nil {
		return err
	}
	r.ID, err = res.LastInsertId()
	return err
}

// UpdateSession saves the state, the flag times and the entries (an open
// session gains entries as cars join).
func (s *Store) UpdateSession(r *Session) error {
	e, _ := json.Marshal(r.Entries)
	_, err := s.db.Exec(`UPDATE sessions SET state = ?, entries = ?, started_ms = ?, checkered_ms = ?, finished_ms = ? WHERE id = ?`,
		r.State, string(e), ms(r.Started), ms(r.Checkered), ms(r.Finished), r.ID)
	return err
}

const sessionCols = `id, track, kind, name, duration_ms, laps, open, min_lap_ms, entries, state, created_ms, started_ms, checkered_ms, finished_ms, countdown_ms`

func scanSession(sc interface{ Scan(...any) error }) (*Session, error) {
	var r Session
	var entries string
	var created, started, checkered, finished int64
	if err := sc.Scan(&r.ID, &r.Track, &r.Kind, &r.Name, &r.DurationMs, &r.Laps, &r.Open, &r.MinLapMs,
		&entries, &r.State, &created, &started, &checkered, &finished, &r.CountdownMs); err != nil {
		return nil, err
	}
	if err := json.Unmarshal([]byte(entries), &r.Entries); err != nil {
		return nil, err
	}
	r.Created, r.Started, r.Checkered, r.Finished = fromMs(created), fromMs(started), fromMs(checkered), fromMs(finished)
	return &r, nil
}

func (s *Store) Session(id int64) (*Session, error) {
	r, err := scanSession(s.db.QueryRow(`SELECT `+sessionCols+` FROM sessions WHERE id = ?`, id))
	if err == sql.ErrNoRows {
		return nil, nil
	}
	return r, err
}

// LatestSession is the track's newest session, or nil.
func (s *Store) LatestSession(track int) (*Session, error) {
	r, err := scanSession(s.db.QueryRow(`SELECT `+sessionCols+` FROM sessions WHERE track = ? ORDER BY id DESC LIMIT 1`, track))
	if err == sql.ErrNoRows {
		return nil, nil
	}
	return r, err
}

// Sessions lists a track's sessions, newest first (track 0: all tracks).
func (s *Store) Sessions(track, limit int) ([]*Session, error) {
	rows, err := s.db.Query(`SELECT `+sessionCols+` FROM sessions WHERE (? = 0 OR track = ?) ORDER BY id DESC LIMIT ?`, track, track, limit)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []*Session
	for rows.Next() {
		r, err := scanSession(rows)
		if err != nil {
			return nil, err
		}
		out = append(out, r)
	}
	return out, rows.Err()
}

type LapRow struct {
	Session int64     `json:"session"`
	Car     int       `json:"car"`
	Driver  string    `json:"driver"`
	Lap     int       `json:"lap"`
	Ms      int64     `json:"ms"`
	Wall    time.Time `json:"wall"`
}

func (s *Store) AddLap(track int, l LapRow) error {
	_, err := s.db.Exec(`INSERT OR REPLACE INTO laps (session_id, track, car, driver, lap, ms, wall_ms) VALUES (?, ?, ?, ?, ?, ?, ?)`,
		l.Session, track, l.Car, l.Driver, l.Lap, l.Ms, l.Wall.UnixMilli())
	return err
}

// ReplaceLaps rewrites a session's laps after it was rebuilt from passes.
func (s *Store) ReplaceLaps(track int, session int64, laps []LapRow) error {
	tx, err := s.db.Begin()
	if err != nil {
		return err
	}
	defer tx.Rollback()
	if _, err := tx.Exec(`DELETE FROM laps WHERE session_id = ?`, session); err != nil {
		return err
	}
	for _, l := range laps {
		if _, err := tx.Exec(`INSERT INTO laps (session_id, track, car, driver, lap, ms, wall_ms) VALUES (?, ?, ?, ?, ?, ?, ?)`,
			session, track, l.Car, l.Driver, l.Lap, l.Ms, l.Wall.UnixMilli()); err != nil {
			return err
		}
	}
	return tx.Commit()
}

type Best struct {
	Driver  string    `json:"driver"`
	Car     int       `json:"car"`
	Ms      int64     `json:"ms"`
	Session int64     `json:"session"`
	Wall    time.Time `json:"wall"`
}

// BestLaps is each driver's best lap on a track since a time, fastest first.
// A lap without a driver name counts for its car. Laps from aborted sessions
// don't count.
func (s *Store) BestLaps(track int, since time.Time, limit int) ([]Best, error) {
	rows, err := s.db.Query(`
		SELECT l.driver, l.car, l.ms, l.session_id, l.wall_ms FROM laps l
		JOIN sessions s ON s.id = l.session_id
		WHERE l.track = ? AND l.wall_ms >= ? AND s.state != 'aborted'
		ORDER BY l.ms, l.wall_ms`, track, since.UnixMilli())
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	seen := map[string]bool{}
	var out []Best
	for rows.Next() {
		var b Best
		var wall int64
		if err := rows.Scan(&b.Driver, &b.Car, &b.Ms, &b.Session, &wall); err != nil {
			return nil, err
		}
		key := "d:" + b.Driver
		if b.Driver == "" {
			key = fmt.Sprintf("c:%d", b.Car)
		}
		if seen[key] || len(out) >= limit {
			continue
		}
		seen[key] = true
		b.Wall = time.UnixMilli(wall)
		out = append(out, b)
	}
	return out, rows.Err()
}
