# Venue server

The venue server runs lap timing, sessions, the big screens and the fleet (cars and driver stations). It covers phase 1 and the car part of phase 3 of [docs/platform-plan.md](../docs/platform-plan.md).

It is a single Go binary with the MQTT broker, the SQLite database and the web pages built in, so the Mac needs nothing else installed. It needs no internet.

## Run it

```bash
cd server
go run ./cmd/rcserver -sim -sim-auto          # two simulated arches, back-to-back practice sessions
```

Then open:

- Operations: http://localhost:8080/ops
- Fleet: http://localhost:8080/fleet
- USB provisioning: http://localhost:8080/provision
- Big screens: http://localhost:8080/screen/track/1 and `/screen/track/2`

An arch joins over WiFi: set it up once on `/provision`, then pick its track on `/fleet/stations`. No flag is needed. To read one over USB instead (one per track; not an arch that is also on WiFi, or every crossing is saved twice):

```bash
go run ./cmd/rcserver -arch t1=1:/dev/cu.usbmodem1101 -arch t2=2:/dev/cu.usbmodem1201
```

| Flag | Default | |
|---|---|---|
| `-db` | `~/Library/Application Support/rc-control/venue.db` | The database. It stays outside the repository. |
| `-http` | `:8080` | Big screens and operations, on the venue network. |
| `-mqtt` | `:1883` | The built-in broker, on the venue network. Devices log in with their own id and password (see below); clients on the Mac itself need no login. |
| `-tracks` | `2` | Number of tracks. |
| `-arch id=track[:port]` | | An arch on a track. With a port, the server reads the arch's USB serial. Without one, the arch sends over MQTT on `rc/arch/{id}/line` (its own output lines) or `rc/arch/{id}/pass`. |
| `-sim` | off | One simulated arch per track, cars 1–4 and 5–8. |
| `-sim-miss` | `0` | Chance that the simulated arch misses a crossing. |
| `-sim-auto` | off | Runs 3-minute practice sessions back to back. |

The Go version is pinned to 1.25. If your Go is newer and wants to download a different toolchain, set `GOTOOLCHAIN=local`.

## The big screen

`/screen/track/{id}` is drawn on a fixed 1920 × 1080 stage and scaled to fit, so it looks the same on any 16:9 TV. It works like a race broadcast:

- **Before the start:** the starting grid.
- **During a session:**
  - The timing tower. Rows slide when positions change.
  - Each car's last eight laps as bars.
  - The interval to the car ahead.
  - A track-position strip: each car's dot moves according to the time since its last crossing and its last lap time. It is an estimate, not a measurement.
  - A fastest-lap card, and a banner for a new fastest lap and for the race winner.
- **After a session:** a podium, and the day's best laps.

Colours follow motor-racing convention: purple for the session's fastest lap, green for a driver's personal best, yellow for the leader.

The numbers use Barlow Condensed: SemiBold Italic and ExtraBold Italic, Latin subset, from Google Fonts. The fonts are built into the binary, so TVs and TV sticks show the same letterforms without internet access. Their licence is `internal/web/static/fonts/OFL.txt` (SIL Open Font License 1.1). Chinese text uses the system's own font.

## How timing works

