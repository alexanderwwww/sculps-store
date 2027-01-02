// reach host: streams this computer's screen to the reach relay and plays back
// the mouse and keyboard events that come back from the viewer (or the agent API).
//
// The platform (screen capture + input + console) is behind small interfaces so
// the exact same session/update code runs on Windows (GDI + SendInput, the real
// product) and on Linux under Xvfb (X11 GetImage + XTEST, the end-to-end test).
package main

import (
	"context"
	"crypto/rand"
	"encoding/base32"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"time"
)

// build is stamped at link time: -ldflags "-X main.build=N".
var build = "dev"

const defaultRelay = "https://reach.gardenbuddystore.workers.dev"

// Screen captures the whole desktop as tightly packed BGRA rows (4 bytes per pixel).
type Screen interface {
	Capture() (pix []byte, w, h int, err error)
}

// Input plays events on the desktop. x, y are normalized 0..1 over the captured area.
type Input interface {
	Move(x, y float64)
	Button(b int, down bool) // 0 left, 1 middle, 2 right
	Wheel(dx, dy int)        // Windows units, 120 = one notch; dy > 0 scrolls up
	Key(vk uint16, down bool)
	Text(s string)
}

// UI is the console the person sees on the host computer.
type UI interface {
	Banner(link string, copied bool)
	Status(s string)
}

type platform struct {
	Screen
	Input
	UI
}

var roomRe = regexp.MustCompile(`^[a-z0-9]{32,64}$`)

func getenv(k, def string) string {
	if v := strings.TrimSpace(os.Getenv(k)); v != "" {
		return v
	}
	return def
}

// exeDir is the folder reach.exe sits in (where reach-link.txt goes).
func exeDir() string {
	p, err := os.Executable()
	if err != nil {
		return "."
	}
	if r, err := filepath.EvalSymlinks(p); err == nil {
		p = r
	}
	return filepath.Dir(p)
}

// homeDir keeps the room id. It lives in the user's config folder, not beside the
// exe, so moving or re-downloading reach.exe keeps the same link.
func homeDir() string {
	if h := os.Getenv("REACH_HOME"); h != "" {
		return h
	}
	if d, err := os.UserConfigDir(); err == nil {
		return filepath.Join(d, "reach")
	}
	return exeDir()
}

func loadRoom() (string, bool, error) {
	dir := homeDir()
	f := filepath.Join(dir, "room.txt")
	if b, err := os.ReadFile(f); err == nil {
		r := strings.TrimSpace(string(b))
		if roomRe.MatchString(r) {
			return r, false, nil
		}
	}
	buf := make([]byte, 25) // 200 bits -> 40 base32 chars
	if _, err := rand.Read(buf); err != nil {
		return "", false, err
	}
	r := strings.ToLower(base32.StdEncoding.WithPadding(base32.NoPadding).EncodeToString(buf))
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return "", false, err
	}
	if err := os.WriteFile(f, []byte(r+"\n"), 0o600); err != nil {
		return "", false, err
	}
	return r, true, nil
}

func main() {
	updated := false
	for _, a := range os.Args[1:] {
		if a == "--updated" {
			updated = true
		}
		if a == "--version" {
			fmt.Println(build)
			return
		}
	}
	relay := strings.TrimRight(getenv("REACH_RELAY", defaultRelay), "/")
	updateBase := strings.TrimRight(getenv("REACH_UPDATE", relay), "/")

	go cleanupOld()
	if !singleInstance(updated) {
		fmt.Println("reach is already running on this computer. This window closes in 10 seconds.")
		time.Sleep(10 * time.Second)
		return
	}

	p, err := newPlatform()
	if err != nil {
		fmt.Println("reach could not start:", err)
		time.Sleep(30 * time.Second)
		os.Exit(1)
	}
	room, _, err := loadRoom()
	if err != nil {
		fmt.Println("reach could not save its room:", err)
		time.Sleep(30 * time.Second)
		os.Exit(1)
	}
	link := relay + "/r/" + room
	_ = os.WriteFile(filepath.Join(exeDir(), "reach-link.txt"), []byte(link+"\r\n"), 0o644)
	copied := false
	if !updated {
		copied = copyToClipboard(link)
	}
	p.Banner(link, copied)
	keepAwake()

	go updateLoop(updateBase, p)

	backoff := time.Second
	for {
		p.Status("connecting...")
		start := time.Now()
		err := runSession(context.Background(), relay, room, p)
		var kicked *kickedErr
		if errors.As(err, &kicked) {
			p.Status("another reach took over this link, waiting 60 s")
			time.Sleep(60 * time.Second)
			continue
		}
		if time.Since(start) > 30*time.Second {
			backoff = time.Second
		}
		p.Status(fmt.Sprintf("offline (%v), retrying in %v", short(err), backoff))
		time.Sleep(backoff)
		if backoff < 5*time.Second {
			backoff *= 2
		}
	}
}

