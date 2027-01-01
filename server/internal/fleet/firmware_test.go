package fleet

import (
	"bytes"
	"compress/zlib"
	"encoding/binary"
	"encoding/json"
	"errors"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/bynhack/rc-control/server/internal/store"
)

// image builds the start of an ESP32 app image: header, first segment header, esp_app_desc_t, then the board tag.
func image(hw, version string, build byte) []byte {
	b := make([]byte, 600)
	b[0] = 0xE9
	d := b[descOffset:]
	binary.LittleEndian.PutUint32(d, descMagic)
	copy(d[16:], version)
	copy(d[48:], "car")
	copy(d[80:], "12:00:00")
	copy(d[96:], "Dec 26 2026")
	for i := 144; i < 176; i++ {
		d[i] = build
	}
	if hw != "" {
		copy(b[400:], "RCCAR-HW:"+hw+"\x00")
	}
	return b
}

func TestParseFirmware(t *testing.T) {
	fw, err := ParseFirmware(image("mainboard-v4", "f91bfca-dirty", 0xab))
	if err != nil {
		t.Fatal(err)
	}
	if fw.HW != "mainboard-v4" || fw.Version != "f91bfca-dirty" || fw.Project != "car" || fw.Build != "abababababababab" ||
		fw.Built != "Dec 26 2026 12:00:00" || len(fw.SHA) != 64 || fw.Size != 600 {
		t.Errorf("got %+v", fw)
	}
	if _, err := ParseFirmware(image("", "v", 1)); !errors.Is(err, ErrNoHW) {
		t.Errorf("no tag: %v", err)
	}
	if _, err := ParseFirmware([]byte("not an image at all")); !errors.Is(err, ErrNotFirmware) {
		t.Errorf("junk: %v", err)
	}
	if _, err := ParseFirmware(append(image("core-v2", "v", 1), make([]byte, appPartition)...)); err == nil {
		t.Error("an image bigger than the partition was accepted")
	}
}

