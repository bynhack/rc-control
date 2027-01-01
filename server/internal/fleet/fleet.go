// Package fleet keeps track of the venue's devices (cars, P4 wheels, arches) and the driver stations, and pairs a car to a station.
//
// Devices log in to the broker as their own id (the eFuse MAC) with the
// password given to them when they were provisioned over USB. Topics:
//
//	rc/dev/{id}/hello   device -> server   on connect: kind, firmware...
//	rc/dev/{id}/state   device -> server   1 Hz: battery, link, settings
//	rc/dev/{id}/event   device -> server   command progress: {ack, ok, done, msg}
//	rc/dev/{id}/cmd     server -> device   {id, cmd, ...}
//	rc/arch/{id}/pass   arch -> server     a crossing (package arch)
//
// Pairing: every station's transmitter keeps its own binding phrase. To give a
// car to a station, the server sends the car the station's UID; the car joins
// its receiver's WiFi and writes the UID there (docs/platform-plan.md, section 4).
package fleet

import (
	"crypto/md5"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/bynhack/rc-control/server/internal/store"
)

var (
	ErrOffline = errors.New("device is offline")
	ErrBusy    = errors.New("device is busy with another command")
	ErrBadID   = errors.New("device id must be 12 hex digits (the board's MAC)")
)

// UID is the 6-byte ELRS UID of a binding phrase, as ELRS's build tools and
// web UI make it: the first 6 bytes of MD5(`-DMY_BINDING_PHRASE="<phrase>"`).
// A phrase that is already six comma-separated numbers is taken as the UID.
func UID(phrase string) []int {
	if m := rawUID.FindStringSubmatch(strings.ReplaceAll(phrase, " ", "")); m != nil {
		out := make([]int, 6)
		for i := range out {
			out[i], _ = strconv.Atoi(m[i+1])
			if out[i] > 255 {
				return nil
			}
		}
		return out
	}
	if phrase == "" {
		return nil
	}
	sum := md5.Sum([]byte(`-DMY_BINDING_PHRASE="` + phrase + `"`))
	out := make([]int, 6)
	for i := range out {
		out[i] = int(sum[i])
	}
	return out
}

var rawUID = regexp.MustCompile(`^(\d{1,3}),(\d{1,3}),(\d{1,3}),(\d{1,3}),(\d{1,3}),(\d{1,3})$`)

func sameUID(a, b []int) bool {
	if len(a) != 6 || len(b) != 6 {
		return false
	}
	for i := range a {
		if a[i] != b[i] {
			return false
		}
	}
	return true
}

// NormID turns "8C:45:98:05:A6:94" into "8c459805a694".
func NormID(s string) (string, error) {
	s = strings.ToLower(strings.NewReplacer(":", "", "-", "", " ", "").Replace(s))
	if len(s) != 12 {
		return "", ErrBadID
	}
	if _, err := hex.DecodeString(s); err != nil {
		return "", ErrBadID
	}
	return s, nil
}

// Cmd is the progress of the last command sent to a device.
type Cmd struct {
	ID      string `json:"id"`
	Cmd     string `json:"cmd"`
	Station int    `json:"station,omitempty"` // pair
	Build   string `json:"build,omitempty"`   // ota: the image's build id
	Version string `json:"version,omitempty"` // ota
	State   string `json:"state"`             // sent | working | ok | failed
	Msg     string `json:"msg"`
	SentMs  int64  `json:"sent_ms"`
	AtMs    int64  `json:"at_ms"`
}

func (c *Cmd) done() bool { return c.State == "ok" || c.State == "failed" }

type live struct {
	online  bool
	offAt   time.Time // when it went offline (zero while online)
	state   json.RawMessage
	stateAt time.Time
	cmd     *Cmd
	scan    json.RawMessage // the WiFi networks a car heard, and when it said so
	scanAt  time.Time
	drops   [2]int // the WiFi and server drops it last counted (logLink)
	dropsOK bool
}

// Publisher sends a message to a device (the broker's inline client).
type Publisher func(topic string, payload []byte) error

type Fleet struct {
	st  *store.Store
	pub Publisher

	mu       sync.Mutex
	live     map[string]*live
	seq      int
	subs     map[chan struct{}]struct{}
	jobs     map[int]*StationJob        // writing a station's transmitter
	pend     map[string]*pending        // devices asking to join (enroll.go)
	race     RaceFunc                   // laps for a P4's info (info.go)
	archTrk  func(id string, track int) // puts an arch on a track (arches.go)
	irMu     sync.Mutex                 // assigning lap transponder codes (ir.go)
	irPushed map[string]time.Time       // when a car was last told its code
	fwDir    string                     // uploaded firmware images (firmware.go)
	httpPort int                        // the web port devices fetch them from
	kick     chan struct{}              // send the P4s their info now (info.go)
}