func short(err error) string {
	if err == nil {
		return "closed"
	}
	s := err.Error()
	if len(s) > 80 {
		s = s[:80]
	}
	return s
}

// ev is one input event from the viewer or the agent API.
type ev struct {
	T   string  `json:"t"`
	X   float64 `json:"x"`
	Y   float64 `json:"y"`
	B   int     `json:"b"`
	D   bool    `json:"d"`
	DX  int     `json:"dx"`
	DY  int     `json:"dy"`
	VK  uint16  `json:"vk"`
	M   int     `json:"m"`
	S   string  `json:"s"`
	N   int     `json:"n"`
	Tap bool    `json:"tap"`
}

const (
	modShift = 1
	modCtrl  = 2
	modAlt   = 4
	modWin   = 8

	vkShift  = 0x10
	vkCtrl   = 0x11
	vkAlt    = 0x12
	vkLWin   = 0x5B
	vkEscape = 0x1B
)

var modKeys = []struct {
	bit int
	vk  uint16
}{{modCtrl, vkCtrl}, {modShift, vkShift}, {modAlt, vkAlt}, {modWin, vkLWin}}

// player owns the host-side keyboard/mouse state so modifiers and buttons can never
// stay stuck: every key and click carries the viewer's modifier state and the player
// presses or releases modifiers until the host matches it.
type player struct {
	in      Input
	mods    int
	buttons [3]bool
}

func (p *player) sync(m int) {
	for _, k := range modKeys {
		want := m&k.bit != 0
		have := p.mods&k.bit != 0
		if want != have {
			p.in.Key(k.vk, want)
		}
	}
	p.mods = m
}

func (p *player) releaseAll() {
	p.sync(0)
	for b, down := range p.buttons {
		if down {
			p.in.Button(b, false)
			p.buttons[b] = false
		}
	}
}

func clamp01(v float64) float64 {
	if v < 0 {
		return 0
	}
	if v > 1 {
		return 1
	}
	return v
}

func (p *player) play(e ev) {
	switch e.T {
	case "m":
		p.in.Move(clamp01(e.X), clamp01(e.Y))
	case "b":
		if e.B < 0 || e.B > 2 {
			return
		}
		p.sync(e.M)
		p.in.Move(clamp01(e.X), clamp01(e.Y))
		p.in.Button(e.B, e.D)
		p.buttons[e.B] = e.D
	case "click": // agent convenience: move, then n clicks
		if e.B < 0 || e.B > 2 {
			e.B = 0
		}
		n := e.N
		if n < 1 {
			n = 1
		}
		if n > 3 {
			n = 3
		}
		p.sync(e.M)
		p.in.Move(clamp01(e.X), clamp01(e.Y))
		for i := 0; i < n; i++ {
			p.in.Button(e.B, true)
			p.in.Button(e.B, false)
		}
		p.sync(0)
	case "w":
		p.in.Wheel(e.DX, e.DY)
	case "k":
		if e.VK == 0 {
			return
		}
		p.sync(e.M)
		if e.Tap {
			// one-shot combo (agent, or a Mac shortcut the viewer translated):
			// press, release, and let go of the modifiers. The next viewer event
			// carries the real modifier state again.
			p.in.Key(e.VK, true)
			p.in.Key(e.VK, false)
			p.sync(0)
		} else {
			p.in.Key(e.VK, e.D)
		}
	case "mods":
		p.sync(e.M)
	case "txt":
		if len(e.S) > 20000 {
			e.S = e.S[:20000]
		}
		p.sync(0) // the characters already carry their case
		p.in.Text(e.S)
	case "cad":
		// Windows only accepts a real Ctrl+Alt+Del from the system itself; the closest a
		// normal program can do is Ctrl+Shift+Esc, which opens Task Manager.
		p.releaseAll()
		p.sync(modCtrl | modShift)
		p.in.Key(vkEscape, true)
		p.in.Key(vkEscape, false)
		p.sync(0)
	case "release":
		p.releaseAll()
	}
}

func decodeEvents(data []byte) []ev {
	data = []byte(strings.TrimSpace(string(data)))
	if len(data) == 0 {
		return nil
	}
	if data[0] == '[' {
		var list []ev
		if json.Unmarshal(data, &list) == nil {
			return list
		}
		return nil
	}
	var e ev
	if json.Unmarshal(data, &e) == nil {
		return []ev{e}
	}
	return nil
}