func TestOTA(t *testing.T) {
	st, err := store.Open(filepath.Join(t.TempDir(), "v.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer st.Close()
	var sent map[string]any
	f := New(st, func(topic string, payload []byte) error { return json.Unmarshal(payload, &sent) })
	if err := f.SetFirmware(filepath.Join(t.TempDir(), "fw"), 8080); err != nil {
		t.Fatal(err)
	}
	id := "c49e7e21d8f0"
	if err := st.PutDevice(&store.Device{ID: id, Kind: "car", Name: "5"}); err != nil {
		t.Fatal(err)
	}
	hello := func(build string, up int) []byte {
		return []byte(`{"kind":"car","fw":"v","hw":"mainboard-v4","build":"` + build + `","ota":1,"up_s":` + strings.TrimSpace(string(rune('0'+up))) + `}`)
	}
	old, next := "1111111111111111", "abababababababab"
	f.Connected(id)
	f.Message(id, "hello", hello(old, 3))

	fw, err := f.AddFirmware(image("mainboard-v4", "v2", 0xab))
	if err != nil {
		t.Fatal(err)
	}
	other, _ := f.AddFirmware(image("core-v2", "v2", 0xcd))
	if got := f.Firmwares(); len(got) != 2 {
		t.Fatalf("%d firmwares, want 2", len(got))
	}
	if err := f.OTA(id, other.SHA); !errors.Is(err, ErrWrongHW) {
		t.Errorf("another board's image: %v", err)
	}
	if err := f.OTA(id, strings.Repeat("0", 64)); !errors.Is(err, ErrNoFirmware) {
		t.Errorf("unknown image: %v", err)
	}
	cmd := func() *Cmd {
		f.mu.Lock()
		defer f.mu.Unlock()
		c := *f.get(id).cmd
		return &c
	}

	// the car takes it and comes back with the new build
	if err := f.OTA(id, fw.SHA); err != nil {
		t.Fatal(err)
	}
	if sent["cmd"] != "ota" || sent["path"] != "/fw/"+fw.SHA+".bin" || sent["sha256"] != fw.SHA || sent["port"] != 8080.0 ||
		sent["size"] != 600.0 || sent["hw"] != "mainboard-v4" {
		t.Errorf("sent %v", sent)
	}
	if err := f.OTA(id, fw.SHA); !errors.Is(err, ErrBusy) {
		t.Errorf("a second update while one runs: %v", err)
	}
	ack, _ := json.Marshal(map[string]any{"ack": sent["id"], "ok": true, "done": false, "msg": "已写入 ota_1，重启中"})
	f.Message(id, "event", ack)
	f.Message(id, "hello", hello(next, 2))
	if c := cmd(); c.State != "ok" {
		t.Errorf("after the new build's hello: %+v", c)
	}
	if err := f.OTA(id, fw.SHA); err == nil {
		t.Error("the build the car already runs was sent again")
	}

	// the car rolls back: it says hello with what it had
	f.Message(id, "hello", hello(old, 3))
	if err := f.OTA(id, fw.SHA); err != nil {
		t.Fatal(err)
	}
	ack, _ = json.Marshal(map[string]any{"ack": sent["id"], "ok": true, "done": false, "msg": "已写入 ota_1，重启中"})
	f.Message(id, "event", ack)
	f.Message(id, "hello", []byte(`{"kind":"car","hw":"mainboard-v4","build":"`+old+`","ota":1,"up_s":400}`)) // only an MQTT reconnect
	if c := cmd(); c.State != "working" {
		t.Errorf("a reconnect ended the update: %+v", c)
	}
	f.Message(id, "hello", hello(old, 4))
	if c := cmd(); c.State != "failed" || !strings.Contains(c.Msg, "退回") {
		t.Errorf("after a rollback: %+v", c)
	}

	// firmware from before updates over WiFi
	f.Message(id, "hello", []byte(`{"kind":"car","fw":"old"}`))
	if err := f.OTA(id, fw.SHA); !errors.Is(err, ErrNoOTA) {
		t.Errorf("a car without OTA: %v", err)
	}
	if err := f.DeleteFirmware(fw.SHA); err != nil || len(f.Firmwares()) != 1 {
		t.Errorf("delete: %v, %d left", err, len(f.Firmwares()))
	}
}

func TestSetWiFi(t *testing.T) {
	st, err := store.Open(filepath.Join(t.TempDir(), "v.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer st.Close()
	var sent map[string]any
	f := New(st, func(topic string, payload []byte) error { return json.Unmarshal(payload, &sent) })
	id := "c49e7e21d8f0"
	if err := st.PutDevice(&store.Device{ID: id, Kind: "car", Name: "5"}); err != nil {
		t.Fatal(err)
	}
	f.Connected(id)
	f.Message(id, "hello", []byte(`{"kind":"car","fw":"v","ota":1}`))
	if err := f.SetWiFi(id, "venue2", "longenough"); !errors.Is(err, ErrNoWiFiCmd) {
		t.Fatalf("old firmware: %v", err)
	}
	f.Message(id, "hello", []byte(`{"kind":"car","fw":"v","ota":1,"wifi_cmd":1}`))
	if err := f.SetWiFi(id, "", "longenough"); err == nil {
		t.Fatal("empty name accepted")
	}
	if err := f.SetWiFi(id, "venue2", "short"); err == nil {
		t.Fatal("7-character password accepted")
	}
	if err := f.SetWiFi(id, "venue2", "longenough"); err != nil {
		t.Fatal(err)
	}
	if sent["cmd"] != "wifi" || sent["ssid"] != "venue2" || sent["pass"] != "longenough" {
		t.Fatalf("sent %v", sent)
	}
	if err := f.ScanWiFi(id); !errors.Is(err, ErrNoWiFiCmd) {
		t.Fatalf("scan on firmware without it: %v", err)
	}
	f.Message(id, "hello", []byte(`{"kind":"car","fw":"v","ota":1,"wifi_cmd":2}`))
	if got, _ := f.WiFiScan(id); got != nil {
		t.Fatalf("a scan before any: %s", got)
	}
	f.Message(id, "scan", []byte(`{"aps":[{"ssid":"venue2","rssi":-40,"lock":1}],"cur":"venue"}`))
	if got, age := f.WiFiScan(id); !strings.Contains(string(got), "venue2") || age > time.Minute {
		t.Fatalf("scan %s, %v old", got, age)
	}
	// the car leaves the WiFi to try the new one: the command stays open, and its last word settles it
	f.Message(id, "event", []byte(`{"ack":"`+sent["id"].(string)+`","ok":true,"done":false,"msg":"trying"}`))
	f.Disconnected(id)
	f.Connected(id)
	f.Message(id, "event", []byte(`{"ack":"`+sent["id"].(string)+`","ok":false,"done":true,"msg":"back"}`))
	snap, err := f.Snapshot()
	if err != nil {
		t.Fatal(err)
	}
	found := false
	for _, d := range snap.Devices {
		if d.ID == id {
			found = true
			if d.Cmd == nil || d.Cmd.State != "failed" || d.Cmd.Msg != "back" {
				t.Fatalf("cmd %+v", d.Cmd)
			}
		}
	}
	if !found {
		t.Fatal("the car is not in the snapshot")
	}
}

func TestOTAWheel(t *testing.T) {
	st, err := store.Open(filepath.Join(t.TempDir(), "v.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer st.Close()
	var sent map[string]any
	f := New(st, func(topic string, payload []byte) error { return json.Unmarshal(payload, &sent) })
	if err := f.SetFirmware(filepath.Join(t.TempDir(), "fw"), 8080); err != nil {
		t.Fatal(err)
	}
	p4, car := "e8f60aec2036", "c49e7e21d8f0"
	for id, kind := range map[string]string{p4: "wheel", car: "car"} {
		if err := st.PutDevice(&store.Device{ID: id, Kind: kind}); err != nil {
			t.Fatal(err)
		}
		f.Connected(id)
	}
	if err := st.AddStation(&store.Station{Name: "1", Track: 2, Phrase: "1,2,3,4,5,6", Wheel: p4}); err != nil {
		t.Fatal(err)
	}

	// a P4's slot is bigger than a car's: the limit goes by the board
	big := append(image("p4-io28", "v2", 0xab), make([]byte, appPartition)...)
	fw, err := f.AddFirmware(big)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := ParseFirmware(append(image("p4-io28", "v", 1), make([]byte, p4Partition)...)); !errors.Is(err, errTooBig) {
		t.Errorf("bigger than the P4's slot: %v", err)
	}
	otherPins, err := f.AddFirmware(image("p4-io2", "v2", 0xcd))
	if err != nil {
		t.Fatal(err)
	}

	f.Message(p4, "hello", []byte(`{"kind":"wheel","fw":"old"}`))
	if err := f.OTA(p4, fw.SHA); !errors.Is(err, ErrNoOTA) {
		t.Errorf("firmware from before updates: %v", err)
	}
	f.Message(p4, "hello", []byte(`{"kind":"wheel","hw":"p4-io28","build":"1111111111111111","ota":1,"up_s":3}`))
	if err := f.OTA(p4, otherPins.SHA); !errors.Is(err, ErrWrongHW) {
		t.Errorf("the image for the other ELRS pins: %v", err)
	}
	f.Message(p4, "state", []byte(`{"engine":true}`))
	if err := f.OTA(p4, fw.SHA); !errors.Is(err, ErrDriving) {
		t.Errorf("engine on: %v", err)
	}
	f.Message(p4, "state", []byte(`{"engine":false}`))

	// the car that listens to this P4 is racing
	state := "running"
	f.SetRace(func(track, no int) *Race {
		if track != 2 || no != 7 {
			return nil
		}
		return &Race{State: state}
	})
	f.Message(car, "state", []byte(`{"car":7,"rx_uid":[1,2,3,4,5,6]}`))
	if err := f.OTA(p4, fw.SHA); !errors.Is(err, ErrInSession) {
		t.Errorf("its car is racing: %v", err)
	}
	state = "done"
	if err := f.OTA(p4, fw.SHA); err != nil {
		t.Fatal(err)
	}
	if sent["cmd"] != "ota" || sent["hw"] != "p4-io28" || sent["size"] != float64(len(big)) {
		t.Errorf("sent %v", sent)
	}
	if sent["path"] != "/fw/"+fw.SHA+".bin" || sent["enc"] != nil {
		t.Errorf("a P4 that can't unpack was sent %v", sent)
	}
	f.Message(p4, "hello", []byte(`{"kind":"wheel","hw":"p4-io28","build":"abababababababab","ota":1,"up_s":9}`))
	f.mu.Lock()
	c := *f.get(p4).cmd
	f.mu.Unlock()
	if c.State != "ok" {
		t.Errorf("after the new build's hello: %+v", c)
	}

	// one that can unpack gets it compressed, with the size and hash of the image itself
	f.Message(p4, "hello", []byte(`{"kind":"wheel","hw":"p4-io28","build":"1111111111111111","ota":1,"ota_enc":"zlib","up_s":3}`))
	if err := f.OTA(p4, fw.SHA); err != nil {
		t.Fatal(err)
	}
	if sent["path"] != "/fw/"+fw.SHA+".bin.z" || sent["enc"] != "zlib" || sent["sha256"] != fw.SHA || sent["size"] != float64(len(big)) {
		t.Errorf("sent %v", sent)
	}
	p, err := f.FirmwarePath(fw.SHA + ".bin.z")
	if err != nil {
		t.Fatal(err)
	}
	file, err := os.Open(p)
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	zr, err := zlib.NewReader(file)
	if err != nil {
		t.Fatal(err)
	}
	if got, err := io.ReadAll(zr); err != nil || !bytes.Equal(got, big) {
		t.Errorf("unpacked %d bytes, %v", len(got), err)
	}
	if got := f.Firmwares(); len(got) != 2 {
		t.Errorf("%d firmwares listed, want 2", len(got))
	}
	if err := f.DeleteFirmware(fw.SHA); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(p); !os.IsNotExist(err) {
		t.Errorf("the compressed copy outlived the image: %v", err)
	}
	if _, err := f.FirmwarePath("../venue.db.z"); err == nil {
		t.Error("a path outside the folder")
	}
}
