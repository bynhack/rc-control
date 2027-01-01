// Package arch reads the finish-line arch's event lines (firmware/lap-arch)
// and turns its crossings into timing passes.
//
// The arch prints one JSON object per line. Every crossing comes out as
// exactly one of "start", "lap" or "too_soon" (its own lap logic); "pass" is
// the plain crossing a later firmware sends. The server keeps only the
// crossing (car, t_ms, frames, span) and does its own lap logic per session.
package arch

import (
	"encoding/json"
	"fmt"
	"sync"
	"time"

	"github.com/bynhack/rc-control/server/internal/timing"
)

type Line struct {
	Ev     string `json:"ev"`
	Car    int    `json:"car"`
	TMs    *int64 `json:"t_ms"`
	Frames int    `json:"frames"`
	SpanMs int64  `json:"span_ms"`
	BootID string `json:"boot_id"`
	Seq    int64  `json:"seq"`
	SentMs *int64 `json:"sent_ms"` // over MQTT: the arch's clock when it sent this, which may be long after t_ms
}

func IsCrossing(ev string) bool {
	return ev == "pass" || ev == "start" || ev == "lap" || ev == "too_soon"
}

// Source is one arch. It numbers the arch's boots and maps its clock to wall
// time.
type Source struct {
	ID string

	mu      sync.Mutex
	boot    string
	boots   int
	offset  int64 // wall ms - arch ms, smallest seen in this boot
	haveOff bool
	lastT   int64
	lastSeq int64

	// After a reconnect or a server restart the server can't tell whether
	// the arch reset. If the first crossing's clock carries straight on from
	// this candidate, it is the same boot and no lap is lost.
	cand    string
	candOff int64
	candT   int64

	// The last saved crossing's boot and number: one sent again after a
	// server restart is dropped.
	resBoot string
	resSeq  int64
	resOff  int64
}

// ResumeSlack is how far the clock offset may move across a reconnect and
// still count as the same arch boot.
const ResumeSlack = 2000 // ms

func NewSource(id string) *Source {
	s := &Source{ID: id}
	s.NewBoot("")
	return s
}

// NewBoot starts a new arch clock: after a reboot, or when the server can't
// tell (a reconnect). Lap times are never taken across two boots.
func (s *Source) NewBoot(id string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.newBootLocked(id)
}

// Resume offers the arch's last known crossing (from the database) as the
// boot to carry on with, if the clock fits.
func (s *Source) Resume(boot string, seq, t int64, wall time.Time) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.cand, s.candT, s.candOff = boot, t, wall.UnixMilli()-t
	s.resBoot, s.resSeq, s.resOff = boot, seq, s.candOff
}

func (s *Source) newBootLocked(id string) {
	s.cand = ""
	if id == "" && s.haveOff {
		s.cand, s.candOff, s.candT = s.boot, s.offset, s.lastT
	}
	s.boots++
	if id == "" {
		id = fmt.Sprintf("%s-%d-%d", s.ID, time.Now().UnixMilli(), s.boots)
	}
	s.boot, s.haveOff, s.lastSeq = id, false, 0
	if id == s.resBoot {
		s.lastSeq, s.offset, s.haveOff = s.resSeq, s.resOff, true // the same clock as before the restart
	}
}

// Handle reads one line received at recv. It returns a pass for a crossing,
// and ok=false for everything else (other events, log lines, duplicates).
func (s *Source) Handle(raw []byte, recv time.Time) (timing.Pass, bool) {
	var l Line
	if len(raw) == 0 || raw[0] != '{' || json.Unmarshal(raw, &l) != nil {
		return timing.Pass{}, false
	}
	if l.Ev == "" && l.BootID != "" {
		l.Ev = "pass" // rc/arch/{id}/pass payloads may leave it out
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if l.Ev == "boot" {
		s.newBootLocked(l.BootID)
		s.cand = "" // it really did reset
		return timing.Pass{}, false
	}
	if !IsCrossing(l.Ev) || l.TMs == nil || l.Car <= 0 {
		return timing.Pass{}, false
	}
	if l.BootID != "" && l.BootID != s.boot {
		s.newBootLocked(l.BootID)
	}
	if l.Seq > 0 {
		if l.Seq <= s.lastSeq {
			return timing.Pass{}, false // replayed after a reconnect
		}
		s.lastSeq = l.Seq
	}
	t := *l.TMs
	if s.cand != "" && l.BootID == "" {
		off := recv.UnixMilli() - t
		if t >= s.candT && off-s.candOff < ResumeSlack && s.candOff-off < ResumeSlack {
			s.boot, s.offset, s.haveOff = s.cand, s.candOff, true
		}
	}
	s.cand = ""
	s.lastT = t
	// The line can only arrive after the crossing, so the smallest
	// (arrival - arch time) seen is the best estimate of the clock offset.
	// A crossing held back while the arch was offline carries the time it was
	// sent, so it still lands at the right moment.
	ref := t
	if l.SentMs != nil {
		ref = *l.SentMs
	}
	off := recv.UnixMilli() - ref
	if !s.haveOff || off < s.offset {
		s.offset, s.haveOff = off, true
	}
	return timing.Pass{
		Arch: s.ID, Boot: s.boot, Seq: l.Seq, Car: l.Car, TMs: t,
		Frames: l.Frames, SpanMs: l.SpanMs,
		Wall: time.UnixMilli(t + s.offset),
	}, true
}
