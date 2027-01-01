package fleet

// Firmware files and updating a car or a P4 over the venue WiFi
// (docs/platform-plan.md section 5). An image is uploaded on the fleet page
// and kept in a folder beside the database, named by its SHA-256. "ota" tells
// a device where to fetch one; it checks the hash and that the image is for
// its board, writes it to its other app partition and reboots. The update
// took when the device says hello with the image's build id; one that comes
// back with another rolled back. A device that says it can unpack zlib gets
// the image compressed (a P4's 5.9 MB to about 1.7).

import (
	"bytes"
	"compress/zlib"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"time"
)

// Firmware is one uploaded image.
type Firmware struct {
	SHA     string `json:"sha"` // SHA-256 of the file, its name on disk
	Size    int    `json:"size"`
	Project string `json:"project"` // "car", "wheel-controller"
	HW      string `json:"hw"`      // the board it is built for (the image's RCCAR-HW tag)
	Version string `json:"version"` // git describe at build time
	Build   string `json:"build"`   // first half of the ELF's SHA-256: tells builds of one version apart
	Built   string `json:"built"`   // compile date and time
	AddedMs int64  `json:"added_ms"`
}

var (
	ErrNotFirmware = errors.New("not an ESP32 app image")
	ErrNoHW        = errors.New("the image names no board: it was built before updates over WiFi existed")
	ErrWrongHW     = errors.New("the image is for another board")
	ErrNoOTA       = errors.New("the device's firmware can't update over WiFi yet: flash it over USB once")
	ErrInSession   = errors.New("the car is in a running session")
	ErrDriving     = errors.New("the P4's engine is on")
	ErrSameBuild   = errors.New("the device already runs this build")
	ErrNoFirmware  = errors.New("no such firmware")
	errTooBig      = errors.New("the image is bigger than the board's app partition")
)

const (
	appPartition = 0x1F0000 // firmware/car/partitions.csv
	p4Partition  = 0x780000 // firmware/wheel-controller/partitions_p4.csv
	descOffset   = 32       // esp_app_desc_t follows the image header (24) and the first segment header (8)
	descMagic    = 0xABCD5432
)

var hwTag = regexp.MustCompile(`RCCAR-HW:([a-z0-9-]+)\x00`)

func cstr(b []byte) string {
	if i := bytes.IndexByte(b, 0); i >= 0 {
		b = b[:i]
	}
	return string(b)
}

// MaxFirmware is the biggest image any board takes.
const MaxFirmware = p4Partition

// slotSize is the app partition of a board (the P4 7B: "p4-io28", "p4-io2").
func slotSize(hw string) int {
	if strings.HasPrefix(hw, "p4-") {
		return p4Partition
	}
	return appPartition
}

// ParseFirmware reads what an app image says about itself.
func ParseFirmware(b []byte) (*Firmware, error) {
	if len(b) < descOffset+256 || b[0] != 0xE9 || binary.LittleEndian.Uint32(b[descOffset:]) != descMagic {
		return nil, ErrNotFirmware
	}
	d := b[descOffset:]
	fw := &Firmware{
		Size:    len(b),
		Version: cstr(d[16:48]),
		Project: cstr(d[48:80]),
		Built:   cstr(d[96:112]) + " " + cstr(d[80:96]),
		Build:   hex.EncodeToString(d[144:152]),
	}
	m := hwTag.FindSubmatch(b)
	if m == nil {
		return nil, ErrNoHW
	}
	fw.HW = string(m[1])
	if len(b) > slotSize(fw.HW) {
		return nil, errTooBig
	}
	sum := sha256.Sum256(b)
	fw.SHA = hex.EncodeToString(sum[:])
	return fw, nil
}

// SetFirmware names the folder images are kept in and the web port the
// devices fetch them from.
func (f *Fleet) SetFirmware(dir string, httpPort int) error {
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return err
	}
	f.mu.Lock()
	f.fwDir, f.httpPort = dir, httpPort
	f.mu.Unlock()
	return nil
}

func (f *Fleet) fwPath(sha string) (string, error) {
	f.mu.Lock()
	dir := f.fwDir
	f.mu.Unlock()
	if dir == "" || len(sha) != 64 || strings.Trim(sha, "0123456789abcdef") != "" {
		return "", ErrNoFirmware
	}
	return filepath.Join(dir, sha+".bin"), nil
}

// AddFirmware keeps an uploaded image.
func (f *Fleet) AddFirmware(b []byte) (*Firmware, error) {
	fw, err := ParseFirmware(b)
	if err != nil {
		return nil, err
	}
	p, err := f.fwPath(fw.SHA)
	if err != nil {
		return nil, err
	}
	if _, err := os.Stat(p); err == nil {
		return f.Firmware(fw.SHA) // the same file again
	}
	tmp := p + ".part"
	if err := os.WriteFile(tmp, b, 0o644); err != nil {
		return nil, err
	}
	if err := os.Rename(tmp, p); err != nil {
		return nil, err
	}
	fw.AddedMs = time.Now().UnixMilli()
	f.mu.Lock()
	f.changed()
	f.mu.Unlock()
	return fw, nil
}

