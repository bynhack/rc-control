package fleet

// Jobs that take several devices, run in the background:
//
// Pair (car -> station): if the car's receiver is bound to a station whose P4
// is online and linked to it, that P4 first tells the receiver to start its
// WiFi ("Enable Rx WiFi"), so the car needs no power cycle. Then the car
// writes the new UID into its receiver.
//
// WriteTX (station): the station's P4 writes the station's UID into its ELRS
// module. A car still bound to the module's old UID is moved first, through
// the old link, so it is not stranded.

import (
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"time"
)

type devState struct {
	Link   bool  `json:"link"`
	Engine bool  `json:"engine"`
	RxUID  []int `json:"rx_uid"`
	TxUID  []int `json:"tx_uid"`
}

// stateOf is a device's last reported state (zero if none or offline).
func (f *Fleet) stateOf(id string) (devState, bool) {
	f.mu.Lock()
	defer f.mu.Unlock()
	var st devState
	l := f.live[id]
	if l == nil || !l.online || l.state == nil {
		return st, false
	}
	json.Unmarshal(l.state, &st)
	return st, true
}

// waitCmd waits for command cid on a device to finish.
func (f *Fleet) waitCmd(id, cid string, timeout time.Duration) (ok bool, msg string) {
	end := time.Now().Add(timeout)
	for time.Now().Before(end) {
		f.mu.Lock()
		c := f.get(id).cmd
		var done bool
		if c != nil && c.ID == cid && c.done() {
			done, ok, msg = true, c.State == "ok", c.Msg
		}
		f.mu.Unlock()
		if done {
			return ok, msg
		}
		time.Sleep(500 * time.Millisecond)
	}
	return false, "no answer in time"
}

// placeholder shows a job's progress on a device before its own command is sent.
func (f *Fleet) placeholder(id string, c Cmd) {
	f.mu.Lock()
	now := time.Now().UnixMilli()
	c.SentMs, c.AtMs = now, now
	f.get(id).cmd = &c
	f.changed()
	f.mu.Unlock()
}

func (f *Fleet) busy(id string) bool {
	f.mu.Lock()
	defer f.mu.Unlock()
	c := f.get(id).cmd
	return c != nil && !c.done() && long(c.Cmd) && time.Since(time.UnixMilli(c.SentMs)) < 4*time.Minute
}

// openRx asks the P4 linked to this receiver UID to start the receiver's WiFi.
// Returns the station it used, 0 if none could.
func (f *Fleet) openRx(rxUID []int) (int, string) {
	sts, err := f.st.Stations()
	if err != nil {
		return 0, ""
	}
	for _, s := range sts {
		if s.Wheel == "" || !sameUID(UID(s.Phrase), rxUID) {
			continue
		}
		ws, online := f.stateOf(s.Wheel)
		if !online || !ws.Link || ws.Engine {
			continue
		}
		// the P4's own module must really hold this UID, or its link is to another receiver
		if ws.TxUID != nil && !sameUID(ws.TxUID, rxUID) {
			continue
		}
		cid, err := f.send(s.Wheel, map[string]any{"cmd": "rx_wifi"}, &Cmd{Cmd: "rx_wifi"})
		if err != nil {
			continue
		}
		if ok, msg := f.waitCmd(s.Wheel, cid, 15*time.Second); ok {
			return s.ID, s.Name
		} else {
			slog.Warn("rx_wifi", "station", s.Name, "msg", msg)
		}
	}
	return 0, ""
}

// Pair moves a car to a station (in the background; progress shows on the car).
func (f *Fleet) Pair(id string, station int) error {
	st, err := f.st.Station(station)
	if err != nil {
		return fmt.Errorf("station %d: %w", station, err)
	}
	uid := UID(st.Phrase)
	if uid == nil {
		return fmt.Errorf("station %s has no binding phrase", st.Name)
	}
	cs, online := f.stateOf(id)
	if !online {
		return ErrOffline
	}
	if f.busy(id) {
		return ErrBusy
	}
	f.placeholder(id, Cmd{Cmd: "pair", Station: station, State: "working", Msg: "准备中"})
	go func() {
		if cs.RxUID != nil && !sameUID(cs.RxUID, uid) && cs.Link {
			if _, name := f.openRx(cs.RxUID); name != "" {
				f.placeholder(id, Cmd{Cmd: "pair", Station: station, State: "working",
					Msg: "已由 " + name + " 叫接收机开 WiFi"})
			}
		}
		if _, err := f.send(id, map[string]any{"cmd": "pair", "uid": uid}, &Cmd{Cmd: "pair", Station: station}); err != nil {
			f.placeholder(id, Cmd{Cmd: "pair", Station: station, State: "failed", Msg: err.Error()})
		}
	}()
	return nil
}

