// The venue server as a desktop app for the venue's Windows computer: the
// server from ../internal/app, a window on its own pages, and a tray icon
// that keeps it running when the window is closed.
//
// Built with Go 1.26 (Wails v3 needs it); the server itself stays on 1.25.
// See README.md here for building the .exe and the installer.
package main

import (
	"context"
	_ "embed"
	"errors"
	"flag"
	"fmt"
	"html"
	"io"
	"log/slog"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"syscall"
	"time"

	"github.com/bynhack/rc-control/server/internal/app"
	"github.com/wailsapp/wails/v3/pkg/application"
	"github.com/wailsapp/wails/v3/pkg/events"
)

//go:embed icon.png
var icon []byte

const (
	name    = "RC 场馆管理"
	autoID  = "rc-venue" // the name of the "start with Windows" entry
	maxLogB = 4 << 20
)

// version is set by the build: -ldflags "-X main.version=1.0.0"
var version = "dev"

// state is what the window shows before the server's own pages can.
type state struct {
	mu  sync.Mutex
	err string
}

func (s *state) fail(msg string) { s.mu.Lock(); s.err = msg; s.mu.Unlock() }

func (s *state) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	msg := s.err
	s.mu.Unlock()
	body := `<h1>正在启动…</h1>`
	if msg != "" {
		body = `<h1>服务器没有启动</h1><p>` + html.EscapeString(msg) + `</p>`
	}
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	fmt.Fprintf(w, `<!doctype html><meta charset="utf-8"><title>%s</title>
<style>body{font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif;background:#0e1218;color:#e8ecf2;display:grid;place-content:center;height:100vh;margin:0;padding:0 40px;text-align:center}
h1{font-size:20px;font-weight:600;margin:0 0 10px}p{color:#a3adbd;margin:0;max-width:520px;white-space:pre-line}</style>%s`, name, body)
}

// why says in the operator's words why the server could not start.
func why(err error, httpAddr, mqttAddr string) string {
	if errors.Is(err, syscall.EADDRINUSE) || strings.Contains(err.Error(), "address already in use") ||
		strings.Contains(err.Error(), "Only one usage of each socket address") {
		port := httpAddr
		if strings.Contains(err.Error(), "mqtt") {
			port = mqttAddr
		}
		return "端口 " + strings.TrimPrefix(port, ":") + " 被别的程序占用了。\n关掉那个程序，再重新打开本程序。\n\n" + err.Error()
	}
	return err.Error()
}

// logTo sends the log to a file beside the database: a Windows app has no
// terminal to print to. One old file is kept.
func logTo(dir string) (string, error) {
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return "", err
	}
	path := filepath.Join(dir, "server.log")
	if st, err := os.Stat(path); err == nil && st.Size() > maxLogB {
		os.Rename(path, path+".old")
	}
	f, err := os.OpenFile(path, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o644)
	if err != nil {
		return "", err
	}
	slog.SetDefault(slog.New(slog.NewTextHandler(io.MultiWriter(f, os.Stderr), &slog.HandlerOptions{Level: slog.LevelInfo})))
	return path, nil
}

// backup copies the database aside the first time a new version runs, so an
// update that goes wrong can be undone by hand. Nothing has the files open
// yet, so the database and its write-ahead log copy as one consistent set.
// The newest five are kept.
func backup(dbPath string) {
	dir := filepath.Dir(dbPath)
	mark := filepath.Join(dir, "version")
	old, _ := os.ReadFile(mark)
	was := strings.TrimSpace(string(old))
	if was == version {
		return
	}
	defer os.WriteFile(mark, []byte(version+"\n"), 0o644)
	if _, err := os.Stat(dbPath); err != nil {
		return // a new venue: nothing to keep
	}
	if was == "" {
		was = "before"
	}
	to := filepath.Join(dir, "backups", time.Now().Format("20060102-150405")+"-"+was)
	if err := os.MkdirAll(to, 0o755); err != nil {
		slog.Warn("backup", "err", err)
		return
	}
	for _, ext := range []string{"", "-wal", "-shm"} {
		b, err := os.ReadFile(dbPath + ext)
		if err != nil {
			continue
		}
		if err := os.WriteFile(filepath.Join(to, filepath.Base(dbPath)+ext), b, 0o644); err != nil {
			slog.Warn("backup", "err", err)
			return
		}
	}
	slog.Info("database backed up before the update", "from", was, "to", to)
	all, _ := filepath.Glob(filepath.Join(dir, "backups", "*"))
	for i := 0; i < len(all)-5; i++ { // names sort by time
		os.RemoveAll(all[i])
	}
}

