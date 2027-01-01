package web

// Fleet management (phase 3):
//
//	GET    /api/fleet                   devices, stations and pairing (fleet.Snapshot)
//	GET    /api/fleet/stream            the same, on every change (stream.go)
//	GET    /api/net                     the server's addresses, for provisioning
//	POST   /api/devices                 {id, kind, name} provision: returns the broker login
//	PATCH  /api/devices/{id}            {name, limit, track}
//	DELETE /api/devices/{id}
//	POST   /api/devices/{id}/pair       {station}
//	POST   /api/devices/{id}/reboot
//	POST   /api/stations                {name, track, phrase, wheel}
//	PUT    /api/stations/{id}           {name, track, phrase, wheel}
//	DELETE /api/stations/{id}
//	POST   /api/stations/{id}/write_tx  write the station's UID into its P4's ELRS module
//	POST   /api/enroll                  {id, kind, fw, nonce}: a P4 asks to join (and polls); see fleet/enroll.go
//	POST   /api/enroll/{id}/accept      {name}: let it in
//	DELETE /api/enroll/{id}             drop the request
//	GET    /fleet, /fleet/stations, /fleet/discover   the fleet pages (cars, driver stations, devices asking to join)
//	GET    /api/firmware                uploaded firmware images (cars, P4s)
//	POST   /api/firmware                upload one (the .bin as the body)
//	DELETE /api/firmware/{sha}
//	POST   /api/devices/{id}/ota        update a car or a P4 over WiFi: {sha}
//	POST   /api/devices/{id}/wifi       move a car to another WiFi: {ssid, pass}
//	POST   /api/devices/{id}/scan       ask a car which WiFi networks it hears
//	GET    /api/devices/{id}/scan       its last answer: {age_ms, scan: {aps: [{ssid, rssi, lock}], cur}}
//	GET    /fw/{sha}.bin                the image, for the car
//	GET    /provision                   USB provisioning (serial.go: open it on the server itself)

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/bynhack/rc-control/server/internal/fleet"
	"github.com/bynhack/rc-control/server/internal/store"
)

func (s *Server) fleetRoutes(mux *http.ServeMux, page func(string) http.HandlerFunc) {
	mux.HandleFunc("GET /api/fleet", s.fleetSnap)
	mux.HandleFunc("GET /api/fleet/stream", s.fleetStream)
	mux.HandleFunc("GET /api/net", s.netInfo)
	mux.HandleFunc("POST /api/devices", s.provision)
	mux.HandleFunc("GET /api/serial/ports", s.serialPorts)
	mux.HandleFunc("GET /api/serial/open", s.serialOpen)
	mux.HandleFunc("PATCH /api/devices/{id}", s.patchDevice)
	mux.HandleFunc("DELETE /api/devices/{id}", s.deleteDevice)
	mux.HandleFunc("POST /api/devices/{id}/pair", s.pair)
	mux.HandleFunc("POST /api/devices/{id}/reboot", s.reboot)
	mux.HandleFunc("POST /api/devices/{id}/ota", s.ota)
	mux.HandleFunc("POST /api/devices/{id}/wifi", s.wifi)
	mux.HandleFunc("POST /api/devices/{id}/scan", s.scanWiFi)
	mux.HandleFunc("GET /api/devices/{id}/scan", s.wifiScan)
	mux.HandleFunc("GET /api/firmware", s.firmwares)
	mux.HandleFunc("POST /api/firmware", s.addFirmware)
	mux.HandleFunc("DELETE /api/firmware/{sha}", s.deleteFirmware)
	mux.HandleFunc("GET /fw/{file}", s.firmwareFile)
	mux.HandleFunc("POST /api/stations", s.putStation)
	mux.HandleFunc("PUT /api/stations/{id}", s.putStation)
	mux.HandleFunc("DELETE /api/stations/{id}", s.deleteStation)
	mux.HandleFunc("POST /api/stations/{id}/write_tx", s.writeTX)
	mux.HandleFunc("POST /api/enroll", s.enroll)
	mux.HandleFunc("POST /api/enroll/{id}/accept", s.acceptEnroll)
	mux.HandleFunc("DELETE /api/enroll/{id}", s.rejectEnroll)
	mux.HandleFunc("GET /fleet", page("cars.html"))
	mux.HandleFunc("GET /fleet/stations", page("stations.html"))
	mux.HandleFunc("GET /fleet/discover", page("discover.html"))
	mux.HandleFunc("GET /provision", page("provision.html"))
}