func New(st *store.Store, pub Publisher) *Fleet {
	return &Fleet{st: st, pub: pub, live: map[string]*live{}, subs: map[chan struct{}]struct{}{}, kick: make(chan struct{}, 1)}
}

func (f *Fleet) get(id string) *live {
	l := f.live[id]
	if l == nil {
		l = &live{}
		f.live[id] = l
	}
	return l
}

// changed wakes every page following the fleet. Called with f.mu held.
func (f *Fleet) changed() {
	for ch := range f.subs {
		select {
		case ch <- struct{}{}:
		default:
		}
	}
}

// Subscribe returns a channel that gets a value whenever anything changes.
func (f *Fleet) Subscribe() (<-chan struct{}, func()) {
	ch := make(chan struct{}, 1)
	f.mu.Lock()
	f.subs[ch] = struct{}{}
	f.mu.Unlock()
	return ch, func() {
		f.mu.Lock()
		delete(f.subs, ch)
		f.mu.Unlock()
	}
}

// ---- broker side ----

// Authenticate checks a device's broker login. The username is the device id.
func (f *Fleet) Authenticate(user, pass string) bool {
	d, err := f.st.Device(user)
	return err == nil && d.MQTTPass != "" && d.MQTTPass == pass
}

// MayPublish and MaySubscribe keep each device to its own topics.
func MayPublish(user, topic string) bool {
	if topic == "rc/arch/"+user+"/pass" { // counts only if the device is an arch on a track (venue.MapArch)
		return true
	}
	return strings.HasPrefix(topic, "rc/dev/"+user+"/") && !strings.HasSuffix(topic, "/cmd") && !strings.HasSuffix(topic, "/info")
}

func MaySubscribe(user, topic string) bool {
	return topic == "rc/dev/"+user+"/cmd" || topic == "rc/dev/"+user+"/info" || strings.HasPrefix(topic, "rc/track/")
}

func (f *Fleet) Connected(id string) {
	f.mu.Lock()
	l := f.get(id)
	l.online = true
	if c := l.cmd; c != nil && c.State == "sent" && c.ID != "" { // sent while it was away: it never got it
		c.State, c.Msg, c.AtMs = "failed", "设备没收到指令（刚好在重连）：再按一次", time.Now().UnixMilli()
	}
	f.enrolled(id)
	f.changed()
	f.mu.Unlock()
	f.st.SetDeviceSeen(id, time.Now())
	slog.Info("device online", "id", id)
}

func (f *Fleet) Disconnected(id string) {
	f.mu.Lock()
	l := f.get(id)
	l.online = false
	l.offAt = time.Now()
	if l.cmd != nil && !l.cmd.done() && !long(l.cmd.Cmd) {
		// pairing and writing a transmitter take the device off the venue WiFi on purpose; anything else is lost
		l.cmd.State, l.cmd.Msg = "failed", "device went offline"
	}
	f.changed()
	f.mu.Unlock()
	f.st.SetDeviceSeen(id, time.Now())
	slog.Info("device offline", "id", id)
}