// ---- writing a station's transmitter ----

// StationJob is the progress of writing a station's UID into its transmitter.
type StationJob struct {
	State string `json:"state"` // working | ok | failed
	Msg   string `json:"msg"`
	AtMs  int64  `json:"at_ms"`
}

func (f *Fleet) stationJob(id int, state, msg string) {
	f.mu.Lock()
	if f.jobs == nil {
		f.jobs = map[int]*StationJob{}
	}
	f.jobs[id] = &StationJob{State: state, Msg: msg, AtMs: time.Now().UnixMilli()}
	f.changed()
	f.mu.Unlock()
}

// WriteTX writes the station's UID into its P4's ELRS module.
func (f *Fleet) WriteTX(station int) error {
	st, err := f.st.Station(station)
	if err != nil {
		return err
	}
	uid := UID(st.Phrase)
	if uid == nil {
		return fmt.Errorf("station %s has no binding phrase", st.Name)
	}
	if st.Wheel == "" {
		return errors.New("this station has no P4")
	}
	ws, online := f.stateOf(st.Wheel)
	if !online {
		return ErrOffline
	}
	if ws.Engine {
		return errors.New("the P4's engine is on: switch it off first")
	}
	if f.busy(st.Wheel) {
		return ErrBusy
	}
	f.mu.Lock()
	if j := f.jobs[station]; j != nil && j.State == "working" {
		f.mu.Unlock()
		return ErrBusy
	}
	f.mu.Unlock()
	if ws.TxUID != nil && sameUID(ws.TxUID, uid) { // nothing to write (e.g. set on the P4 while off the server)
		f.stationJob(station, "ok", "发射端已经是这个短语")
		return nil
	}
	f.stationJob(station, "working", "准备中")
	go f.writeTX(st.Wheel, station, uid, ws)
	return nil
}

func (f *Fleet) writeTX(wheel string, station int, uid []int, ws devState) {
	// A car bound to the module's current UID would lose its station: move it
	// first, while the old link still reaches its receiver.
	if ws.TxUID != nil && !sameUID(ws.TxUID, uid) && ws.Link {
		for _, d := range f.carsWithRx(ws.TxUID) {
			f.stationJob(station, "working", "先把 "+d+" 的接收机改到新的 UID")
			cid, err := f.send(wheel, map[string]any{"cmd": "rx_wifi"}, &Cmd{Cmd: "rx_wifi"})
			if err == nil {
				f.waitCmd(wheel, cid, 15*time.Second)
			}
			ccid, err := f.send(d, map[string]any{"cmd": "pair", "uid": uid}, &Cmd{Cmd: "pair", Station: station})
			if err == nil {
				if ok, msg := f.waitCmd(d, ccid, 4*time.Minute); !ok {
					slog.Warn("write tx: moving car", "car", d, "msg", msg)
				}
			}
		}
	}
	f.stationJob(station, "working", "P4 正在写入发射端，重启后再核对（P4 会离线约 1 分钟）")
	cid, err := f.send(wheel, map[string]any{"cmd": "tx_uid", "uid": uid}, &Cmd{Cmd: "tx_uid", Station: station})
	if err != nil {
		f.stationJob(station, "failed", err.Error())
		return
	}
	ok, msg := f.waitCmd(wheel, cid, 3*time.Minute)
	if ok {
		f.stationJob(station, "ok", msg)
	} else {
		f.stationJob(station, "failed", msg)
	}
}

// carsWithRx lists online cars whose receiver holds this UID.
func (f *Fleet) carsWithRx(uid []int) []string {
	devs, err := f.st.Devices()
	if err != nil {
		return nil
	}
	var out []string
	for _, d := range devs {
		if d.Kind != "car" {
			continue
		}
		if cs, online := f.stateOf(d.ID); online && sameUID(cs.RxUID, uid) {
			out = append(out, d.ID)
		}
	}
	return out
}
