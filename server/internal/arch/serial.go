package arch

import (
	"bufio"
	"context"
	"errors"
	"io"
	"log/slog"
	"os"
	"strings"
	"syscall"
	"time"

	"go.bug.st/serial"
)

// ReadSerial reads the arch's USB serial port and calls line for each line,
// reopening the port whenever it goes away (unplugged, arch reset). Each
// (re)open starts a new boot: the server can't know whether the arch reset
// while it was away.
func ReadSerial(ctx context.Context, path string, src *Source, line func([]byte)) {
	for ctx.Err() == nil {
		// DTR and RTS low: on the ESP32's USB serial they drive reset and
		// boot mode, and raising them on open would reset the arch.
		port, err := open(path)
		if err != nil {
			slog.Warn("arch serial: open failed", "arch", src.ID, "path", path, "err", err)
			sleep(ctx, 2*time.Second)
			continue
		}
		slog.Info("arch serial: open", "arch", src.ID, "path", path)
		src.NewBoot("")
		stop := context.AfterFunc(ctx, func() { port.Close() })
		sc := bufio.NewScanner(port)
		for sc.Scan() {
			line(sc.Bytes())
		}
		stop()
		port.Close()
		slog.Warn("arch serial: closed", "arch", src.ID, "err", sc.Err())
		sleep(ctx, time.Second)
	}
}

// open opens the arch's port. A device without modem lines (a pseudo-terminal
// used for testing) can't take serial settings; it is read as a plain stream.
func open(path string) (io.ReadCloser, error) {
	port, err := serial.Open(path, &serial.Mode{
		BaudRate:          115200,
		InitialStatusBits: &serial.ModemOutputBits{DTR: false, RTS: false},
	})
	if err == nil {
		return port, nil
	}
	if errors.Is(err, syscall.ENOTTY) || strings.Contains(err.Error(), "inappropriate ioctl") {
		return os.OpenFile(path, os.O_RDONLY|syscall.O_NOCTTY, 0)
	}
	return nil, err
}

func sleep(ctx context.Context, d time.Duration) {
	select {
	case <-ctx.Done():
	case <-time.After(d):
	}
}
