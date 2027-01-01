package fleet

// A finish-line arch on the venue network: it sends its crossings to
// rc/arch/{id}/pass, and the server counts them on the track it is put on.

import (
	"errors"
	"log/slog"
)

// SetArchTrack gives the fleet a way to put an arch on a track (0: off every
// track), and puts every known arch on its own.
func (f *Fleet) SetArchTrack(fn func(id string, track int)) error {
	f.archTrk = fn
	devs, err := f.st.Devices()
	if err != nil {
		return err
	}
	for _, d := range devs {
		if d.Kind == "arch" && d.Track > 0 {
			fn(d.ID, d.Track)
			slog.Info("arch", "id", d.ID, "name", d.Name, "track", d.Track)
		}
	}
	return nil
}

// placeArch gives a newly added arch the first track without one, or the
// first track. One added again keeps its track.
func (f *Fleet) placeArch(id string) error {
	devs, err := f.st.Devices()
	if err != nil {
		return err
	}
	used, track := map[int]bool{}, 0
	for _, d := range devs {
		if d.Kind != "arch" {
			continue
		}
		if d.ID == id {
			track = d.Track
		} else {
			used[d.Track] = true
		}
	}
	if track == 0 {
		ts, err := f.st.Tracks()
		if err != nil {
			return err
		}
		if len(ts) == 0 {
			return errors.New("no track for the arch")
		}
		track = ts[0].ID
		for _, t := range ts {
			if !used[t.ID] {
				track = t.ID
				break
			}
		}
	}
	return f.SetTrack(id, track)
}

// SetTrack moves an arch to a track.
func (f *Fleet) SetTrack(id string, track int) error {
	d, err := f.st.Device(id)
	if err != nil {
		return err
	}
	if d.Kind != "arch" {
		return errors.New("only an arch is put on a track")
	}
	ts, err := f.st.Tracks()
	if err != nil {
		return err
	}
	ok := false
	for _, t := range ts {
		ok = ok || t.ID == track
	}
	if !ok {
		return errors.New("no such track")
	}
	if err := f.st.SetDeviceTrack(id, track); err != nil {
		return err
	}
	if f.archTrk != nil {
		f.archTrk(id, track)
	}
	f.Touch()
	return nil
}

// Delete removes a device: its login stops working, and an arch leaves its
// track.
func (f *Fleet) Delete(id string) error {
	if err := f.st.DeleteDevice(id); err != nil {
		return err
	}
	if f.archTrk != nil {
		f.archTrk(id, 0)
	}
	f.Touch()
	return nil
}