// Firmware reads one kept image's description.
func (f *Fleet) Firmware(sha string) (*Firmware, error) {
	p, err := f.fwPath(sha)
	if err != nil {
		return nil, err
	}
	b, err := os.ReadFile(p)
	if err != nil {
		return nil, ErrNoFirmware
	}
	fw, err := ParseFirmware(b)
	if err != nil {
		return nil, err
	}
	if fw.SHA != sha {
		return nil, fmt.Errorf("firmware %s: the file on disk has changed", sha[:8])
	}
	if st, err := os.Stat(p); err == nil {
		fw.AddedMs = st.ModTime().UnixMilli()
	}
	return fw, nil
}

// FirmwarePath is the file a device fetches: "<sha>.bin", or "<sha>.bin.z"
// for the compressed one.
func (f *Fleet) FirmwarePath(file string) (string, error) {
	name, packed := strings.CutSuffix(file, ".z")
	p, err := f.fwPath(strings.TrimSuffix(name, ".bin"))
	if err != nil || !packed {
		return p, err
	}
	return p + ".z", nil
}

// pack writes the image's compressed copy beside it, unless it is there.
func (f *Fleet) pack(sha string) error {
	p, err := f.fwPath(sha)
	if err != nil {
		return err
	}
	if _, err := os.Stat(p + ".z"); err == nil {
		return nil
	}
	b, err := os.ReadFile(p)
	if err != nil {
		return ErrNoFirmware
	}
	var z bytes.Buffer
	w, _ := zlib.NewWriterLevel(&z, zlib.BestCompression)
	if _, err := w.Write(b); err != nil {
		return err
	}
	if err := w.Close(); err != nil {
		return err
	}
	// a name of its own: two updates may be packing the same image
	tmp, err := os.CreateTemp(filepath.Dir(p), sha+".*.part")
	if err != nil {
		return err
	}
	defer os.Remove(tmp.Name())
	if _, err := tmp.Write(z.Bytes()); err != nil {
		tmp.Close()
		return err
	}
	if err := tmp.Close(); err != nil {
		return err
	}
	return os.Rename(tmp.Name(), p+".z")
}

// Firmwares lists the kept images, newest first.
func (f *Fleet) Firmwares() []*Firmware {
	f.mu.Lock()
	dir := f.fwDir
	f.mu.Unlock()
	out := []*Firmware{}
	names, _ := filepath.Glob(filepath.Join(dir, "*.bin"))
	for _, n := range names {
		if fw, err := f.Firmware(strings.TrimSuffix(filepath.Base(n), ".bin")); err == nil {
			out = append(out, fw)
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].AddedMs > out[j].AddedMs })
	return out
}

func (f *Fleet) DeleteFirmware(sha string) error {
	p, err := f.fwPath(sha)
	if err != nil {
		return err
	}
	if err := os.Remove(p); err != nil {
		return ErrNoFirmware
	}
	os.Remove(p + ".z")
	f.mu.Lock()
	f.changed()
	f.mu.Unlock()
	return nil
}

type helloFW struct {
	Kind  string `json:"kind"`
	HW    string `json:"hw"`
	Build string `json:"build"`
	OTA   int    `json:"ota"`
	Enc   string `json:"ota_enc"` // "zlib": it can unpack a compressed image
	UpS   *int64 `json:"up_s"`    // seconds since boot: a hello also follows every MQTT reconnect
}

// OTA sends a car or a P4 the image named sha.
func (f *Fleet) OTA(id, sha string) error {
	fw, err := f.Firmware(sha)
	if err != nil {
		return err
	}
	d, err := f.st.Device(id)
	if err != nil {
		return err
	}
	var h helloFW
	json.Unmarshal([]byte(d.Hello), &h)
	if (d.Kind != "car" && d.Kind != "wheel") || h.OTA != 1 {
		return ErrNoOTA
	}
	if h.HW != fw.HW {
		return fmt.Errorf("%w: it is for %s, the device is %s", ErrWrongHW, fw.HW, h.HW)
	}
	if h.Build == fw.Build {
		return ErrSameBuild
	}
	if d.Kind == "wheel" {
		err = f.wheelFree(id)
	} else if st, e := f.st.Station(d.Station); e == nil && f.racing(st.Track, id) {
		// a car on the track keeps driving: the flash writes stall its CPU for tens of milliseconds at a time
		err = ErrInSession
	}
	if err != nil {
		return err
	}
	f.mu.Lock()
	port := f.httpPort
	f.mu.Unlock()
	body := map[string]any{"cmd": "ota", "path": "/fw/" + fw.SHA + ".bin", "port": port, "sha256": fw.SHA,
		"size": fw.Size, "hw": fw.HW, "version": fw.Version}
	if h.Enc == "zlib" {
		if err := f.pack(sha); err != nil {
			return err
		}
		body["path"], body["enc"] = "/fw/"+fw.SHA+".bin.z", "zlib"
	}
	_, err = f.send(id, body, &Cmd{Cmd: "ota", Build: fw.Build, Version: fw.Version})
	return err
}

