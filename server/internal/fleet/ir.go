package fleet

// Every car's main board has its own IR lap transponder; the arch tells cars
// apart by the code it sends, 1-15 (4 bits in the frame, firmware/car/ir.c).
// Staff never see it: the server gives each car a code no other car has,
// when it is added and whenever it reports another one, and the pages show
// the car's name. Laps are matched back to the car by this code.

import (
	"errors"
	"log/slog"
	"time"
)

const maxIR = 15

// assignIR gives car id a code no other car has, keeping its own if it is free.
func (f *Fleet) assignIR(id string) (int, error) {
	f.irMu.Lock()
	defer f.irMu.Unlock()
	devs, err := f.st.Devices()
	if err != nil {
		return 0, err
	}
	used := map[int]bool{}
	cur := -1
	for _, d := range devs {
		if d.Kind != "car" {
			continue
		}
		if d.ID == id {
			cur = d.IR
		} else if d.IR > 0 {
			used[d.IR] = true
		}
	}
	if cur < 0 {
		return 0, errors.New("not a car on the fleet")
	}
	if cur >= 1 && cur <= maxIR && !used[cur] {
		return cur, nil
	}
	for n := 1; n <= maxIR; n++ {
		if !used[n] {
			if err := f.st.SetDeviceIR(id, n); err != nil {
				return 0, err
			}
			slog.Info("lap transponder code", "car", id, "code", n)
			return n, nil
		}
	}
	return 0, errors.New("all 15 lap transponder codes are taken: remove a car first")
}

// checkIR makes a car send its assigned code (called on each state report).
func (f *Fleet) checkIR(id string, reported int) {
	ir, err := f.assignIR(id)
	if err != nil || reported == ir {
		return
	}
	f.mu.Lock()
	last := f.irPushed[id]
	if time.Since(last) < 10*time.Second {
		f.mu.Unlock()
		return
	}
	if f.irPushed == nil {
		f.irPushed = map[string]time.Time{}
	}
	f.irPushed[id] = time.Now()
	f.mu.Unlock()
	if _, err := f.send(id, map[string]any{"cmd": "set", "car": ir}, nil); err == nil {
		slog.Info("set lap transponder code", "car", id, "from", reported, "to", ir)
	}
}

// IRNames maps lap transponder codes to car names, for the timing pages.
func (f *Fleet) IRNames() map[int]string {
	out := map[int]string{}
	devs, err := f.st.Devices()
	if err != nil {
		return out
	}
	for _, d := range devs {
		if d.Kind == "car" && d.IR > 0 {
			name := d.Name
			if name == "" {
				name = d.ID
			}
			out[d.IR] = name
		}
	}
	return out
}