// Message handles rc/dev/{id}/{hello|state|event}.
func (f *Fleet) Message(id, kind string, payload []byte) {
	now := time.Now()
	switch kind {
	case "scan":
		if !json.Valid(payload) || len(payload) > 4096 {
			return
		}
		f.mu.Lock()
		l := f.get(id)
		l.scan, l.scanAt = append(json.RawMessage(nil), payload...), now
		f.mu.Unlock()
	case "hello":
		if !json.Valid(payload) {
			return
		}
		f.st.SetDeviceHello(id, string(payload))
		f.st.SetDeviceSeen(id, now)
		logHello(id, payload)
		if d, err := f.st.Device(id); err == nil && d.Kind == "wheel" {
			// a P4 whose station was deleted would be on no page: give it one again
			if err := f.ensureStation(id, ""); err != nil {
				slog.Warn("station for P4", "id", id, "err", err)
			}
		}
		f.mu.Lock()
		f.otaHello(f.get(id), payload)
		f.changed()
		f.mu.Unlock()
	case "state":
		if !json.Valid(payload) {
			return
		}
		f.mu.Lock()
		l := f.get(id)
		l.state, l.stateAt = append(json.RawMessage(nil), payload...), now
		f.logLink(id, l, payload)
		f.changed()
		f.mu.Unlock()
		var cs struct {
			Car  *int     `json:"car"`
			Vbat *float64 `json:"vbat"`
		}
		if json.Unmarshal(payload, &cs) == nil && cs.Car != nil && cs.Vbat != nil { // a car's state (a P4's has no vbat)
			f.checkIR(id, *cs.Car)
		}
	case "req": // a P4 asks for something from its screen
		f.request(id, payload)
	case "event":
		var ev struct {
			Ack  string `json:"ack"`
			Ok   bool   `json:"ok"`
			Done bool   `json:"done"`
			Msg  string `json:"msg"`
		}
		if json.Unmarshal(payload, &ev) != nil {
			return
		}
		f.mu.Lock()
		l := f.get(id)
		var paired int
		if c := l.cmd; c != nil && c.ID == ev.Ack && ev.Ack != "" {
			c.Msg, c.AtMs = ev.Msg, now.UnixMilli()
			switch {
			case ev.Done && ev.Ok:
				c.State = "ok"
				if c.Cmd == "pair" {
					paired = c.Station
				}
			case ev.Done:
				c.State = "failed"
			default:
				c.State = "working"
			}
		}
		f.changed()
		f.mu.Unlock()
		if paired != 0 {
			f.st.SetDeviceStation(id, paired)
		}
		slog.Info("device event", "id", id, "ack", ev.Ack, "ok", ev.Ok, "done", ev.Done, "msg", ev.Msg)
	}
}

// ---- commands ----

// send publishes a command and, with track, makes it the device's current one.
// A long one (pairing, writing a transmitter) still running refuses another,
// unless it is the job's own placeholder (ID "") being replaced.
func (f *Fleet) send(id string, body map[string]any, track *Cmd) (string, error) {
	f.mu.Lock()
	l := f.get(id)
	if !l.online {
		f.mu.Unlock()
		return "", ErrOffline
	}
	if c := l.cmd; c != nil && !c.done() && c.ID != "" && long(c.Cmd) && time.Since(time.UnixMilli(c.SentMs)) < 4*time.Minute {
		f.mu.Unlock()
		return "", ErrBusy
	}
	f.seq++
	cid := fmt.Sprintf("c%d", f.seq)
	body["id"] = cid
	if track != nil {
		track.ID, track.State, track.SentMs, track.AtMs = cid, "sent", time.Now().UnixMilli(), time.Now().UnixMilli()
		l.cmd = track
	}
	f.changed()
	f.mu.Unlock()
	b, _ := json.Marshal(body)
	if track != nil {
		// Every device answers a command at once (event "ack"). No answer: the message was lost, typically
		// because the device was reconnecting when it went out (the session starts clean). Say so, and free it.
		wait := noAnswer
		if track.Cmd == "rx_wifi" { // a P4 before 2026-11-26 answers it only when done (up to 10 s)
			wait = 25 * time.Second
		}
		time.AfterFunc(wait, func() { f.unanswered(id, cid, "设备没收到指令（可能刚好在重连）：再按一次") })
	}
	return cid, f.pub("rc/dev/"+id+"/cmd", b)
}

const noAnswer = 10 * time.Second

// unanswered fails command cid if the device never acknowledged it.
func (f *Fleet) unanswered(id, cid, msg string) {
	f.mu.Lock()
	defer f.mu.Unlock()
	if c := f.get(id).cmd; c != nil && c.ID == cid && c.State == "sent" {
		c.State, c.Msg, c.AtMs = "failed", msg, time.Now().UnixMilli()
		f.changed()
	}
}

func long(cmd string) bool { return cmd == "pair" || cmd == "tx_uid" || cmd == "ota" || cmd == "wifi" }

// Set changes a car's settings: car number, speed limit.
func (f *Fleet) Set(id string, car, limit *int) error {
	body := map[string]any{"cmd": "set"}
	if car != nil {
		if *car < 1 || *car > 15 {
			return errors.New("car number must be 1-15")
		}
		body["car"] = *car
	}
	if limit != nil {
		if *limit < 0 || *limit > 100 {
			return errors.New("limit must be 0-100")
		}
		body["limit"] = *limit
	}
	_, err := f.send(id, body, &Cmd{Cmd: "set"})
	return err
}

func (f *Fleet) Reboot(id string) error {
	_, err := f.send(id, map[string]any{"cmd": "reboot"}, &Cmd{Cmd: "reboot"})
	return err
}