func failFleet(w http.ResponseWriter, err error) {
	code := http.StatusBadRequest
	switch {
	case errors.Is(err, store.ErrNotFound):
		code = http.StatusNotFound
	case errors.Is(err, fleet.ErrOffline), errors.Is(err, fleet.ErrBusy):
		code = http.StatusConflict
	}
	writeJSON(w, code, map[string]string{"error": err.Error()})
}

func decode(w http.ResponseWriter, r *http.Request, v any) error {
	dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 16<<10))
	dec.DisallowUnknownFields()
	if err := dec.Decode(v); err != nil {
		return fmt.Errorf("bad request body: %w", err)
	}
	return nil
}

func (s *Server) devID(r *http.Request) (string, error) { return fleet.NormID(r.PathValue("id")) }

func (s *Server) fleetSnap(w http.ResponseWriter, r *http.Request) {
	snap, err := s.f.Snapshot()
	if err != nil {
		failFleet(w, err)
		return
	}
	writeJSON(w, 200, snap)
}

// fleetStream sends the snapshot on a change, at most twice a second (cars
// report every second each), and a comment every 15 s.
func (s *Server) fleetStream(w http.ResponseWriter, r *http.Request) {
	out, err := openStream(w, r)
	if err != nil {
		return
	}
	defer out.stop()
	ch, stop := s.f.Subscribe()
	defer stop()
	send := func() bool {
		snap, err := s.f.Snapshot()
		if err != nil {
			return false
		}
		b, _ := json.Marshal(snap)
		return out.send(b) == nil
	}
	if !send() {
		return
	}
	ping := time.NewTicker(streamPing)
	defer ping.Stop()
	for {
		select {
		case <-out.done:
			return
		case <-ch:
			select {
			case <-out.done:
				return
			case <-time.After(500 * time.Millisecond):
			}
			if !send() {
				return
			}
		case <-ping.C:
			if out.ping() != nil {
				return
			}
		}
	}
}

// netInfo lists the Mac's IPv4 addresses (the devices' broker address) and
// the broker port.
func (s *Server) netInfo(w http.ResponseWriter, r *http.Request) {
	var addrs []map[string]string
	ifs, _ := net.Interfaces()
	for _, in := range ifs {
		if in.Flags&net.FlagUp == 0 || in.Flags&(net.FlagLoopback|net.FlagPointToPoint) != 0 { // skip VPN tunnels
			continue
		}
		as, _ := in.Addrs()
		for _, a := range as {
			if ipn, ok := a.(*net.IPNet); ok && ipn.IP.To4() != nil && !ipn.IP.IsLinkLocalUnicast() {
				addrs = append(addrs, map[string]string{"if": in.Name, "ip": ipn.IP.String()})
			}
		}
	}
	if addrs == nil {
		addrs = []map[string]string{}
	}
	writeJSON(w, 200, map[string]any{"addrs": addrs, "mqtt_port": s.mqttPort})
}

func (s *Server) provision(w http.ResponseWriter, r *http.Request) {
	var req struct {
		ID   string `json:"id"`
		Kind string `json:"kind"`
		Name string `json:"name"`
	}
	if err := decode(w, r, &req); err != nil {
		failFleet(w, err)
		return
	}
	id, err := fleet.NormID(req.ID)
	if err != nil {
		failFleet(w, err)
		return
	}
	pass, err := s.f.Provision(id, req.Kind, strings.TrimSpace(req.Name))
	if err != nil {
		failFleet(w, err)
		return
	}
	writeJSON(w, 201, map[string]string{"id": id, "user": id, "pass": pass})
}

func (s *Server) patchDevice(w http.ResponseWriter, r *http.Request) {
	id, err := s.devID(r)
	if err != nil {
		failFleet(w, err)
		return
	}
	var req struct {
		Name  *string `json:"name"`
		Limit *int    `json:"limit"`
		Track *int    `json:"track"` // an arch's
	}
	if err := decode(w, r, &req); err != nil {
		failFleet(w, err)
		return
	}
	if req.Name != nil {
		if err := s.st.SetDeviceName(id, strings.TrimSpace(*req.Name)); err != nil {
			failFleet(w, err)
			return
		}
		s.f.Touch()
	}
	if req.Track != nil {
		if err := s.f.SetTrack(id, *req.Track); err != nil {
			failFleet(w, err)
			return
		}
	}
	if req.Limit != nil { // the lap transponder code is the server's (fleet/ir.go)
		if err := s.f.Set(id, nil, req.Limit); err != nil {
			failFleet(w, err)
			return
		}
	}
	writeJSON(w, 200, map[string]string{"ok": "true"})
}

