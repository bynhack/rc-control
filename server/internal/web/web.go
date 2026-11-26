// Package web serves the venue's API and pages.
//
//	GET  /api/tracks                      tracks and arches
//	GET  /api/tracks/{id}/live            the track's snapshot
//	GET  /api/tracks/{id}/stream          snapshots as server-sent events
//	GET  /api/tracks/{id}/passes?limit=   raw arch passes, newest first
//	POST /api/tracks/{id}/sessions        new session (venue.NewSession)
//	GET  /api/sessions?track=&limit=      sessions, newest first
//	GET  /api/sessions/{id}               a session and its standings
//	POST /api/sessions/{id}/{action}      start | checker | finish | abort
//	GET  /screen/track/{id}               the track's big screen
//	GET  /ops                             operations
//
// Fleet management is in fleet.go.
//
// Every page is served from the binary: the venue runs without internet.
package web

import (
	"embed"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"log/slog"
	"net/http"
	"strconv"
	"time"

	"github.com/bynhack/rc-control/server/internal/fleet"
	"github.com/bynhack/rc-control/server/internal/store"
	"github.com/bynhack/rc-control/server/internal/venue"
)

//go:embed static
var static embed.FS

type Server struct {
	v        *venue.Venue
	st       *store.Store
	f        *fleet.Fleet
	mqttPort int
}

func Handler(v *venue.Venue, st *store.Store, f *fleet.Fleet, mqttPort int) http.Handler {
	s := &Server{v: v, st: st, f: f, mqttPort: mqttPort}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /api/tracks", s.tracks)
	mux.HandleFunc("GET /api/tracks/{id}/live", s.live)
	mux.HandleFunc("GET /api/tracks/{id}/stream", s.stream)
	mux.HandleFunc("GET /api/tracks/{id}/passes", s.passes)
	mux.HandleFunc("POST /api/tracks/{id}/sessions", s.createSession)
	mux.HandleFunc("GET /api/sessions", s.sessions)
	mux.HandleFunc("GET /api/sessions/{id}", s.session)
	mux.HandleFunc("POST /api/sessions/{id}/{action}", s.control)

	sub, _ := fs.Sub(static, "static")
	files := http.FileServerFS(sub)
	page := func(name string) http.HandlerFunc {
		return func(w http.ResponseWriter, r *http.Request) {
			w.Header().Set("Cache-Control", "no-cache")
			http.ServeFileFS(w, r, sub, name)
		}
	}
	mux.HandleFunc("GET /screen/track/{id}", page("screen.html"))
	mux.HandleFunc("GET /ops", page("ops.html"))
	s.fleetRoutes(mux, page)
	mux.Handle("GET /static/", http.StripPrefix("/static/", files))
	mux.HandleFunc("GET /{$}", func(w http.ResponseWriter, r *http.Request) {
		http.Redirect(w, r, "/ops", http.StatusFound)
	})
	return mux
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	code := http.StatusBadRequest
	switch {
	case errors.Is(err, venue.ErrNoTrack), errors.Is(err, venue.ErrNoSession):
		code = http.StatusNotFound
	case errors.Is(err, venue.ErrBusy), errors.Is(err, venue.ErrState):
		code = http.StatusConflict
	}
	writeJSON(w, code, map[string]string{"error": err.Error()})
}

func pathInt(r *http.Request, name string) (int64, error) {
	n, err := strconv.ParseInt(r.PathValue(name), 10, 64)
	if err != nil {
		return 0, fmt.Errorf("bad %s", name)
	}
	return n, nil
}

func queryInt(r *http.Request, name string, def, max int) int {
	n, err := strconv.Atoi(r.URL.Query().Get(name))
	if err != nil || n <= 0 {
		return def
	}
	if n > max {
		return max
	}
	return n
}

func (s *Server) tracks(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, 200, map[string]any{"tracks": s.v.Tracks(), "arches": s.v.Arches()})
}

func (s *Server) live(w http.ResponseWriter, r *http.Request) {
	id, err := pathInt(r, "id")
	if err != nil {
		fail(w, err)
		return
	}
	snap, err := s.v.Snapshot(int(id))
	if err != nil {
		fail(w, err)
		return
	}
	writeJSON(w, 200, snap)
}

// stream sends the track's snapshot on every change, and a comment every 15 s
// so proxies and the browser keep the connection open.
func (s *Server) stream(w http.ResponseWriter, r *http.Request) {
	id, err := pathInt(r, "id")
	if err != nil {
		fail(w, err)
		return
	}
	ch, stop, err := s.v.Subscribe(int(id))
	if err != nil {
		fail(w, err)
		return
	}
	defer stop()
	fl, ok := w.(http.Flusher)
	if !ok {
		fail(w, errors.New("streaming not supported"))
		return
	}
	h := w.Header()
	h.Set("Content-Type", "text/event-stream")
	h.Set("Cache-Control", "no-cache")
	h.Set("X-Accel-Buffering", "no")
	ping := time.NewTicker(15 * time.Second)
	defer ping.Stop()
	for {
		select {
		case <-r.Context().Done():
			return
		case b, ok := <-ch:
			if !ok {
				return
			}
			fmt.Fprintf(w, "data: %s\n\n", b)
			fl.Flush()
		case <-ping.C:
			fmt.Fprint(w, ": ping\n\n")
			fl.Flush()
		}
	}
}

func (s *Server) passes(w http.ResponseWriter, r *http.Request) {
	id, err := pathInt(r, "id")
	if err != nil {
		fail(w, err)
		return
	}
	ps, err := s.st.RecentPasses(int(id), queryInt(r, "limit", 30, 500))
	if err != nil {
		slog.Error("passes", "err", err)
		fail(w, err)
		return
	}
	if ps == nil {
		ps = []store.StoredPass{}
	}
	writeJSON(w, 200, ps)
}

func (s *Server) createSession(w http.ResponseWriter, r *http.Request) {
	id, err := pathInt(r, "id")
	if err != nil {
		fail(w, err)
		return
	}
	var n venue.NewSession
	dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 64<<10))
	dec.DisallowUnknownFields()
	if err := dec.Decode(&n); err != nil {
		fail(w, fmt.Errorf("bad request body: %w", err))
		return
	}
	rec, err := s.v.CreateSession(int(id), n)
	if err != nil {
		fail(w, err)
		return
	}
	writeJSON(w, 201, rec)
}

func (s *Server) sessions(w http.ResponseWriter, r *http.Request) {
	track := queryInt(r, "track", 0, 1<<30)
	list, err := s.st.Sessions(track, queryInt(r, "limit", 20, 200))
	if err != nil {
		fail(w, err)
		return
	}
	if list == nil {
		list = []*store.Session{}
	}
	writeJSON(w, 200, list)
}

func (s *Server) session(w http.ResponseWriter, r *http.Request) {
	id, err := pathInt(r, "id")
	if err != nil {
		fail(w, err)
		return
	}
	sv, standings, err := s.v.SessionResult(id)
	if err != nil {
		fail(w, err)
		return
	}
	writeJSON(w, 200, map[string]any{"session": sv, "standings": standings})
}

func (s *Server) control(w http.ResponseWriter, r *http.Request) {
	id, err := pathInt(r, "id")
	if err != nil {
		fail(w, err)
		return
	}
	if err := s.v.Control(id, venue.Action(r.PathValue("action"))); err != nil {
		fail(w, err)
		return
	}
	writeJSON(w, 200, map[string]string{"ok": "true"})
}