// lanAddr is the address other devices on the venue network reach us at.
func lanAddr() string {
	addrs, _ := net.InterfaceAddrs()
	for _, a := range addrs {
		if n, ok := a.(*net.IPNet); ok && n.IP.To4() != nil && n.IP.IsPrivate() {
			return n.IP.String()
		}
	}
	return ""
}

// defaultDB is where the data lives: in a "data" folder beside the program when
// there is one (the portable folder: copy it to the venue's computer and open
// it), else in the user's own application data, which an update leaves alone.
func defaultDB() string {
	if exe, err := os.Executable(); err == nil {
		if dir := filepath.Join(filepath.Dir(exe), "data"); isDir(dir) {
			return filepath.Join(dir, "venue.db")
		}
	}
	return app.DefaultDB()
}

func isDir(p string) bool {
	st, err := os.Stat(p)
	return err == nil && st.IsDir()
}

func main() {
	dbPath := flag.String("db", defaultDB(), "SQLite database file")
	httpAddr := flag.String("http", ":8080", "web address")
	mqttAddr := flag.String("mqtt", ":1883", "MQTT address")
	tracks := flag.Int("tracks", 2, "number of tracks")
	hidden := flag.Bool("hidden", false, "start in the tray, without the window (used when starting with Windows)")
	simOn := flag.Bool("sim", false, "demo: simulated arches and cars, sessions back to back; real devices will not find this server")
	flag.Parse()

	dataDir := filepath.Dir(*dbPath)
	logPath, logErr := logTo(dataDir)
	slog.Info("desktop", "version", version, "data", dataDir, "log", logPath, "logErr", logErr)
	backup(*dbPath)

	port := (*httpAddr)[strings.LastIndex(*httpAddr, ":")+1:]
	home := "http://127.0.0.1:" + port

	st := &state{}
	var win *application.WebviewWindow
	show := func() {
		if win == nil {
			return
		}
		win.Show()
		win.UnMinimise()
		win.Focus()
	}

	ctx, stop := context.WithCancel(context.Background())
	done := make(chan struct{})

	wapp := application.New(application.Options{
		Name:        name,
		Description: "RC 场馆的计时、场次和车队管理",
		Icon:        icon,
		Assets:      application.AssetOptions{Handler: st},
		Windows:     application.WindowsOptions{DisableQuitOnLastWindowClosed: true},
		Mac:         application.MacOptions{ApplicationShouldTerminateAfterLastWindowClosed: false},
		SingleInstance: &application.SingleInstanceOptions{
			UniqueID:               "com.bynhack.rc-venue",
			OnSecondInstanceLaunch: func(application.SecondInstanceData) { show() },
		},
		OnShutdown: func() {
			stop()
			select { // let the database close
			case <-done:
			case <-time.After(5 * time.Second):
			}
		},
	})

	win = wapp.Window.NewWithOptions(application.WebviewWindowOptions{
		Title:            name,
		Width:            1360,
		Height:           860,
		MinWidth:         480,
		MinHeight:        560,
		URL:              "/",
		Hidden:           *hidden,
		BackgroundColour: application.NewRGB(14, 18, 24),
	})
	// closing the window leaves the server running, in the tray
	win.RegisterHook(events.Common.WindowClosing, func(e *application.WindowEvent) {
		win.Hide()
		e.Cancel()
	})

	// the few addresses the pages ask the app itself for
	wrap := func(pages http.Handler) http.Handler {
		mux := http.NewServeMux()
		mux.HandleFunc("POST /api/desktop/open", func(w http.ResponseWriter, r *http.Request) {
			host, _, _ := net.SplitHostPort(r.RemoteAddr)
			b, _ := io.ReadAll(io.LimitReader(r.Body, 512))
			path := string(b)
			if ip := net.ParseIP(host); ip == nil || !ip.IsLoopback() || !strings.HasPrefix(path, "/screen/") {
				http.Error(w, "no", http.StatusForbidden)
				return
			}
			if err := wapp.Browser.OpenURL("http://localhost:" + port + path); err != nil {
				slog.Warn("open in browser", "err", err)
			}
			w.WriteHeader(http.StatusNoContent)
		})
		mux.Handle("/", pages)
		return mux
	}

	go func() {
		defer close(done)
		err := app.Run(ctx, app.Config{DB: *dbPath, HTTP: *httpAddr, MQTT: *mqttAddr, Tracks: *tracks,
			Sim: *simOn, SimAuto: *simOn, NoDiscover: *simOn, Wrap: wrap,
			Ready: func() { win.SetURL(home + "/ops?app") }})
		if err != nil && ctx.Err() == nil {
			slog.Error("server", "err", err)
			st.fail(why(err, *httpAddr, *mqttAddr))
			win.SetURL("/")
			show()
		}
	}()

	tray := wapp.SystemTray.New()
	tray.SetIcon(icon)
	tray.SetTooltip(name)
	menu := wapp.NewMenu()
	menu.Add("打开管理后台").OnClick(func(*application.Context) { show() })
	screens := menu.AddSubmenu("在浏览器里打开大屏")
	for t := 1; t <= *tracks; t++ {
		url := fmt.Sprintf("http://localhost:%s/screen/track/%d", port, t)
		screens.Add(fmt.Sprintf("赛道 %d", t)).OnClick(func(*application.Context) { wapp.Browser.OpenURL(url) })
	}
	menu.AddSeparator()
	if ip := lanAddr(); ip != "" {
		menu.Add("其他设备访问：http://" + ip + ":" + port).SetEnabled(false)
	}
	on, _ := wapp.Autostart.IsEnabled()
	menu.AddCheckbox("开机自动启动", on).OnClick(func(c *application.Context) {
		var err error
		if c.ClickedMenuItem().Checked() {
			err = wapp.Autostart.EnableWithOptions(application.AutostartOptions{Identifier: autoID, Arguments: []string{"-hidden"}})
		} else {
			err = wapp.Autostart.Disable()
		}
		if err != nil {
			slog.Warn("autostart", "err", err)
			wapp.Dialog.Error().SetTitle(name).SetMessage("没有改成：" + err.Error()).Show()
		}
	})
	menu.Add("打开数据文件夹").OnClick(func(*application.Context) { wapp.Browser.OpenFile(dataDir) })
	menu.AddSeparator()
	menu.Add("版本 " + version).SetEnabled(false)
	menu.Add("退出").OnClick(func(*application.Context) {
		q := wapp.Dialog.Question().SetTitle(name).SetMessage("退出后，车、驾驶台、拱门和大屏都会断开，计时也会停。\n只想收起窗口的话，关掉窗口就行。")
		q.AddButton("退出").OnClick(func() { wapp.Quit() })
		q.AddButton("取消").SetAsDefault()
		q.Show()
	})
	tray.SetMenu(menu)
	tray.OnClick(show)
	tray.OnDoubleClick(show)

	if err := wapp.Run(); err != nil {
		slog.Error("desktop", "err", err)
		os.Exit(1)
	}
}