// Provision registers a device (or registers it again) and returns its new
// broker password.
func (f *Fleet) Provision(id, kind, name string) (string, error) {
	switch kind {
	case "car", "wheel", "arch":
	default:
		return "", errors.New("kind must be car, wheel or arch")
	}
	b := make([]byte, 12)
	rand.Read(b)
	pass := hex.EncodeToString(b)
	if err := f.st.PutDevice(&store.Device{ID: id, Kind: kind, Name: name, MQTTPass: pass}); err != nil {
		return "", err
	}
	if kind == "car" {
		if _, err := f.assignIR(id); err != nil {
			return "", err
		}
	}
	if kind == "wheel" {
		// a P4 is a driver station: link it to the first station without a P4, or make one
		if err := f.ensureStation(id, name); err != nil {
			return "", err
		}
	}
	if kind == "arch" {
		if err := f.placeArch(id); err != nil {
			return "", err
		}
	}
	f.mu.Lock()
	f.changed()
	f.mu.Unlock()
	return pass, nil
}

func (f *Fleet) ensureStation(wheel, name string) error {
	sts, err := f.st.Stations()
	if err != nil {
		return err
	}
	for _, s := range sts {
		if s.Wheel == wheel {
			return nil
		}
	}
	// a station made by hand before its P4 was online: that one is this P4's
	for _, s := range sts {
		if s.Wheel == "" {
			s.Wheel = wheel
			return f.st.UpdateStation(s)
		}
	}
	if name == "" {
		name = fmt.Sprintf("驾驶台 %d", len(sts)+1)
	}
	return f.st.AddStation(&store.Station{Name: name, Track: 1, Wheel: wheel})
}

func (f *Fleet) Touch() {
	f.mu.Lock()
	f.changed()
	f.mu.Unlock()
}

// ---- snapshot for the pages ----

type DeviceView struct {
	*store.Device
	Online      bool            `json:"online"`
	OfflineMs   int64           `json:"offline_ms,omitempty"` // how long it has been offline (this server run)
	State       json.RawMessage `json:"state,omitempty"`
	StateAgeMs  int64           `json:"state_age_ms"`
	Hello       json.RawMessage `json:"hello,omitempty"`
	Cmd         *Cmd            `json:"cmd,omitempty"`
	RxStation   int             `json:"rx_station"` // the station whose UID the car's receiver holds (0: none known)
	StationName string          `json:"station_name"`
	Race        *Race           `json:"race,omitempty"` // a car's laps on its station's track
}

type StationView struct {
	*store.Station
	UID         []int           `json:"uid"`
	Cars        []string        `json:"cars"`         // car device ids whose receiver holds this station's UID
	WheelOnline bool            `json:"wheel_online"` // its P4 is on the server now
	WheelState  json.RawMessage `json:"wheel_state,omitempty"`
	TxMatch     *bool           `json:"tx_match"` // its P4's module holds this UID (nil: not known yet)
	Job         *StationJob     `json:"job,omitempty"`
}

type Snapshot struct {
	NowMs    int64          `json:"now_ms"`
	Devices  []*DeviceView  `json:"devices"`
	Stations []*StationView `json:"stations"`
	Pending  []PendingView  `json:"pending"` // P4s asking to join
}

