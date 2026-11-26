// Package discover lets devices find the venue server on the LAN without
// being told its address: a device broadcasts "rc-venue?" to UDP port Port,
// and the server answers from its own address with its web and broker ports:
//
//	{"rcvenue":1,"http":8080,"mqtt":1883}
//
// The device takes the server's address from where the answer came from.
// Plain UDP broadcast rather than mDNS: no library on either side, and it
// works on the networks a venue uses (one flat LAN). A network that blocks
// broadcast needs the address typed in on the P4's screen.
package discover

import (
	"context"
	"encoding/json"
	"log/slog"
	"net"
	"strings"
)

const (
	Port  = 41883
	query = "rc-venue?"
)

// Serve answers discovery queries until ctx ends.
func Serve(ctx context.Context, httpPort, mqttPort int, log *slog.Logger) error {
	pc, err := net.ListenUDP("udp4", &net.UDPAddr{Port: Port})
	if err != nil {
		return err
	}
	go func() {
		<-ctx.Done()
		pc.Close()
	}()
	reply, _ := json.Marshal(map[string]int{"rcvenue": 1, "http": httpPort, "mqtt": mqttPort})
	go func() {
		buf := make([]byte, 256)
		for {
			n, from, err := pc.ReadFromUDP(buf)
			if err != nil {
				if ctx.Err() == nil {
					log.Warn("discover", "err", err)
				}
				return
			}
			if !strings.HasPrefix(string(buf[:n]), query) {
				continue
			}
			if _, err := pc.WriteToUDP(reply, from); err != nil {
				log.Warn("discover reply", "to", from, "err", err)
			}
			log.Debug("discover", "from", from)
		}
	}()
	return nil
}
