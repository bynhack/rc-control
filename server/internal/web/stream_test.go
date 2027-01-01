package web

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"github.com/bynhack/rc-control/server/internal/fleet"
	"github.com/bynhack/rc-control/server/internal/store"
	"github.com/bynhack/rc-control/server/internal/timing"
	"github.com/bynhack/rc-control/server/internal/venue"
)

func TestStreams(t *testing.T) {
	st, err := store.Open(filepath.Join(t.TempDir(), "v.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer st.Close()
	if err := st.EnsureTracks(1); err != nil {
		t.Fatal(err)
	}
	v, err := venue.New(st, nil)
	if err != nil {
		t.Fatal(err)
	}
	f := fleet.New(st, func(string, []byte) error { return nil })
	srv := httptest.NewServer(Handler(v, st, f, 1883))
	defer srv.Close()

	dial := func(path string) *websocket.Conn {
		t.Helper()
		c, _, err := websocket.DefaultDialer.Dial("ws"+strings.TrimPrefix(srv.URL, "http")+path, nil)
		if err != nil {
			t.Fatal(path, err)
		}
		c.SetReadDeadline(time.Now().Add(5 * time.Second))
		return c
	}

	// a track: the snapshot at once, then one on a change
	c := dial("/api/tracks/1/stream")
	defer c.Close()
	var snap venue.Snapshot
	if err := c.ReadJSON(&snap); err != nil || snap.Track.ID != 1 || snap.Session != nil {
		t.Fatalf("first: %+v %v", snap, err)
	}
	if _, err := v.CreateSession(1, venue.NewSession{Kind: timing.Practice, Open: true}); err != nil {
		t.Fatal(err)
	}
	if err := c.ReadJSON(&snap); err != nil || snap.Session == nil {
		t.Fatalf("after a change: %+v %v", snap, err)
	}

	// the fleet
	d := dial("/api/fleet/stream")
	defer d.Close()
	var fs map[string]json.RawMessage
	if err := d.ReadJSON(&fs); err != nil || fs["devices"] == nil {
		t.Fatalf("fleet: %v %v", fs, err)
	}
	f.Touch()
	if err := d.ReadJSON(&fs); err != nil {
		t.Fatal("fleet after a change:", err)
	}

	// another site's page may not listen in
	if _, _, err := websocket.DefaultDialer.Dial("ws"+strings.TrimPrefix(srv.URL, "http")+"/api/fleet/stream",
		http.Header{"Origin": {"http://elsewhere.example"}}); err == nil {
		t.Fatal("accepted another origin")
	}

	// no such track: an ordinary error
	r, err := http.Get(srv.URL + "/api/tracks/9/stream")
	if err != nil {
		t.Fatal(err)
	}
	r.Body.Close()
	if r.StatusCode != 404 {
		t.Fatal("track 9:", r.Status)
	}

	// plain GET still gives server-sent events
	r, err = http.Get(srv.URL + "/api/tracks/1/stream")
	if err != nil {
		t.Fatal(err)
	}
	defer r.Body.Close()
	b := make([]byte, 6)
	if _, err := r.Body.Read(b); err != nil || string(b) != "data: " {
		t.Fatalf("sse: %q %v", b, err)
	}
}
