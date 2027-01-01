package web

// USB provisioning through the server's own serial ports, so the page works
// in any browser and in the desktop app (Web Serial is Chrome-only).
//
//	GET /api/serial/ports            the USB serial ports on this computer
//	GET /api/serial/open?port=COM3   WebSocket: the port's bytes out, lines in
//
// Both answer only to the computer itself: the device is plugged into it, and
// its ports are nobody else's to open.

import (
	"net"
	"net/http"
	"sort"
	"strings"
	"sync"

	"github.com/gorilla/websocket"
	"go.bug.st/serial"
	"go.bug.st/serial/enumerator"
)

// usbMakers are the chips our devices show up as: the ESP32's own USB
// (Espressif) and the P4 board's CH343 USB-to-UART (WCH).
var usbMakers = map[string]string{"303A": "车 / 拱门", "1A86": "P4"}

type serialPort struct {
	Port   string `json:"port"`
	Label  string `json:"label"`
	Likely bool   `json:"likely"` // one of ours, by its USB maker
}

func local(r *http.Request) bool {
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return false
	}
	ip := net.ParseIP(host)
	return ip != nil && ip.IsLoopback()
}

func (s *Server) serialPorts(w http.ResponseWriter, r *http.Request) {
	if !local(r) {
		writeJSON(w, http.StatusForbidden, map[string]string{"error": "usb provisioning only on the server itself"})
		return
	}
	list, err := enumerator.GetDetailedPortsList()
	if err != nil {
		writeJSON(w, http.StatusInternalServerError, map[string]string{"error": err.Error()})
		return
	}
	out := []serialPort{}
	for _, p := range list {
		if !p.IsUSB {
			continue
		}
		what, likely := usbMakers[strings.ToUpper(p.VID)]
		label := p.Name
		if likely {
			label += "（" + what + "）"
		} else if p.Product != "" {
			label += "（" + p.Product + "）"
		}
		out = append(out, serialPort{Port: p.Name, Label: label, Likely: likely})
	}
	sort.SliceStable(out, func(i, j int) bool { return out[i].Likely && !out[j].Likely })
	writeJSON(w, http.StatusOK, out)
}

var serialUp = websocket.Upgrader{} // same origin only

func (s *Server) serialOpen(w http.ResponseWriter, r *http.Request) {
	if !local(r) {
		writeJSON(w, http.StatusForbidden, map[string]string{"error": "usb provisioning only on the server itself"})
		return
	}
	name := r.URL.Query().Get("port")
	// DTR and RTS low: on the ESP32 they drive reset and boot mode
	port, err := serial.Open(name, &serial.Mode{
		BaudRate:          115200,
		InitialStatusBits: &serial.ModemOutputBits{DTR: false, RTS: false},
	})
	if err != nil {
		writeJSON(w, http.StatusConflict, map[string]string{"error": "serial port: " + err.Error()})
		return
	}
	ws, err := serialUp.Upgrade(w, r, nil)
	if err != nil {
		port.Close()
		return
	}
	var once sync.Once
	stop := func() { once.Do(func() { port.Close(); ws.Close() }) }
	defer stop()
	go func() { // port -> page
		defer stop()
		buf := make([]byte, 1024)
		for {
			n, err := port.Read(buf)
			if err != nil {
				return
			}
			if n > 0 && ws.WriteMessage(websocket.BinaryMessage, buf[:n]) != nil {
				return
			}
		}
	}()
	for { // page -> port
		_, msg, err := ws.ReadMessage()
		if err != nil {
			return
		}
		if _, err := port.Write(msg); err != nil {
			return
		}
	}
}
