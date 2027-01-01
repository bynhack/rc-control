// Package broker runs the venue's MQTT broker inside the server, so the Mac
// needs nothing else installed.
//
// Clients on the Mac itself (the server, simulated arches) need no login.
// Every other client is a provisioned device: it logs in with its id and
// password, and may only use its own topics (see package fleet).
package broker

import (
	"bytes"
	"log/slog"
	"net"
	"strings"

	mqtt "github.com/mochi-mqtt/server/v2"
	"github.com/mochi-mqtt/server/v2/listeners"
	"github.com/mochi-mqtt/server/v2/packets"
)

// Devices is what the broker asks about device logins and topics.
type Devices interface {
	Authenticate(user, pass string) bool
	Connected(id string)
	Disconnected(id string)
}

type Broker struct{ srv *mqtt.Server }

// Start listens on addr (":1883" for the venue network).
func Start(addr string, devs Devices, mayPub, maySub func(user, topic string) bool, log *slog.Logger) (*Broker, error) {
	srv := mqtt.New(&mqtt.Options{InlineClient: true, Logger: log})
	if err := srv.AddHook(&authHook{srv: srv, devs: devs, mayPub: mayPub, maySub: maySub}, nil); err != nil {
		return nil, err
	}
	if err := srv.AddListener(listeners.NewTCP(listeners.Config{ID: "tcp", Address: addr})); err != nil {
		return nil, err
	}
	go func() {
		if err := srv.Serve(); err != nil {
			slog.Error("mqtt", "err", err)
		}
	}()
	return &Broker{srv: srv}, nil
}

func (b *Broker) Close() error { return b.srv.Close() }

func (b *Broker) Publish(topic string, payload []byte) error {
	return b.srv.Publish(topic, payload, false, 1)
}

// OnArch calls fn for every arch line: rc/arch/{id}/line carries the arch's
// own output lines, rc/arch/{id}/pass a plain crossing.
func (b *Broker) OnArch(fn func(archID string, payload []byte)) error {
	h := func(cl *mqtt.Client, sub packets.Subscription, pk packets.Packet) {
		parts := strings.Split(pk.TopicName, "/")
		if len(parts) != 4 || parts[2] == "" {
			return
		}
		fn(parts[2], pk.Payload)
	}
	if err := b.srv.Subscribe("rc/arch/+/line", 1, h); err != nil {
		return err
	}
	return b.srv.Subscribe("rc/arch/+/pass", 2, h)
}

// OnDevice calls fn for rc/dev/{id}/{hello|state|event|req}.
func (b *Broker) OnDevice(fn func(id, kind string, payload []byte)) error {
	h := func(cl *mqtt.Client, sub packets.Subscription, pk packets.Packet) {
		parts := strings.Split(pk.TopicName, "/")
		if len(parts) != 4 || parts[2] == "" {
			return
		}
		fn(parts[2], parts[3], pk.Payload)
	}
	for i, k := range []string{"hello", "state", "event", "req", "scan"} {
		if err := b.srv.Subscribe("rc/dev/+/"+k, 10+i, h); err != nil {
			return err
		}
	}
	return nil
}

type authHook struct {
	mqtt.HookBase
	srv            *mqtt.Server
	devs           Devices
	mayPub, maySub func(user, topic string) bool
}

func (h *authHook) ID() string { return "venue-auth" }

func (h *authHook) Provides(b byte) bool {
	return bytes.Contains([]byte{mqtt.OnConnectAuthenticate, mqtt.OnACLCheck, mqtt.OnSessionEstablished,
		mqtt.OnDisconnect}, []byte{b})
}

func local(cl *mqtt.Client) bool {
	if cl.Net.Inline {
		return true
	}
	host, _, err := net.SplitHostPort(cl.Net.Remote)
	if err != nil {
		return false
	}
	ip := net.ParseIP(host)
	return ip != nil && ip.IsLoopback()
}

// device is the device id of a logged-in device, "" for a local client.
func device(cl *mqtt.Client) string {
	if local(cl) && len(cl.Properties.Username) == 0 {
		return ""
	}
	return string(cl.Properties.Username)
}

func (h *authHook) OnConnectAuthenticate(cl *mqtt.Client, pk packets.Packet) bool {
	user := string(pk.Connect.Username)
	if user == "" {
		return local(cl)
	}
	ok := h.devs.Authenticate(user, string(pk.Connect.Password)) && cl.ID == user
	if !ok {
		slog.Warn("mqtt login refused", "user", user, "client", cl.ID, "from", cl.Net.Remote)
	}
	return ok
}

func (h *authHook) OnACLCheck(cl *mqtt.Client, topic string, write bool) bool {
	user := device(cl)
	if user == "" {
		return true
	}
	if write {
		return h.mayPub(user, topic)
	}
	return h.maySub(user, topic)
}

func (h *authHook) OnSessionEstablished(cl *mqtt.Client, pk packets.Packet) {
	if id := device(cl); id != "" {
		h.devs.Connected(id)
	}
}

func (h *authHook) OnDisconnect(cl *mqtt.Client, err error, expire bool) {
	if now, ok := h.srv.Clients.Get(cl.ID); ok && now != cl {
		return // the device reconnected and took over this session: it is still online
	}
	if id := device(cl); id != "" {
		h.devs.Disconnected(id)
	}
}
