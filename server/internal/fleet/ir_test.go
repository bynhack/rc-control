package fleet

import (
	"path/filepath"
	"testing"

	"github.com/bynhack/rc-control/server/internal/store"
)

func TestAssignIR(t *testing.T) {
	st, err := store.Open(filepath.Join(t.TempDir(), "v.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer st.Close()
	f := New(st, func(string, []byte) error { return nil })
	for _, id := range []string{"aaaaaaaaaaa1", "aaaaaaaaaaa2"} {
		if _, err := f.Provision(id, "car", ""); err != nil {
			t.Fatal(err)
		}
	}
	a, _ := st.Device("aaaaaaaaaaa1")
	b, _ := st.Device("aaaaaaaaaaa2")
	if a.IR != 1 || b.IR != 2 {
		t.Fatalf("codes %d %d, want 1 2", a.IR, b.IR)
	}
	// two cars on the same code (as before codes were the server's): the one checked keeps it only if free
	st.SetDeviceIR("aaaaaaaaaaa2", 1)
	if n, _ := f.assignIR("aaaaaaaaaaa2"); n != 2 {
		t.Fatalf("got %d, want 2", n)
	}
	// a P4 gets none
	f.Provision("bbbbbbbbbbbb", "wheel", "")
	if d, _ := st.Device("bbbbbbbbbbbb"); d.IR != 0 {
		t.Fatalf("P4 got code %d", d.IR)
	}
}