// racing says whether a car is in the track's running session.
func (f *Fleet) racing(track int, car string) bool {
	if f.race == nil {
		return false
	}
	f.mu.Lock()
	state := f.get(car).state
	f.mu.Unlock()
	var cs struct {
		Car int `json:"car"`
	}
	if json.Unmarshal(state, &cs) != nil || cs.Car <= 0 {
		return false
	}
	r := f.race(track, cs.Car)
	return r != nil && (r.State == "running" || r.State == "checkered")
}

// wheelFree says why a P4 can't be updated now: its engine is on, or a car
// that listens to it (its receiver holds the station's UID) is racing.
func (f *Fleet) wheelFree(id string) error {
	var ws struct {
		Engine bool `json:"engine"`
	}
	f.mu.Lock()
	json.Unmarshal(f.get(id).state, &ws)
	f.mu.Unlock()
	if ws.Engine {
		return ErrDriving
	}
	sts, err := f.st.Stations()
	if err != nil {
		return err
	}
	devs, err := f.st.Devices()
	if err != nil {
		return err
	}
	for _, s := range sts {
		uid := UID(s.Phrase)
		if s.Wheel != id || uid == nil {
			continue
		}
		for _, d := range devs {
			var cs struct {
				RxUID []int `json:"rx_uid"`
			}
			f.mu.Lock()
			json.Unmarshal(f.get(d.ID).state, &cs)
			f.mu.Unlock()
			if d.Kind == "car" && sameUID(cs.RxUID, uid) && f.racing(s.Track, d.ID) {
				return ErrInSession
			}
		}
	}
	return nil
}

var ErrNoWiFiCmd = errors.New("the car's firmware can't change WiFi from here yet: update it first")

// SetWiFi moves a car to another WiFi. The car tries it for 90 s and returns
// to the one it has if it can't reach the server there, so a wrong password
// costs nothing. The password is passed on and not kept or logged.
func (f *Fleet) SetWiFi(id, ssid, pass string) error {
	if ssid == "" || len(ssid) > 32 {
		return errors.New("the WiFi name must be 1 to 32 bytes")
	}
	if pass != "" && (len(pass) < 8 || len(pass) > 64) {
		return errors.New("the WiFi password must be 8 to 64 characters, or empty for an open network")
	}
	d, err := f.st.Device(id)
	if err != nil {
		return err
	}
	var h struct {
		WiFiCmd int `json:"wifi_cmd"`
	}
	json.Unmarshal([]byte(d.Hello), &h)
	if d.Kind != "car" || h.WiFiCmd < 1 {
		return ErrNoWiFiCmd
	}
	_, err = f.send(id, map[string]any{"cmd": "wifi", "ssid": ssid, "pass": pass}, &Cmd{Cmd: "wifi"})
	return err
}

// ScanWiFi asks a car which WiFi networks it hears. The answer comes in 2-3 s: read it with WiFiScan.
func (f *Fleet) ScanWiFi(id string) error {
	d, err := f.st.Device(id)
	if err != nil {
		return err
	}
	var h struct {
		WiFiCmd int `json:"wifi_cmd"`
	}
	json.Unmarshal([]byte(d.Hello), &h)
	if d.Kind != "car" || h.WiFiCmd < 2 {
		return ErrNoWiFiCmd
	}
	_, err = f.send(id, map[string]any{"cmd": "scan"}, nil)
	return err
}

// WiFiScan returns a car's last scan ({aps:[{ssid,rssi,lock}],cur}) and its age; nil if it never scanned.
func (f *Fleet) WiFiScan(id string) (json.RawMessage, time.Duration) {
	f.mu.Lock()
	defer f.mu.Unlock()
	l := f.get(id)
	if l.scan == nil {
		return nil, 0
	}
	return l.scan, time.Since(l.scanAt)
}

// otaHello settles a running update when the device says hello again: with the
// new build it took, with any other it went back to what it had.
// Called with f.mu held.
func (f *Fleet) otaHello(l *live, hello []byte) {
	c := l.cmd
	if c == nil || c.Cmd != "ota" || c.done() {
		return
	}
	var h helloFW
	if json.Unmarshal(hello, &h) != nil {
		return
	}
	switch {
	case h.Build == c.Build:
		c.State, c.Msg = "ok", "已升级到 "+c.Version+"（"+c.Build[:8]+"）"
	case h.UpS == nil || *h.UpS > 60:
		return // only reconnected, still downloading
	case strings.HasPrefix(c.Msg, "已写入"):
		c.State, c.Msg = "failed", "新固件没连上服务器，已退回旧版"
	default:
		c.State, c.Msg = "failed", "升级中重启了，还是旧版"
	}
	c.AtMs = time.Now().UnixMilli()
}
