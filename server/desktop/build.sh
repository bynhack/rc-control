#!/bin/sh
# Builds the Windows app and its installer, from a Mac or Linux:
#   ./build.sh 1.0.0
# Needs Go 1.26 (fetched by the go command itself), the wails3 tool for the
# icon and manifest (go install github.com/wailsapp/wails/v3/cmd/wails3@v3.2.0)
# and, for the installer, makensis (brew install makensis).
set -eu
cd "$(dirname "$0")"
V="${1:?version, like 1.0.0}"
case "$V" in *[!0-9.]*|*.*.*.*) echo "version must be like 1.0.0" >&2; exit 1 ;; esac
export GOTOOLCHAIN="${GOTOOLCHAIN:-go1.26.11}"
WAILS3="${WAILS3:-$(go env GOPATH)/bin/wails3}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p bin

sed "s/{{VERSION}}/$V/g" build/windows/info.json > "$TMP/info.json"
sed "s/{{VERSION}}/$V/g" build/windows/rcvenue.exe.manifest > "$TMP/app.manifest"
"$WAILS3" generate syso -arch amd64 -icon build/icon.ico -manifest "$TMP/app.manifest" -info "$TMP/info.json" \
	-out rsrc_windows_amd64.syso >/dev/null

GOOS=windows GOARCH=amd64 CGO_ENABLED=0 go build -trimpath \
	-ldflags "-s -w -H windowsgui -X main.version=$V" -o bin/rcvenue.exe .
echo "bin/rcvenue.exe"

if command -v makensis >/dev/null; then
	cd build/windows
	# a UTF-8 locale, or makensis rejects the Chinese text in the script
	LC_ALL=en_US.UTF-8 makensis -V2 -DVERSION="$V" -DEXE=../../bin/rcvenue.exe \
		-DOUT="../../bin/RC-Venue-Setup-$V.exe" installer.nsi
	echo "bin/RC-Venue-Setup-$V.exe"
else
	echo "no makensis: installer not built" >&2
fi
