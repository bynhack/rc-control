package fleet

// What a P4 shows about its station, sent to rc/dev/{id}/info whenever it
// changes (checked every second) and at least every 10 s:
//
//	{station: {id, name, phrase, track}, tx: "ok" | "old" | "unknown",
//	 job: {state, msg} | null, car: {name, no, online} | null,
//	 race: {session, state, laps, last_ms, best_ms, pos, of, best_all_ms, end_ms, go_in_ms} | null}
//
// A race in state "countdown" carries go_in_ms: the green flag comes that many
// milliseconds after this message was sent. The P4 shows the start lights and
// holds the car's throttle until then, by its own clock from the moment the
// message arrived, so it needs no wall clock and a late message only shortens
// the wait. The info is sent again every second while the lights run, and at
// once when a session changes state (KickInfo).
//
// tx says whether the P4's ELRS module holds the station's phrase. A P4 asks
// for a new phrase from its screen on rc/dev/{id}/req: {phrase}. The server
// saves it and writes the transmitter as the fleet page does (WriteTX).

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"log/slog"
	"strings"
	"time"
)

// Race is a car's place in its track's current session.
type Race struct {
	Session   string `json:"session"`
	State     string `json:"state"`
	Laps      int    `json:"laps"`
	LastMs    int64  `json:"last_ms"`
	BestMs    int64  `json:"best_ms"`
	Pos       int    `json:"pos"`
	Of        int    `json:"of"`
	BestAllMs int64  `json:"best_all_ms"` // the session's best lap, any car
	EndMs     int64  `json:"end_ms"`      // a timed session's end (wall time), 0 if none
	GreenMs   int64  `json:"-"`           // countdown: the green flag (wall time)
	GoInMs    int64  `json:"go_in_ms,omitempty"`
}

// KickInfo sends the P4s their info now instead of at the next second.
func (f *Fleet) KickInfo() {
	select {
	case f.kick <- struct{}{}:
	default:
	}
}

// RaceFunc gives a car's race on a track now, nil when it has none.
type RaceFunc func(track, car int) *Race

func (f *Fleet) SetRace(fn RaceFunc) { f.race = fn }

type infoStation struct {
	ID     int    `json:"id"`
	Name   string `json:"name"`
	Phrase string `json:"phrase"`
	Track  int    `json:"track"`
}

type infoCar struct {
	Name   string `json:"name"`
	No     int    `json:"no"`
	Online bool   `json:"online"`
}

type info struct {
	Station *infoStation `json:"station"`
	TX      string       `json:"tx"`
	Job     *StationJob  `json:"job"`
	Car     *infoCar     `json:"car"`
	Race    *Race        `json:"race"`
}

// RunInfo sends each online P4 its info until ctx ends.
func (f *Fleet) RunInfo(ctx context.Context) {
	last := map[string][]byte{}
	sent := map[string]time.Time{}
	tick := time.NewTicker(time.Second)
	defer tick.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-tick.C:
		case <-f.kick:
		}
		sts, err := f.st.Stations()
		if err != nil {
			continue
		}
		devs, err := f.st.Devices()
		if err != nil {
			continue
		}
		for _, s := range sts {
			if s.Wheel == "" {
				continue
			}
			ws, online := f.stateOf(s.Wheel)
			if !online {
				delete(last, s.Wheel)
				continue
			}
			in := info{Station: &infoStation{ID: s.ID, Name: s.Name, Phrase: s.Phrase, Track: s.Track}, TX: "unknown"}
			uid := UID(s.Phrase)
			if ws.TxUID != nil && uid != nil {
				in.TX = "old"
				if sameUID(ws.TxUID, uid) {
					in.TX = "ok"
				}
			}
			f.mu.Lock()
			if j := f.jobs[s.ID]; j != nil {
				c := *j
				in.Job = &c
			}
			f.mu.Unlock()
			// the car whose receiver holds this station's UID
			for _, d := range devs {
				if d.Kind != "car" || uid == nil {
					continue
				}
				var cs struct {
					RxUID []int `json:"rx_uid"`
					Car   int   `json:"car"`
				}
				f.mu.Lock()
				l := f.live[d.ID]
				var on bool
				if l != nil && l.state != nil {
					json.Unmarshal(l.state, &cs)
					on = l.online
				}
				f.mu.Unlock()
				if !sameUID(cs.RxUID, uid) {
					continue
				}
				in.Car = &infoCar{Name: d.Name, No: cs.Car, Online: on}
				if f.race != nil && cs.Car > 0 {
					in.Race = f.race(s.Track, cs.Car)
					if r := in.Race; r != nil && r.GreenMs > 0 {
						// taken as late as possible: the P4 counts from when it arrives
						if r.GoInMs = r.GreenMs - time.Now().UnixMilli(); r.GoInMs < 1 {
							r.GoInMs = 1
						}
					}
				}
				break
			}
			b, _ := json.Marshal(in)
			if bytes.Equal(b, last[s.Wheel]) && time.Since(sent[s.Wheel]) < 10*time.Second {
				continue
			}
			if err := f.pub("rc/dev/"+s.Wheel+"/info", b); err != nil {
				slog.Warn("info", "wheel", s.Wheel, "err", err)
				continue
			}
			last[s.Wheel], sent[s.Wheel] = b, time.Now()
		}
	}
}

// request handles rc/dev/{id}/req from a P4.
func (f *Fleet) request(id string, payload []byte) {
	var req struct {
		Phrase *string `json:"phrase"`
	}
	if json.Unmarshal(payload, &req) != nil || req.Phrase == nil {
		return
	}
	if err := f.PhraseFromWheel(id, *req.Phrase); err != nil {
		slog.Warn("phrase from P4", "id", id, "err", err)
		// show it on the P4 (through info) and on the page
		if st := f.stationOf(id); st != 0 {
			f.stationJob(st, "failed", err.Error())
		}
	}
}

func (f *Fleet) stationOf(wheel string) int {
	sts, err := f.st.Stations()
	if err != nil {
		return 0
	}
	for _, s := range sts {
		if s.Wheel == wheel {
			return s.ID
		}
	}
	return 0
}

// PhraseFromWheel saves a phrase typed on a P4 for its station and writes its
// transmitter (moving a linked car first, as from the page).
func (f *Fleet) PhraseFromWheel(id, phrase string) error {
	phrase = strings.TrimSpace(phrase)
	if UID(phrase) == nil {
		return errors.New("短语不能用")
	}
	n := f.stationOf(id)
	if n == 0 {
		return errors.New("这台 P4 没有驾驶台")
	}
	st, err := f.st.Station(n)
	if err != nil {
		return err
	}
	if st.Phrase != phrase {
		st.Phrase = phrase
		if err := f.st.UpdateStation(st); err != nil {
			return err
		}
		f.Touch()
	}
	slog.Info("phrase set on the P4", "station", st.Name)
	return f.WriteTX(n)
}
