package store

import (
	"database/sql"
	"errors"
	"time"
)

// Fleet tables (phase 3): the devices that log in to the broker, and the
// driver stations (one P4 wheel and its ELRS transmitter each).
const fleetSchema = `
CREATE TABLE IF NOT EXISTS devices (
	id           TEXT PRIMARY KEY,           -- eFuse MAC, 12 lowercase hex digits
	kind         TEXT NOT NULL,              -- car | wheel | arch
	name         TEXT NOT NULL DEFAULT '',
	mqtt_pass    TEXT NOT NULL,
	station      INTEGER NOT NULL DEFAULT 0, -- car: the station it was last paired to
	created_ms   INTEGER NOT NULL,
	last_seen_ms INTEGER NOT NULL DEFAULT 0,
	hello        TEXT NOT NULL DEFAULT '{}', -- the device's last hello message
	ir           INTEGER NOT NULL DEFAULT 0, -- car: the code its IR lap transponder sends (1-15), given by the server
	track        INTEGER NOT NULL DEFAULT 0  -- arch: the track whose finish line it is on
);
CREATE TABLE IF NOT EXISTS stations (
	id     INTEGER PRIMARY KEY,
	name   TEXT NOT NULL,
	track  INTEGER NOT NULL DEFAULT 1,
	phrase TEXT NOT NULL DEFAULT '',         -- ELRS binding phrase of the station's transmitter
	wheel  TEXT NOT NULL DEFAULT ''          -- device id of the station's P4, once it is online
);
`

var ErrNotFound = errors.New("not found")

type Device struct {
	ID         string `json:"id"`
	Kind       string `json:"kind"`
	Name       string `json:"name"`
	MQTTPass   string `json:"-"`
	Station    int    `json:"station"`
	CreatedMs  int64  `json:"created_ms"`
	LastSeenMs int64  `json:"last_seen_ms"`
	Hello      string `json:"-"`
	Track      int    `json:"track,omitempty"` // an arch's track
	IR         int    `json:"ir"`              // a car's lap transponder code, assigned by the server (fleet.assignIR)
}

type Station struct {
	ID     int    `json:"id"`
	Name   string `json:"name"`
	Track  int    `json:"track"`
	Phrase string `json:"phrase"`
	Wheel  string `json:"wheel"`
}

const deviceCols = `id, kind, name, mqtt_pass, station, created_ms, last_seen_ms, hello, ir, track`

// migrate adds columns that came after a database was made.
func migrate(db *sql.DB) error {
	for _, c := range [][2]string{{"devices", "ir"}, {"devices", "track"}, {"sessions", "countdown_ms"}} {
		var n int
		if err := db.QueryRow(`SELECT COUNT(*) FROM pragma_table_info(?) WHERE name = ?`, c[0], c[1]).Scan(&n); err != nil {
			return err
		}
		if n == 0 {
			if _, err := db.Exec(`ALTER TABLE ` + c[0] + ` ADD COLUMN ` + c[1] + ` INTEGER NOT NULL DEFAULT 0`); err != nil {
				return err
			}
		}
	}
	return nil
}

func scanDevice(sc interface{ Scan(...any) error }) (*Device, error) {
	var d Device
	err := sc.Scan(&d.ID, &d.Kind, &d.Name, &d.MQTTPass, &d.Station, &d.CreatedMs, &d.LastSeenMs, &d.Hello, &d.IR, &d.Track)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, ErrNotFound
	}
	return &d, err
}

func (s *Store) Device(id string) (*Device, error) {
	return scanDevice(s.db.QueryRow(`SELECT `+deviceCols+` FROM devices WHERE id = ?`, id))
}

