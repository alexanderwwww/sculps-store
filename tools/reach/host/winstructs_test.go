package main

import (
	"testing"
	"unsafe"
)

// Documented x64 layouts (winuser.h / wingdi.h / wincon.h). The exe is amd64 only.
func TestWin32Layouts(t *testing.T) {
	if unsafe.Sizeof(uintptr(0)) != 8 {
		t.Skip("layouts are checked for amd64")
	}
	var m inputMouse
	var k inputKeybd
	checks := []struct {
		name      string
		got, want uintptr
	}{
		{"sizeof(INPUT) mouse", unsafe.Sizeof(m), 40},
		{"sizeof(INPUT) keyboard", unsafe.Sizeof(k), 40},
		{"INPUT.mi offset", unsafe.Offsetof(m.Mi), 8},
		{"INPUT.ki offset", unsafe.Offsetof(k.Ki), 8},
		{"sizeof(MOUSEINPUT)", unsafe.Sizeof(m.Mi), 32},
		{"MOUSEINPUT.mouseData", unsafe.Offsetof(m.Mi.MouseData), 8},
		{"MOUSEINPUT.dwFlags", unsafe.Offsetof(m.Mi.DwFlags), 12},
		{"MOUSEINPUT.time", unsafe.Offsetof(m.Mi.Time), 16},
		{"MOUSEINPUT.dwExtraInfo", unsafe.Offsetof(m.Mi.DwExtraInfo), 24},
		{"sizeof(KEYBDINPUT)", unsafe.Sizeof(k.Ki), 24},
		{"KEYBDINPUT.wScan", unsafe.Offsetof(k.Ki.WScan), 2},
		{"KEYBDINPUT.dwFlags", unsafe.Offsetof(k.Ki.DwFlags), 4},
		{"KEYBDINPUT.time", unsafe.Offsetof(k.Ki.Time), 8},
		{"KEYBDINPUT.dwExtraInfo", unsafe.Offsetof(k.Ki.DwExtraInfo), 16},
		{"sizeof(BITMAPINFOHEADER)", unsafe.Sizeof(bitmapInfoHeader{}), 40},
		{"sizeof(BITMAPINFO)", unsafe.Sizeof(bitmapInfo{}), 44},
		{"sizeof(CURSORINFO)", unsafe.Sizeof(cursorInfo{}), 24},
		{"CURSORINFO.hCursor", unsafe.Offsetof(cursorInfo{}.HCursor), 8},
		{"CURSORINFO.ptScreenPos", unsafe.Offsetof(cursorInfo{}.X), 16},
		{"sizeof(ICONINFO)", unsafe.Sizeof(iconInfo{}), 32},
		{"ICONINFO.hbmMask", unsafe.Offsetof(iconInfo{}.HbmMask), 16},
		{"sizeof(CONSOLE_FONT_INFOEX)", unsafe.Sizeof(consoleFontInfoEx{}), 84},
		{"CONSOLE_FONT_INFOEX.FaceName", unsafe.Offsetof(consoleFontInfoEx{}.FaceName), 20},
	}
	for _, c := range checks {
		if c.got != c.want {
			t.Errorf("%s = %d, want %d", c.name, c.got, c.want)
		}
	}
}

// fake input that records calls, to test the modifier/button bookkeeping.
type rec struct{ log []string }

func (r *rec) Move(x, y float64) { r.log = append(r.log, "move") }
func (r *rec) Button(b int, d bool) {
	r.log = append(r.log, map[bool]string{true: "bdown", false: "bup"}[d])
}
func (r *rec) Wheel(dx, dy int) { r.log = append(r.log, "wheel") }
func (r *rec) Key(vk uint16, d bool) {
	r.log = append(r.log, map[bool]string{true: "+", false: "-"}[d]+string(rune(vk)))
}
func (r *rec) Text(s string) { r.log = append(r.log, "txt:"+s) }

func TestPlayerNeverLeavesKeysStuck(t *testing.T) {
	r := &rec{}
	p := &player{in: r}
	p.play(ev{T: "k", VK: 'C', D: true, M: modCtrl})
	p.play(ev{T: "k", VK: 'C', D: false, M: modCtrl})
	p.play(ev{T: "b", B: 0, D: true, M: modShift})
	p.releaseAll()
	got := ""
	for _, s := range r.log {
		got += s + " "
	}
	want := "+\x11 +C -C -\x11 +\x10 move bdown -\x10 bup "
	if got != want {
		t.Fatalf("got %q\nwant %q", got, want)
	}
}
