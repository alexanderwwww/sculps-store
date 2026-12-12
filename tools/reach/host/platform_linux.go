//go:build linux

package main

// Linux host: X11 GetImage for capture and XTEST for input, in pure Go (no cgo).
// It exists so the whole reach flow can be driven end to end under Xvfb in the
// build container; the product is the Windows exe.

import (
	"errors"
	"fmt"
	"math"
	"sync"

	"github.com/jezek/xgb"
	"github.com/jezek/xgb/xproto"
	"github.com/jezek/xgb/xtest"
)

type x11 struct {
	mu     sync.Mutex
	c      *xgb.Conn
	root   xproto.Window
	w, h   int
	codes  map[uint32]xproto.Keycode // keysym -> keycode
	shift  map[uint32]bool           // keysym needs Shift on that keycode
	shiftK xproto.Keycode
	out    []byte
}

func newPlatform() (*platform, error) {
	c, err := xgb.NewConn()
	if err != nil {
		return nil, err
	}
	if err := xtest.Init(c); err != nil {
		return nil, fmt.Errorf("XTEST: %w", err)
	}
	scr := xproto.Setup(c).DefaultScreen(c)
	x := &x11{c: c, root: scr.Root, w: int(scr.WidthInPixels), h: int(scr.HeightInPixels)}
	if err := x.loadKeymap(); err != nil {
		return nil, err
	}
	return &platform{Screen: x, Input: x, UI: &plainUI{}}, nil
}

func (x *x11) loadKeymap() error {
	setup := xproto.Setup(x.c)
	min, max := setup.MinKeycode, setup.MaxKeycode
	r, err := xproto.GetKeyboardMapping(x.c, min, byte(max-min+1)).Reply()
	if err != nil {
		return err
	}
	x.codes, x.shift = map[uint32]xproto.Keycode{}, map[uint32]bool{}
	per := int(r.KeysymsPerKeycode)
	for i := 0; i < int(max-min+1); i++ {
		for col := 0; col < per && col < 2; col++ {
			ks := uint32(r.Keysyms[i*per+col])
			if ks == 0 {
				continue
			}
			if _, ok := x.codes[ks]; !ok {
				x.codes[ks] = xproto.Keycode(int(min) + i)
				x.shift[ks] = col == 1
			}
		}
	}
	x.shiftK = x.codes[0xffe1]
	return nil
}

func (x *x11) Capture() ([]byte, int, int, error) {
	x.mu.Lock()
	defer x.mu.Unlock()
	r, err := xproto.GetImage(x.c, xproto.ImageFormatZPixmap, xproto.Drawable(x.root), 0, 0, uint16(x.w), uint16(x.h), 0xffffffff).Reply()
	if err != nil {
		return nil, 0, 0, err
	}
	if len(r.Data) < x.w*x.h*4 {
		return nil, 0, 0, errors.New("short image (need a 24/32-bit screen)")
	}
	if len(x.out) != x.w*x.h*4 {
		x.out = make([]byte, x.w*x.h*4)
	}
	copy(x.out, r.Data) // ZPixmap depth 24 at 32 bpp, little-endian: B G R X, same as GDI
	return x.out, x.w, x.h, nil
}

func (x *x11) fake(typ byte, detail byte, rx, ry int16) {
	_ = xtest.FakeInputChecked(x.c, typ, detail, 0, x.root, rx, ry, 0).Check()
}

func (x *x11) Move(nx, ny float64) {
	x.mu.Lock()
	defer x.mu.Unlock()
	px := int16(math.Round(nx * float64(x.w-1)))
	py := int16(math.Round(ny * float64(x.h-1)))
	x.fake(xproto.MotionNotify, 0, px, py)
}

func (x *x11) Button(b int, down bool) {
	x.mu.Lock()
	defer x.mu.Unlock()
	btn := [3]byte{1, 2, 3}[b]
	t := byte(xproto.ButtonRelease)
	if down {
		t = xproto.ButtonPress
	}
	x.fake(t, btn, 0, 0)
}

func (x *x11) Wheel(dx, dy int) {
	x.mu.Lock()
	defer x.mu.Unlock()
	clicks := func(v int, pos, neg byte) {
		b := pos
		if v < 0 {
			b, v = neg, -v
		}
		for n := (v + 60) / 120; n > 0; n-- {
			x.fake(xproto.ButtonPress, b, 0, 0)
			x.fake(xproto.ButtonRelease, b, 0, 0)
		}
	}
	if dy != 0 {
		clicks(dy, 4, 5) // Windows dy > 0 = up = X button 4
	}
	if dx != 0 {
		clicks(dx, 7, 6)
	}
}

// vkKeysym maps the Windows virtual keys the viewer sends to X keysyms.
func vkKeysym(vk uint16) uint32 {
	switch {
	case vk >= 0x41 && vk <= 0x5A:
		return uint32(vk) + 0x20 // a..z
	case vk >= 0x30 && vk <= 0x39:
		return uint32(vk)
	case vk >= 0x70 && vk <= 0x7B:
		return 0xffbe + uint32(vk-0x70) // F1..F12
	}
	m := map[uint16]uint32{
		0x08: 0xff08, 0x09: 0xff09, 0x0D: 0xff0d, 0x1B: 0xff1b, 0x20: 0x20,
		0x21: 0xff55, 0x22: 0xff56, 0x23: 0xff57, 0x24: 0xff50,
		0x25: 0xff51, 0x26: 0xff52, 0x27: 0xff53, 0x28: 0xff54,
		0x2D: 0xff63, 0x2E: 0xffff,
		0x10: 0xffe1, 0x11: 0xffe3, 0x12: 0xffe9, 0x5B: 0xffeb,
		0xBA: ';', 0xBB: '=', 0xBC: ',', 0xBD: '-', 0xBE: '.', 0xBF: '/', 0xC0: '`',
		0xDB: '[', 0xDC: '\\', 0xDD: ']', 0xDE: '\'',
	}
	return m[vk]
}

func (x *x11) Key(vk uint16, down bool) {
	x.mu.Lock()
	defer x.mu.Unlock()
	code, ok := x.codes[vkKeysym(vk)]
	if !ok {
		return
	}
	t := byte(xproto.KeyRelease)
	if down {
		t = xproto.KeyPress
	}
	x.fake(t, byte(code), 0, 0)
}

func (x *x11) Text(s string) {
	x.mu.Lock()
	defer x.mu.Unlock()
	for _, r := range s {
		ks := uint32(r)
		switch r {
		case '\n':
			ks = 0xff0d
		case '\t':
			ks = 0xff09
		}
		if r > 0xff && r != '\n' && r != '\t' {
			ks = 0x01000000 | uint32(r) // X unicode keysym
		}
		code, ok := x.codes[ks]
		if !ok {
			continue // not on the test keymap (Windows sends any character as unicode)
		}
		if x.shift[ks] {
			x.fake(xproto.KeyPress, byte(x.shiftK), 0, 0)
		}
		x.fake(xproto.KeyPress, byte(code), 0, 0)
		x.fake(xproto.KeyRelease, byte(code), 0, 0)
		if x.shift[ks] {
			x.fake(xproto.KeyRelease, byte(x.shiftK), 0, 0)
		}
	}
}

type plainUI struct{}

func (plainUI) Banner(link string, copied bool) {
	fmt.Println("reach build " + build)
	fmt.Println("LINK " + link)
}
func (plainUI) Status(s string) { fmt.Println("status: " + s) }

func copyToClipboard(string) bool { return false }
func keepAwake()                  {}
func singleInstance(bool) bool    { return true }
func releaseInstance()            {}
