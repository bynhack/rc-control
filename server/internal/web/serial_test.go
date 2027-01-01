package web

import (
	"net/http/httptest"
	"testing"
)

// The serial ports belong to the computer itself: nobody on the venue
// network may list or open them.
func TestSerialOnlyLocal(t *testing.T) {
	s := &Server{}
	for _, c := range []struct {
		from string
		want bool
	}{
		{"127.0.0.1:5000", true},
		{"[::1]:5000", true},
		{"192.168.5.48:5000", false},
		{"", false},
	} {
		r := httptest.NewRequest("GET", "/api/serial/ports", nil)
		r.RemoteAddr = c.from
		if got := local(r); got != c.want {
			t.Errorf("local(%q) = %v, want %v", c.from, got, c.want)
		}
		if !c.want {
			for name, h := range map[string]func(){
				"ports": func() { w := httptest.NewRecorder(); s.serialPorts(w, r); check(t, c.from, "ports", w.Code) },
				"open":  func() { w := httptest.NewRecorder(); s.serialOpen(w, r); check(t, c.from, "open", w.Code) },
			} {
				_ = name
				h()
			}
		}
	}
}

func check(t *testing.T, from, what string, code int) {
	t.Helper()
	if code != 403 {
		t.Errorf("%s from %q: status %d, want 403", what, from, code)
	}
}