func (s *Server) deleteDevice(w http.ResponseWriter, r *http.Request) {
	id, err := s.devID(r)
	if err == nil {
		err = s.f.Delete(id)
	}
	if err != nil {
		failFleet(w, err)
		return
	}
	s.f.Touch()
	writeJSON(w, 200, map[string]string{"ok": "true"})
}

func (s *Server) pair(w http.ResponseWriter, r *http.Request) {
	id, err := s.devID(r)
	if err != nil {
		failFleet(w, err)
		return
	}
	var req struct {
		Station int `json:"station"`
	}
	if err := decode(w, r, &req); err != nil {
		failFleet(w, err)
		return
	}
	if err := s.f.Pair(id, req.Station); err != nil {
		failFleet(w, err)
		return
	}
	writeJSON(w, 202, map[string]string{"ok": "true"})
}

func (s *Server) reboot(w http.ResponseWriter, r *http.Request) {
	id, err := s.devID(r)
	if err == nil {
		err = s.f.Reboot(id)
	}
	if err != nil {
		failFleet(w, err)
		return
	}
	writeJSON(w, 202, map[string]string{"ok": "true"})
}

// ---- firmware over WiFi (fleet/firmware.go) ----

func failFirmware(w http.ResponseWriter, err error) {
	switch {
	case errors.Is(err, fleet.ErrNoFirmware):
		writeJSON(w, http.StatusNotFound, map[string]string{"error": err.Error()})
	case errors.Is(err, fleet.ErrInSession), errors.Is(err, fleet.ErrDriving):
		writeJSON(w, http.StatusConflict, map[string]string{"error": err.Error()})
	default:
		failFleet(w, err)
	}
}

func (s *Server) firmwares(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, 200, s.f.Firmwares())
}

// addFirmware takes the image as the request body (the page sends the file itself).
func (s *Server) addFirmware(w http.ResponseWriter, r *http.Request) {
	b, err := io.ReadAll(http.MaxBytesReader(w, r.Body, fleet.MaxFirmware))
	if err != nil {
		writeJSON(w, http.StatusRequestEntityTooLarge, map[string]string{"error": "the image is bigger than the board's app partition"})
		return
	}
	fw, err := s.f.AddFirmware(b)
	if err != nil {
		failFirmware(w, err)
		return
	}
	writeJSON(w, 201, fw)
}

func (s *Server) deleteFirmware(w http.ResponseWriter, r *http.Request) {
	if err := s.f.DeleteFirmware(r.PathValue("sha")); err != nil {
		failFirmware(w, err)
		return
	}
	writeJSON(w, 200, map[string]string{"ok": "true"})
}

// firmwareFile is what a device fetches: /fw/<sha256>.bin, or .bin.z compressed.
func (s *Server) firmwareFile(w http.ResponseWriter, r *http.Request) {
	p, err := s.f.FirmwarePath(r.PathValue("file"))
	if err != nil {
		http.NotFound(w, r)
		return
	}
	w.Header().Set("Content-Type", "application/octet-stream")
	http.ServeFile(w, r, p)
}

func (s *Server) scanWiFi(w http.ResponseWriter, r *http.Request) {
	id, err := s.devID(r)
	if err == nil {
		err = s.f.ScanWiFi(id)
	}
	if err != nil {
		failFleet(w, err)
		return
	}
	writeJSON(w, 202, map[string]string{"ok": "true"})
}

func (s *Server) wifiScan(w http.ResponseWriter, r *http.Request) {
	id, err := s.devID(r)
	if err != nil {
		failFleet(w, err)
		return
	}
	scan, age := s.f.WiFiScan(id)
	if scan == nil {
		writeJSON(w, 200, map[string]any{"age_ms": -1})
		return
	}
	writeJSON(w, 200, map[string]any{"age_ms": age.Milliseconds(), "scan": scan})
}

func (s *Server) wifi(w http.ResponseWriter, r *http.Request) {
	var req struct {
		SSID string `json:"ssid"`
		Pass string `json:"pass"`
	}
	id, err := s.devID(r)
	if err == nil {
		err = decode(w, r, &req)
	}
	if err == nil {
		err = s.f.SetWiFi(id, req.SSID, req.Pass)
	}
	if err != nil {
		failFleet(w, err)
		return
	}
	writeJSON(w, 202, map[string]string{"ok": "true"})
}