func (s *Store) Devices() ([]*Device, error) {
	rows, err := s.db.Query(`SELECT ` + deviceCols + ` FROM devices ORDER BY kind, name, id`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []*Device
	for rows.Next() {
		d, err := scanDevice(rows)
		if err != nil {
			return nil, err
		}
		out = append(out, d)
	}
	return out, rows.Err()
}

// PutDevice adds a device, or gives an existing one a new kind and password
// (provisioning the same board again).
func (s *Store) PutDevice(d *Device) error {
	if d.CreatedMs == 0 {
		d.CreatedMs = time.Now().UnixMilli()
	}
	_, err := s.db.Exec(`INSERT INTO devices (id, kind, name, mqtt_pass, created_ms) VALUES (?, ?, ?, ?, ?)
		ON CONFLICT(id) DO UPDATE SET kind = excluded.kind, mqtt_pass = excluded.mqtt_pass,
		name = CASE WHEN excluded.name <> '' THEN excluded.name ELSE devices.name END`,
		d.ID, d.Kind, d.Name, d.MQTTPass, d.CreatedMs)
	return err
}

func (s *Store) SetDeviceName(id, name string) error {
	return s.exec1(`UPDATE devices SET name = ? WHERE id = ?`, name, id)
}

func (s *Store) SetDeviceIR(id string, ir int) error {
	return s.exec1(`UPDATE devices SET ir = ? WHERE id = ?`, ir, id)
}

func (s *Store) SetDeviceTrack(id string, track int) error {
	return s.exec1(`UPDATE devices SET track = ? WHERE id = ?`, track, id)
}

func (s *Store) SetDeviceStation(id string, station int) error {
	return s.exec1(`UPDATE devices SET station = ? WHERE id = ?`, station, id)
}

func (s *Store) SetDeviceSeen(id string, at time.Time) error {
	_, err := s.db.Exec(`UPDATE devices SET last_seen_ms = ? WHERE id = ?`, at.UnixMilli(), id)
	return err
}

func (s *Store) SetDeviceHello(id, hello string) error {
	_, err := s.db.Exec(`UPDATE devices SET hello = ? WHERE id = ?`, hello, id)
	return err
}

func (s *Store) DeleteDevice(id string) error {
	return s.exec1(`DELETE FROM devices WHERE id = ?`, id)
}

func (s *Store) Stations() ([]*Station, error) {
	rows, err := s.db.Query(`SELECT id, name, track, phrase, wheel FROM stations ORDER BY track, id`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []*Station
	for rows.Next() {
		var st Station
		if err := rows.Scan(&st.ID, &st.Name, &st.Track, &st.Phrase, &st.Wheel); err != nil {
			return nil, err
		}
		out = append(out, &st)
	}
	return out, rows.Err()
}

func (s *Store) Station(id int) (*Station, error) {
	var st Station
	err := s.db.QueryRow(`SELECT id, name, track, phrase, wheel FROM stations WHERE id = ?`, id).
		Scan(&st.ID, &st.Name, &st.Track, &st.Phrase, &st.Wheel)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, ErrNotFound
	}
	return &st, err
}

func (s *Store) AddStation(st *Station) error {
	res, err := s.db.Exec(`INSERT INTO stations (name, track, phrase, wheel) VALUES (?, ?, ?, ?)`,
		st.Name, st.Track, st.Phrase, st.Wheel)
	if err != nil {
		return err
	}
	id, _ := res.LastInsertId()
	st.ID = int(id)
	return nil
}

func (s *Store) UpdateStation(st *Station) error {
	return s.exec1(`UPDATE stations SET name = ?, track = ?, phrase = ?, wheel = ? WHERE id = ?`,
		st.Name, st.Track, st.Phrase, st.Wheel, st.ID)
}

func (s *Store) DeleteStation(id int) error {
	if err := s.exec1(`DELETE FROM stations WHERE id = ?`, id); err != nil {
		return err
	}
	_, err := s.db.Exec(`UPDATE devices SET station = 0 WHERE station = ?`, id)
	return err
}

// exec1 runs a statement that must touch exactly one row.
func (s *Store) exec1(q string, args ...any) error {
	res, err := s.db.Exec(q, args...)
	if err != nil {
		return err
	}
	if n, _ := res.RowsAffected(); n == 0 {
		return ErrNotFound
	}
	return nil
}