func (f *Fleet) Snapshot() (*Snapshot, error) {
	devs, err := f.st.Devices()
	if err != nil {
		return nil, err
	}
	sts, err := f.st.Stations()
	if err != nil {
		return nil, err
	}
	snap := &Snapshot{NowMs: time.Now().UnixMilli(), Devices: []*DeviceView{}, Stations: []*StationView{}}
	byID := map[int]*StationView{}
	for _, s := range sts {
		v := &StationView{Station: s, UID: UID(s.Phrase), Cars: []string{}}
		snap.Stations = append(snap.Stations, v)
		byID[s.ID] = v
	}
	f.mu.Lock()
	snap.Pending = f.pendingViews()
	for i := range snap.Pending {
		for _, d := range devs {
			if d.ID == snap.Pending[i].ID {
				snap.Pending[i].Known = true
			}
		}
	}
	for _, s := range snap.Stations {
		if j := f.jobs[s.ID]; j != nil {
			c := *j
			s.Job = &c
		}
	}
	for _, d := range devs {
		v := &DeviceView{Device: d}
		if json.Valid([]byte(d.Hello)) {
			v.Hello = json.RawMessage(d.Hello)
		}
		if l := f.live[d.ID]; l != nil {
			v.Online = l.online
			if !l.online && !l.offAt.IsZero() {
				v.OfflineMs = time.Since(l.offAt).Milliseconds()
			}
			if l.state != nil {
				v.State = l.state
				v.StateAgeMs = time.Since(l.stateAt).Milliseconds()
			}
			if l.cmd != nil {
				c := *l.cmd
				v.Cmd = &c
			}
			var st struct {
				RxUID []int `json:"rx_uid"`
			}
			if l.state != nil && json.Unmarshal(l.state, &st) == nil {
				for _, s := range snap.Stations {
					if sameUID(st.RxUID, s.UID) {
						v.RxStation = s.ID
						s.Cars = append(s.Cars, d.ID)
						break
					}
				}
			}
		}
		if s := byID[d.Station]; s != nil && d.Kind == "car" {
			v.StationName = s.Name
		}
		if d.Kind == "wheel" {
			for _, s := range snap.Stations {
				if s.Wheel == d.ID {
					s.WheelOnline = v.Online
					s.WheelState = v.State
					var ws struct {
						TxUID []int `json:"tx_uid"`
					}
					if v.State != nil && json.Unmarshal(v.State, &ws) == nil && ws.TxUID != nil {
						m := sameUID(ws.TxUID, s.UID)
						s.TxMatch = &m
					}
				}
			}
		}
		snap.Devices = append(snap.Devices, v)
	}
	f.mu.Unlock()
	// laps, outside the lock (the venue has its own)
	for _, v := range snap.Devices {
		s := byID[v.RxStation]
		if v.Kind != "car" || s == nil || f.race == nil {
			continue
		}
		var cs struct {
			Car int `json:"car"`
		}
		if v.State != nil && json.Unmarshal(v.State, &cs) == nil && cs.Car > 0 {
			v.Race = f.race(s.Track, cs.Car)
		}
	}
	return snap, nil
}

// logHello puts a device's start in the log: a hello follows every reconnect,
// so up_s tells a restart (small) from a dropped connection, and "crash" is
// where the run before died (wheel firmware: diag.c).
func logHello(id string, payload []byte) {
	var h struct {
		Kind       string `json:"kind"`
		Build      string `json:"build"`
		UpS        *int64 `json:"up_s"`
		Reset      string `json:"reset"`
		WifiDrops  *int   `json:"wifi_drops"`
		WifiReason *int   `json:"wifi_reason"`
		MqttDrops  *int   `json:"mqtt_drops"`
		Crash      string `json:"crash"`
	}
	if json.Unmarshal(payload, &h) != nil {
		return
	}
	a := []any{"id", id, "kind", h.Kind, "build", h.Build, "reset", h.Reset}
	if h.UpS != nil {
		a = append(a, "up_s", *h.UpS)
	}
	if h.WifiDrops != nil && h.WifiReason != nil && h.MqttDrops != nil {
		a = append(a, "wifi_drops", *h.WifiDrops, "wifi_reason", *h.WifiReason, "mqtt_drops", *h.MqttDrops)
	}
	if h.Crash != "" {
		slog.Warn("device crashed before this start", append(a, "crash", h.Crash)...)
		return
	}
	slog.Info("device hello", a...)
}

// logLink logs a P4's link when it says it lost WiFi or the server once more:
// why, how strong the signal is now, and how low its packet memory has been.
// Callers hold f.mu.
func (f *Fleet) logLink(id string, l *live, payload []byte) {
	var s struct {
		WifiDrops  *int `json:"wifi_drops"`
		MqttDrops  *int `json:"mqtt_drops"`
		WifiReason int  `json:"wifi_reason"`
		WifiRSSI   int  `json:"wifi_rssi"`
		WifiCh     int  `json:"wifi_ch"`
		DMAMin     int  `json:"dma_min"`
		UpS        int  `json:"up_s"`
		Engine     bool `json:"engine"`
	}
	if json.Unmarshal(payload, &s) != nil || s.WifiDrops == nil || s.MqttDrops == nil {
		return
	}
	d := [2]int{*s.WifiDrops, *s.MqttDrops}
	if l.dropsOK && d == l.drops {
		return
	}
	first := !l.dropsOK
	l.drops, l.dropsOK = d, true
	if first && d == [2]int{} {
		return
	}
	slog.Info("device link", "id", id, "wifi_drops", d[0], "mqtt_drops", d[1], "wifi_reason", s.WifiReason,
		"wifi_rssi", s.WifiRSSI, "wifi_ch", s.WifiCh, "dma_min", s.DMAMin, "up_s", s.UpS, "engine", s.Engine)
}
