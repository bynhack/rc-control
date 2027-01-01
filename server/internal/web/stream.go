package web

// Live updates to the pages. A .../stream address answers a WebSocket upgrade
// with one JSON text message per snapshot, and a plain GET with the same as
// server-sent events.
//
// The pages use WebSocket: a browser allows only 6 plain HTTP connections to
// one server over all its tabs, and every open event stream holds one, so a
// few open pages would keep the next one from loading. WebSockets don't count.

import (
	"errors"
	"fmt"
	"net/http"
	"time"

	"github.com/gorilla/websocket"
)

const (
	streamPing  = 15 * time.Second
	streamWrite = 10 * time.Second // a client that takes nothing for this long is gone
)

var upgrader = websocket.Upgrader{} // same origin only (the default)

// stream is one page following something. Only one goroutine may send.
type stream struct {
	send func(b []byte) error
	ping func() error
	done <-chan struct{} // the page left
	stop func()
}

// openStream answers the request. On an error it has already replied.
func openStream(w http.ResponseWriter, r *http.Request) (*stream, error) {
	if websocket.IsWebSocketUpgrade(r) {
		c, err := upgrader.Upgrade(w, r, nil)
		if err != nil {
			return nil, err
		}
		done := make(chan struct{})
		c.SetReadLimit(1 << 10)
		late := func() { c.SetReadDeadline(time.Now().Add(3 * streamPing)) }
		late()
		c.SetPongHandler(func(string) error { late(); return nil })
		go func() { // the page sends nothing: this only sees pongs and the close
			defer close(done)
			for {
				if _, _, err := c.ReadMessage(); err != nil {
					return
				}
			}
		}()
		return &stream{
			send: func(b []byte) error {
				c.SetWriteDeadline(time.Now().Add(streamWrite))
				return c.WriteMessage(websocket.TextMessage, b)
			},
			ping: func() error { return c.WriteControl(websocket.PingMessage, nil, time.Now().Add(streamWrite)) },
			done: done,
			stop: func() { c.Close() },
		}, nil
	}
	fl, ok := w.(http.Flusher)
	if !ok {
		err := errors.New("streaming not supported")
		fail(w, err)
		return nil, err
	}
	h := w.Header()
	h.Set("Content-Type", "text/event-stream")
	h.Set("Cache-Control", "no-cache")
	h.Set("X-Accel-Buffering", "no")
	write := func(format string, a ...any) error {
		_, err := fmt.Fprintf(w, format, a...)
		fl.Flush()
		return err
	}
	return &stream{
		send: func(b []byte) error { return write("data: %s\n\n", b) },
		ping: func() error { return write(": ping\n\n") },
		done: r.Context().Done(),
		stop: func() {},
	}, nil
}
