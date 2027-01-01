package fleet

import "testing"

func TestUID(t *testing.T) {
	// python3: list(hashlib.md5(b'-DMY_BINDING_PHRASE="rc-venue-station-1"').digest()[:6])
	if got, want := UID("rc-venue-station-1"), []int{80, 136, 253, 250, 149, 99}; !sameUID(got, want) {
		t.Errorf("phrase: got %v, want %v", got, want)
	}
	if got, want := UID("160, 104,198,254,63,64"), []int{160, 104, 198, 254, 63, 64}; !sameUID(got, want) {
		t.Errorf("raw: got %v, want %v", got, want)
	}
	if UID("1,2,3,4,5,999") != nil || UID("") != nil {
		t.Error("bad UID accepted")
	}
}

func TestTopics(t *testing.T) {
	id := "8c459805a694"
	for _, c := range []struct {
		pub   bool
		topic string
		ok    bool
	}{
		{true, "rc/dev/" + id + "/state", true},
		{true, "rc/dev/" + id + "/cmd", false},     // only the server sends commands
		{true, "rc/dev/aaaaaaaaaaaa/state", false}, // not another device's topics
		{true, "rc/arch/t1/pass", false},
		{true, "rc/arch/" + id + "/pass", true}, // an arch's own crossings
		{false, "rc/dev/" + id + "/cmd", true},
		{false, "rc/dev/aaaaaaaaaaaa/cmd", false},
		{false, "rc/dev/+/cmd", false},
		{false, "rc/track/1/live", true},
		{false, "rc/dev/" + id + "/info", true},
		{true, "rc/dev/" + id + "/info", false}, // the server's
		{true, "rc/dev/" + id + "/req", true},
	} {
		f := MaySubscribe
		if c.pub {
			f = MayPublish
		}
		if f(id, c.topic) != c.ok {
			t.Errorf("pub=%v %s: want %v", c.pub, c.topic, c.ok)
		}
	}
}

func TestNormID(t *testing.T) {
	if id, err := NormID("8C:45:98:05:A6:94"); err != nil || id != "8c459805a694" {
		t.Errorf("got %q %v", id, err)
	}
	if _, err := NormID("8c4598"); err == nil {
		t.Error("short id accepted")
	}
}
