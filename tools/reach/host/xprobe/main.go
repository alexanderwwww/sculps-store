//go:build linux

// xprobe is the test target for reach's end-to-end run under Xvfb: a full-screen X
// window that logs every click, wheel and key it receives (one JSON line each) and
// paints what it got, so the stream visibly changes. It is test-only.
package main

import (
	"encoding/json"
	"fmt"
	"os"
	"time"

	"github.com/jezek/xgb"
	"github.com/jezek/xgb/xproto"
)

func main() {
	logf, err := os.Create(os.Args[1])
	if err != nil {
		panic(err)
	}
	enc := json.NewEncoder(logf)
	c, err := xgb.NewConn()
	if err != nil {
		panic(err)
	}
	setup := xproto.Setup(c)
	scr := setup.DefaultScreen(c)
	w, h := scr.WidthInPixels, scr.HeightInPixels
	win, _ := xproto.NewWindowId(c)
	xproto.CreateWindow(c, scr.RootDepth, win, scr.Root, 0, 0, w, h, 0, xproto.WindowClassInputOutput, scr.RootVisual,
		xproto.CwBackPixel|xproto.CwOverrideRedirect|xproto.CwEventMask,
		[]uint32{0x303030, 1, xproto.EventMaskExposure | xproto.EventMaskButtonPress | xproto.EventMaskKeyPress})
	xproto.MapWindow(c, win)
	gc, _ := xproto.NewGcontextId(c)
	xproto.CreateGC(c, gc, xproto.Drawable(win), xproto.GcForeground, []uint32{0xffffff})
	fill := func(color uint32, x, y int16, rw, rh uint16) {
		xproto.ChangeGC(c, gc, xproto.GcForeground, []uint32{color})
		xproto.PolyFillRectangle(c, xproto.Drawable(win), gc, []xproto.Rectangle{{X: x, Y: y, Width: rw, Height: rh}})
	}
	km, _ := xproto.GetKeyboardMapping(c, setup.MinKeycode, byte(setup.MaxKeycode-setup.MinKeycode+1)).Reply()
	keysym := func(code xproto.Keycode, shift bool) uint32 {
		per := int(km.KeysymsPerKeycode)
		i := int(code-setup.MinKeycode) * per
		if shift && per > 1 && km.Keysyms[i+1] != 0 {
			return uint32(km.Keysyms[i+1])
		}
		return uint32(km.Keysyms[i])
	}
	xproto.SetInputFocus(c, xproto.InputFocusPointerRoot, win, xproto.TimeCurrentTime)
	enc.Encode(map[string]any{"ready": true, "w": w, "h": h})

	// animation strip at the bottom, so frame rate can be measured (toggled by key F9 / always on with XPROBE_ANIM=1)
	if os.Getenv("XPROBE_ANIM") == "1" {
		go func() {
			x := 0
			for {
				fill(0x303030, 0, int16(h-40), w, 40)
				fill(0x00c8ff, int16(x), int16(h-40), 60, 40)
				x = (x + 23) % int(w)
				c.Sync()
				time.Sleep(30 * time.Millisecond)
			}
		}()
	}
	typed := ""
	for {
		e, err := c.WaitForEvent()
		if err != nil {
			continue
		}
		if e == nil {
			return
		}
		switch ev := e.(type) {
		case xproto.ButtonPressEvent:
			enc.Encode(map[string]any{"click": ev.Detail, "x": ev.EventX, "y": ev.EventY, "state": ev.State})
			if ev.Detail <= 3 {
				fill(0xff0000, ev.EventX-20, ev.EventY-20, 40, 40) // red square where the click landed
			}
		case xproto.KeyPressEvent:
			ks := keysym(ev.Detail, ev.State&xproto.ModMaskShift != 0)
			ch := ""
			if ks >= 0x20 && ks < 0x7f {
				ch = string(rune(ks))
				if ev.State&(xproto.ModMaskControl|xproto.ModMask1) == 0 {
					typed += ch
				}
			} else if ks == 0xff08 && len(typed) > 0 {
				typed = typed[:len(typed)-1]
			}
			enc.Encode(map[string]any{"key": fmt.Sprintf("0x%x", ks), "ch": ch, "state": ev.State, "typed": typed})
			fill(0x30a050, int16(10+len(typed)*12), 10, 10, 20)
		}
	}
}
