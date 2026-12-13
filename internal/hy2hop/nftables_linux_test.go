//go:build hy2integration

package hy2hop

import (
	"strings"
	"testing"
)

// Run only in a disposable network namespace. Never replace an existing table.
func TestNFTLifecycle(t *testing.T) {
	ctx := t.Context()
	m := NewManager()
	if out, err := m.listTable(ctx); err == nil || !strings.Contains(out, missingTable) {
		t.Fatalf("expected an empty test namespace, got %q (%v)", out, err)
	}

	makeForward := func(address string, port int, ports string) Forward {
		t.Helper()
		f, managed, err := FromStreamSettings(address, port, managedStream(ports))
		if err != nil || !managed {
			t.Fatalf("invalid fixture: managed=%v err=%v", managed, err)
		}
		if err := CheckAvailability(ctx, f); err != nil {
			t.Fatal(err)
		}
		return f
	}
	v4 := makeForward("192.0.2.1", 443, "20000-20002")
	v6 := makeForward("2001:db8::1", 8443, "21000-21002")
	apply := func(forwards ...Forward) string {
		t.Helper()
		if err := m.Reconcile(ctx, forwards); err != nil {
			t.Fatal(err)
		}
		live, err := m.listTable(ctx)
		if err != nil || ownedTableHandle(live) == 0 {
			t.Fatalf("cannot read managed table: %q (%v)", live, err)
		}
		return live
	}

	live := apply(v4, v6)
	if !strings.Contains(live, "20000-20002") || !strings.Contains(live, "21000-21002") {
		t.Fatalf("missing ranges: %s", live)
	}
	if apply(v4, v6) != live {
		t.Fatal("unchanged rules were rewritten")
	}
	if live = apply(v6); strings.Contains(live, "20000-20002") || !strings.Contains(live, "21000-21002") {
		t.Fatalf("unexpected ranges after edit: %s", live)
	}
	if err := m.Reconcile(ctx, nil); err != nil {
		t.Fatal(err)
	}
	if out, err := m.listTable(ctx); err == nil || !strings.Contains(out, missingTable) {
		t.Fatalf("managed table still present: %q (%v)", out, err)
	}
}