func (s *Server) ota(w http.ResponseWriter, r *http.Request) {
	var req struct {
		SHA string `json:"sha"`
	}
	id, err := s.devID(r)
	if err == nil {
		err = decode(w, r, &req)
	}
	if err == nil {
		err = s.f.OTA(id, req.SHA)
	}
	if err != nil {
		failFirmware(w, err)
		return
	}
	writeJSON(w, 202, map[string]string{"ok": "true"})
}

func (s *Server) putStation(w http.ResponseWriter, r *http.Request) {
	var st store.Station
	if r.PathValue("id") != "" { // fields left out keep their value
		n, err := strconv.Atoi(r.PathValue("id"))
		if err != nil {
			failFleet(w, err)
			return
		}
		old, err := s.st.Station(n)
		if err != nil {
			failFleet(w, err)
			return
		}
		st = *old
	}
	if err := decode(w, r, &struct {
		Name   *string `json:"name"`
		Track  *int    `json:"track"`
		Phrase *string `json:"phrase"`
		Wheel  *string `json:"wheel"`
	}{&st.Name, &st.Track, &st.Phrase, &st.Wheel}); err != nil {
		failFleet(w, err)
		return
	}
	st.Name, st.Phrase = strings.TrimSpace(st.Name), strings.TrimSpace(st.Phrase)
	if st.Name == "" {
		failFleet(w, errors.New("name is required"))
		return
	}
	if st.Track < 1 {
		st.Track = 1
	}
	if st.Wheel != "" {
		id, err := fleet.NormID(st.Wheel)
		if err != nil {
			failFleet(w, err)
			return
		}
		st.Wheel = id
	}
	if st.Phrase != "" && fleet.UID(st.Phrase) == nil {
		failFleet(w, errors.New("bad binding phrase"))
		return
	}
	var err error
	if r.PathValue("id") == "" {
		err = s.st.AddStation(&st)
	} else {
		err = s.st.UpdateStation(&st)
	}
	if err != nil {
		failFleet(w, err)
		return
	}
	s.f.Touch()
	writeJSON(w, 200, st)
}

func (s *Server) deleteStation(w http.ResponseWriter, r *http.Request) {
	n, err := strconv.Atoi(r.PathValue("id"))
	if err == nil {
		err = s.st.DeleteStation(n)
	}
	if err != nil {
		failFleet(w, err)
		return
	}
	s.f.Touch()
	writeJSON(w, 200, map[string]string{"ok": "true"})
}

func (s *Server) writeTX(w http.ResponseWriter, r *http.Request) {
	n, err := strconv.Atoi(r.PathValue("id"))
	if err == nil {
		err = s.f.WriteTX(n)
	}
	if err != nil {
		failFleet(w, err)
		return
	}
	writeJSON(w, 202, map[string]string{"ok": "true"})
}

func (s *Server) enroll(w http.ResponseWriter, r *http.Request) {
	var req struct {
		ID    string `json:"id"`
		Kind  string `json:"kind"`
		FW    string `json:"fw"`
		Nonce string `json:"nonce"`
		Car   int    `json:"car"`
	}
	if err := decode(w, r, &req); err != nil {
		failFleet(w, err)
		return
	}
	id, err := fleet.NormID(req.ID)
	if err != nil {
		failFleet(w, err)
		return
	}
	ip, _, _ := net.SplitHostPort(r.RemoteAddr)
	rep, err := s.f.Enroll(id, req.Kind, req.FW, req.Nonce, ip, req.Car)
	if err != nil {
		failFleet(w, err)
		return
	}
	out := map[string]any{"state": rep.State, "code": rep.Code}
	if rep.State == "ok" {
		out["user"], out["key"], out["mqtt"] = rep.User, rep.Key, s.mqttPort
	}
	writeJSON(w, 200, out)
}

func (s *Server) acceptEnroll(w http.ResponseWriter, r *http.Request) {
	id, err := s.devID(r)
	if err != nil {
		failFleet(w, err)
		return
	}
	var req struct {
		Name string `json:"name"`
	}
	if r.ContentLength > 0 {
		if err := decode(w, r, &req); err != nil {
			failFleet(w, err)
			return
		}
	}
	if err := s.f.Accept(id, strings.TrimSpace(req.Name)); err != nil {
		failFleet(w, err)
		return
	}
	writeJSON(w, 200, map[string]string{"ok": "true"})
}

func (s *Server) rejectEnroll(w http.ResponseWriter, r *http.Request) {
	id, err := s.devID(r)
	if err != nil {
		failFleet(w, err)
		return
	}
	s.f.Reject(id)
	writeJSON(w, 200, map[string]string{"ok": "true"})
}