- **Lap times come from the arch's own clock.** A lap is the difference between two crossings' `t_ms` within one arch boot, so network delay never changes a lap time. Wall time (the arch clock plus the smallest arrival delay seen) is used only for the session clock, ordering and race gaps.
- **Every crossing is saved, and nothing is ever deleted.** Laps and results are rebuilt from the crossings. When the server restarts during a session, the session carries on. If the arch's clock continues from the last saved crossing, no lap is lost.
- **Laps are counted per session, not by the arch.** The arch's `start`, `lap` and `too_soon` lines are all treated as crossings. The first crossing after the green flag is lap 0. Crossings closer together than the track's minimum lap (2 s) don't count.
- **Session kinds:**
  - Practice and qualifying rank by best lap.
  - Race ranks by laps, then by who completed that lap first.
  - After the checkered flag (time up, a race's lap target, or by hand), each car finishes on its next crossing. The session ends when every car has finished, or when a grace period runs out: three of the slowest best laps, kept between 20 s and 2 min.
- **An arch reset** starts its clock again. That car's next crossing restarts its timing, and no lap is counted across the reset.

## The fleet

The staff pages share a side bar (a bottom bar on a phone): `/ops` (场次), `/fleet` (车辆), `/fleet/stations` (驾驶台和拱门), `/fleet/discover` (发现设备, devices asking to join, with a count) and `/provision` (USB 布建). The frame, dialogs and live updating are in `internal/web/static/ui.js`, the styles in `admin.css`; `UI.zh` there puts the API's English errors into Chinese, so a new error message needs a line in `UI.ERR`.

- **Cars**: a row each, the online ones first, with what needs attention (low battery, weak or no link, wrong station, no gyro); 需要处理 lists only those. Click a row for the car's details, pairing, speed limit, rename, restart and delete. A car is identified by its name and id. Battery (volts and the car's own percentage, the same the P4 shows), ELRS link, venue WiFi, which station the receiver is paired to, the car's laps in its track's current session, live throttle / steering / yaw / IMU / CRSF frames, the speed limit, and the last command. A car has no number to set: the code its IR lap transponder sends (1–15, how the arch tells cars apart) is given by the server when the car is added, kept unique, and set on the car again if it reports another one (`internal/fleet/ir.go`). The ops page picks cars by name.
- **Arches** are on the stations page: name, track, WiFi, crossings since boot, and how many are waiting to be sent. A new arch gets the first track without one. Crossings come on `rc/arch/{id}/pass` (QoS 1) with `boot_id`, `seq` and `sent_ms`; the arch repeats one until it is acknowledged, and the server drops repeats, also across its own restart (`internal/fleet/arches.go`, `internal/arch`).
- **Commands** are answered at once by the device; one with no answer in 10 s is marked failed (it was lost while the device reconnected), so it can be sent again.
- **Stations**: a name, a track, and the binding phrase of the station's ELRS transmitter. Give every station a different phrase. The server turns it into the ELRS UID the same way ELRS does: the first 6 bytes of `MD5("-DMY_BINDING_PHRASE=\"<phrase>\"")`. Six comma-separated numbers are taken as the UID itself.
- **Pairing**: pick a station for a car and press 配对. The car joins its receiver's own WiFi and writes the station's UID there (firmware/car/README.md). If the car is still linked to a station whose P4 is online, that P4 first tells the receiver to start its WiFi (ELRS "Enable Rx WiFi"), so the car needs no power cycle: about 25 s. Otherwise the receiver opens its WiFi by itself about 60 s after it lost its link, as long as it has not been linked since it powered up: about 70 s.
- **Changing a station's phrase**: edit it and save. If the station has a P4 online, the page offers to write the new phrase into its transmitter at once. A car whose receiver still holds another UID than its assigned station's is marked 要重新配对 in the cars table: open it and press 配对 to move it (power it up again first if it has no link).
- **Writing the transmitter (写入发射端)**: a station's card shows the way from its P4 through the transmitter to the car, and whether its P4's ELRS module holds the station's UID. 写入发射端 makes the P4 start the module's WiFi ("Enable WiFi"), join it, write the UID into `/options.json` and restart the module, then open its WiFi again and check the UID it now uses (about 30 s; the P4 is off the venue WiFi meanwhile). A car still bound to the module's old UID is moved to the new one first, through the old link, so it is not stranded. The P4's engine must be off.

### Joining without USB (P4, and cars that already have the WiFi)

A car has no screen, so its first setup is over USB (below). After that, a car that loses its login (deleted on `/fleet`) asks to join the same way as a P4 and appears under 发现; press 添加.

#### A new P4

1. On the P4's screen: ⚙ → 状态信息 → WiFi 设置, pick the venue WiFi and type its password.
2. The P4 finds the server by itself: it broadcasts `rc-venue?` to UDP port 41883 and the server answers with its web and broker ports (`internal/discover`). Then it asks to join (`POST /api/enroll`) every 3 s, and its screen shows a 4-digit code.
3. It appears on `/fleet/discover` with the same code. Check that the codes match and press 添加. The P4's next request gets its broker login, and it comes online as a driver station.

