package fleet

// Enrollment: a P4, a car or an arch joins the venue without USB (a car or an arch must have had
// the venue WiFi set once, over USB, since it has no screen). It finds the server on the
// LAN (discover.go), then asks to join over HTTP with a random nonce, and
// polls. The request shows on /fleet with a 4-digit code that the P4 also
// shows on its screen; once staff accept it there, the next poll with the
// same nonce gets the broker login. A different nonce (another device using
// the same id, or the P4 restarted) starts a new request.

import (
	"crypto/sha256"
	"encoding/binary"
	"errors"
	"fmt"
	"time"
)

const (
	pendingTTL = 2 * time.Minute // a request not polled for this long is dropped
	maxPending = 16
)

type pending struct {
	carNo                     int // a car's lap transponder number (shown small; the name identifies it)
	kind, fw, ip, nonce, code string
	firstMs, seenMs           int64
	key                       string // set once accepted
}

// PendingView is a join request, for the page.
type PendingView struct {
	ID       string `json:"id"`
	Kind     string `json:"kind"`
	CarNo    int    `json:"car_no,omitempty"`
	FW       string `json:"fw"`
	IP       string `json:"ip"`
	Code     string `json:"code"`
	AtMs     int64  `json:"at_ms"`
	Known    bool   `json:"known"` // already on the fleet (it lost its login)
	Accepted bool   `json:"accepted"`
}

// EnrollReply is what the device gets back.
type EnrollReply struct {
	State string `json:"state"` // pending | ok
	Code  string `json:"code,omitempty"`
	User  string `json:"user,omitempty"`
	Key   string `json:"key,omitempty"`
}

func enrollCode(id, nonce string) string {
	h := sha256.Sum256([]byte(id + "/" + nonce))
	return fmt.Sprintf("%04d", binary.BigEndian.Uint32(h[:4])%10000)
}

func (f *Fleet) prunePending(now time.Time) {
	for id, p := range f.pend {
		if now.UnixMilli()-p.seenMs > pendingTTL.Milliseconds() {
			delete(f.pend, id)
			f.changed()
		}
	}
}

// Enroll handles a device's request (and its polls).
func (f *Fleet) Enroll(id, kind, fw, nonce, ip string, carNo int) (*EnrollReply, error) {
	if kind != "wheel" && kind != "car" && kind != "arch" {
		return nil, errors.New("kind must be wheel, car or arch")
	}
	if len(nonce) < 16 || len(nonce) > 64 {
		return nil, errors.New("bad nonce")
	}
	now := time.Now()
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.pend == nil {
		f.pend = map[string]*pending{}
	}
	f.prunePending(now)
	p := f.pend[id]
	if p == nil || p.nonce != nonce {
		if p == nil && len(f.pend) >= maxPending {
			return nil, errors.New("too many devices waiting")
		}
		p = &pending{kind: kind, nonce: nonce, code: enrollCode(id, nonce), firstMs: now.UnixMilli()}
		f.pend[id] = p
		f.changed()
	}
	if p.fw != fw || p.ip != ip || p.carNo != carNo {
		p.fw, p.ip, p.carNo = fw, ip, carNo
		f.changed()
	}
	p.seenMs = now.UnixMilli()
	if p.key != "" {
		return &EnrollReply{State: "ok", User: id, Key: p.key}, nil
	}
	return &EnrollReply{State: "pending", Code: p.code}, nil
}

// Accept lets a waiting device in: it is provisioned (a new password) and its
// next poll gets the login.
func (f *Fleet) Accept(id, name string) error {
	f.mu.Lock()
	p := f.pend[id]
	if p == nil {
		f.mu.Unlock()
		return errors.New("no request from this device (it has to be on the WiFi and polling)")
	}
	kind := p.kind
	f.mu.Unlock()
	if d, err := f.st.Device(id); err == nil && name == "" {
		name = d.Name
	}
	pass, err := f.Provision(id, kind, name)
	if err != nil {
		return err
	}
	f.mu.Lock()
	if p := f.pend[id]; p != nil {
		p.key = pass
	}
	f.changed()
	f.mu.Unlock()
	return nil
}

// Reject drops a request. The device keeps asking, so it comes back if it is
// still on: delete is for clearing a stale one.
func (f *Fleet) Reject(id string) {
	f.mu.Lock()
	delete(f.pend, id)
	f.changed()
	f.mu.Unlock()
}

// enrolled forgets a request once its device is on the broker with the login.
func (f *Fleet) enrolled(id string) {
	if p := f.pend[id]; p != nil && p.key != "" {
		delete(f.pend, id)
		f.changed()
	}
}

func (f *Fleet) pendingViews() []PendingView {
	out := []PendingView{}
	f.prunePending(time.Now())
	for id, p := range f.pend {
		out = append(out, PendingView{ID: id, Kind: p.kind, CarNo: p.carNo, FW: p.fw, IP: p.ip, Code: p.code, AtMs: p.firstMs, Accepted: p.key != ""})
	}
	return out
}
