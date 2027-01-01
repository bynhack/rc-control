# Desktop app (Windows)

The venue server as an app for the venue's Windows computer: double-click, and the server, its database and the MQTT broker run inside it. The window shows the same pages a browser would (`/ops`, `/fleet`...); TVs, phones and other computers still open them in a browser, at the address the tray menu shows.

- Closing the window leaves the server running; the tray icon brings it back. **退出** in the tray menu stops it.
- The tray menu also opens a track's big screen in the computer's browser, turns **开机自动启动** on and off (it then starts in the tray, with `-hidden`), and opens the data folder.
- A second copy does not start: it shows the first one's window.
- Data is in `%AppData%\rc-control`: `venue.db`, `server.log`, `firmware\`, and `backups\`. The first run of a new version copies the database to `backups\` (the newest five are kept). The installer and uninstaller never touch this folder.
- **Portable folder**: when a `data` folder sits beside `rcvenue.exe`, the data lives there instead. Copy the folder to the venue's computer (not under Program Files: it must be writable) and open `rcvenue.exe`.
- USB provisioning works in the window: the server reads the USB port itself.

Built on [Wails v3](https://v3.wails.io): Go and the system's WebView2 (part of Windows 11 and of an updated Windows 10). It is its own Go module because Wails needs Go 1.26, and the server stays on 1.25; it reaches the server's `internal` packages because its module path is under the server's.

## Build

From a Mac or Linux:

```sh
go install github.com/wailsapp/wails/v3/cmd/wails3@v3.2.0   # once: embeds the icon and manifest
brew install makensis                                        # once: builds the installer
./build.sh 1.0.0
```

This writes `bin/rcvenue.exe` (the app alone, runs from anywhere) and `bin/RC-Venue-Setup-1.0.0.exe` (the installer).

The installer asks for administrator once. It installs to `C:\Program Files\RC Venue`, adds Start menu and desktop shortcuts, and opens the Windows firewall for the app, so cars, P4s and arches can reach it over WiFi. Installing over an older version stops the running app first.

Nothing is signed. Windows SmartScreen will say "Windows 已保护你的电脑" the first time the installer runs: **更多信息 → 仍要运行**.

## Run it here

```sh
GOTOOLCHAIN=go1.26.11 go run . -sim -http :8090 -mqtt :1893 -db /tmp/rc-demo/venue.db
```

`-sim` is a demo: simulated arches and cars, and the server does not answer devices looking for one. Without it, a copy started beside the venue's real server draws the venue's P4s to itself when the real one is down, and they then have to be added again.

## Not done

- Updates are by installing the new installer over the old one; the app does not look for them.
- Only the windows/amd64 build has an installer.