The code ties the request to the P4 in front of you: each request carries a random number made at boot, and the code is derived from it, so another device using the same id shows a different code. If the network blocks broadcast (or the Mac's firewall drops UDP 41883), type the Mac's IP on the P4 under WiFi 设置 → 服务器地址. If the broker refuses the P4's login (it was deleted on `/fleet`), the P4 drops the login and asks to join again; if the broker goes away for 30 s, it looks for the server again, in case the Mac's address changed.

### Provisioning over USB

A car (it has no screen), or a P4 if you prefer, is set up once over USB, at `/provision`:

1. Open it **on the server's own computer** (in the desktop app, or any browser at `http://localhost:8080/provision`). The server reads and writes the USB port itself (`internal/web/serial.go`), and only for pages opened on that computer.
2. Plug the device in and press 连接设备: a car's own USB port, or a P4's USB TO UART port. The page reads the device's id (its MAC) and kind.
3. Fill in the venue WiFi and pick the Mac's address. The server makes the car a new broker password, and the page writes everything into the car over USB. The WiFi password passes through the server on its way to the USB port and is not kept.

The device then restarts, joins the WiFi and appears on `/fleet`. A P4 becomes a driver station: it takes the first station that has no P4 yet, or gets a new one. Its row shows whether it is online, the car it has selected, whether a wheel base is attached, and its ELRS module and link. Provisioning a car again gives it a new password; deleting it on `/fleet` locks it out.

### Updating a car's or a P4's firmware over WiFi

On `/fleet`, open a car, then ⋯ → 升级固件. Pick an image uploaded before, or upload `firmware/car/build*/car.bin`. For a P4, its station's card on `/fleet/stations`, ⋯ → 升级 P4 固件, with `firmware/wheel-controller/build*/wheel-controller.bin`. The images are kept in a `firmware` folder beside the database, named by their SHA-256.

- The server reads the board (`RCCAR-HW:` tag), version and build id from the image, and offers a car only images for its own board. The car checks the same tag again in what it downloads.
- It refuses while the car's track has a session running, and the car itself refuses unless it is standing still with enough battery.
- The car downloads from `GET /fw/{sha}.bin`, checks the SHA-256, writes the image to its other app partition and restarts (about 30 s). The update counts as done when the car says hello with the image's build id. A new image that can't reach the server within 90 s rolls back, and the page says so.
- A P4 works the same way, in about 1.5 minutes: its hello has `"ota_enc":"zlib"`, so it gets the image compressed (`/fw/<sha256>.bin.z`, `"enc":"zlib"` in the command), with the size and SHA-256 of the image itself. Its board tag is `p4-io28` or `p4-io2`, by the pins its ELRS module is on; it is refused while the P4's engine is on or the car listening to it is in a running session.
- A car or a P4 needs firmware with this feature flashed over USB once. Images are not signed yet (docs/platform-plan.md section 5), and arches don't update this way yet.

### Moving a car to another WiFi

On `/fleet`, open a car, then ⋯ → 更换 WiFi. The car scans and the dialog lists the networks it hears (signal, locked or open, the one it is on); pick one and type its password, or use 其他网络… for a hidden one. The car tries the new WiFi for 90 s and keeps it only once it has reached this server there; otherwise (a mistyped password, or the server isn't on that network) it returns to the WiFi it had and the page says so. The server passes the password on and does not store or log it. When replacing the router, send the new WiFi to every car while the old one is still up.

### Device topics

| Topic | | |
|---|---|---|
| `rc/dev/{id}/hello` | device → | On connect: kind, firmware, reset reason |
| `rc/dev/{id}/state` | device → | Every second: battery, link, car number, limit, receiver UID |
| `rc/dev/{id}/event` | device → | Command progress: `{ack, ok, done, msg}` |
| `rc/dev/{id}/scan` | car → | The WiFi networks it hears, after `cmd: scan` |
| `rc/dev/{id}/cmd` | → device | `{id, cmd: set \| pair \| reboot, ...}`; a P4 also takes `tx_uid` (write its module) and `rx_wifi` (start the linked receiver's WiFi) |
| `rc/dev/{id}/info` | → P4 | Its station (name, phrase, whether the module holds it, a write in progress), the paired car and the car's laps; on change, at least every 10 s. While the car's session counts down to the green flag it carries `race.go_in_ms` and comes every second: the P4 shows the start lights and holds the throttle until then |
| `rc/dev/{id}/req` | P4 → | `{phrase}` typed on the P4's screen: the server saves it and writes the module as from the page |

A device may publish only under `rc/dev/{its id}/` (not `cmd`) and subscribe only to its own `cmd` and to `rc/track/...`.

## API

| | |
|---|---|
| `GET /api/tracks` | Tracks and arches |
| `GET /api/tracks/{id}/live` | The track's snapshot: session, standings, recent laps, today's best |
| `GET /api/tracks/{id}/stream` | The same snapshot on every change: over a WebSocket (what the pages use), or as server-sent events to a plain GET |
| `GET /api/tracks/{id}/passes?limit=` | Raw crossings, newest first |
| `POST /api/tracks/{id}/sessions` | `{kind, name, duration_s, laps, open, entries:[{car, driver}], start}` |
| `GET /api/sessions?track=&limit=` | Sessions, newest first |
| `GET /api/sessions/{id}` | A session and its standings, rebuilt from the crossings |
| `POST /api/sessions/{id}/{start\|hold\|checker\|finish\|abort}` | Flags. A session made with `countdown_s` (0 to 30) answers `start` with the start lights: state `countdown`, the green flag at `green_ms`. `hold` stops the lights and the session waits for a new `start` |
| `GET /api/fleet` | Devices, stations and pairing |
| `GET /api/fleet/stream` | The same on every change, over a WebSocket or as server-sent events |
| `GET /api/firmware`, `POST /api/firmware`, `DELETE /api/firmware/{sha}` | Uploaded firmware images (cars, P4s); upload with the `.bin` as the body |
| `POST /api/devices/{id}/ota` | Update a car over WiFi: `{sha}` |
| `GET /fw/{sha}.bin`, `.bin.z` | The image, for the device; `.z` is the zlib-compressed one |
| `POST /api/devices/{id}/wifi` | Move a car to another WiFi: `{ssid, pass}` |
| `POST /api/devices/{id}/scan`, `GET /api/devices/{id}/scan` | Ask a car which WiFi networks it hears; its last answer `{age_ms, scan: {aps: [{ssid, rssi, lock}], cur}}` |
| `GET /api/net` | The server's addresses and the broker port, for provisioning |
| `GET /api/serial/ports` | The server's USB serial ports, ours first; only from the server's own computer |
| `GET /api/serial/open?port=` | WebSocket onto that port, for provisioning; only from the server's own computer |
| `POST /api/devices` | `{id, kind, name}`: provision; returns the broker login |
| `POST /api/enroll` | `{id, kind: wheel \| car, fw, nonce, car}`: a device asks to join, and polls; `{state: pending, code}` or `{state: ok, user, key, mqtt}` |
| `POST /api/enroll/{id}/accept`, `DELETE /api/enroll/{id}` | Let a waiting P4 in, or drop its request |
| `PATCH /api/devices/{id}` | `{name, car, limit}` |
| `DELETE /api/devices/{id}` | |
| `POST /api/devices/{id}/pair` | `{station}` |
| `POST /api/devices/{id}/reboot` | |
| `POST /api/stations`, `PUT /api/stations/{id}`, `DELETE /api/stations/{id}` | `{name, track, phrase}` |
| `POST /api/stations/{id}/write_tx` | Write the station's UID into its P4's ELRS module |

There are no logins yet: phase 6 adds staff accounts. Until then, keep the server on the venue's own network.

## Tests

```bash
go test ./...
```

- `internal/timing`: the lap engine (laps, minimum lap, time limit, race lap target, checkered flag, arch reset).
- `internal/arch`: reading the arch's lines, the clock offset, reconnects.
- `internal/sim`: 2 tracks × 4 cars × 30 laps through the line reader and the lap engine, compared with the simulator's own lap times, with and without missed crossings.
- `internal/venue`: a session survives a server restart with the same standings, the time limit ends it, and it can be rebuilt from its crossings.

## Layout

```
cmd/rcserver/      main: the flags
internal/app/      the server as one call: broker, serial, simulator, web
desktop/           the Windows app around it (its own module and README)
internal/timing/   the lap engine (pure, no I/O)
internal/arch/     arch lines -> crossings; USB serial reader
internal/sim/      simulated arch
internal/store/    SQLite
internal/venue/    tracks, sessions, listeners
internal/broker/   built-in MQTT broker
internal/web/      API, server-sent events, pages (static/, built into the binary)
```
