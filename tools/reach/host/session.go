package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"hash/crc32"
	"image"
	"image/jpeg"
	"runtime"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/coder/websocket"
)

type kickedErr struct{}

func (*kickedErr) Error() string { return "replaced by another host" }

const (
	maxFrameBytes = 900 * 1024 // relay messages must stay under 1 MiB
	maxWidth      = 2560       // wider screens are box-downscaled by a whole factor
	minQuality    = 30
	maxQuality    = 75
	fastInterval  = time.Second / 15
	slowInterval  = time.Second / 8
)

// encoder turns BGRA captures into JPEG, reusing its buffers between frames.
type encoder struct {
	img *image.RGBA
	buf bytes.Buffer
}

func (e *encoder) encode(pix []byte, w, h, q int) ([]byte, int, int) {
	f := 1
	for w/f > maxWidth {
		f++
	}
	ow, oh := w/f, h/f
	if e.img == nil || e.img.Rect.Dx() != ow || e.img.Rect.Dy() != oh {
		e.img = image.NewRGBA(image.Rect(0, 0, ow, oh))
	}
	dst := e.img.Pix
	if f == 1 {
		for i := 0; i+3 < len(pix) && i+3 < len(dst); i += 4 {
			dst[i], dst[i+1], dst[i+2], dst[i+3] = pix[i+2], pix[i+1], pix[i], 255
		}
	} else {
		stride := w * 4
		n := uint32(f * f)
		for y := 0; y < oh; y++ {
			for x := 0; x < ow; x++ {
				var r, g, b uint32
				for yy := 0; yy < f; yy++ {
					o := (y*f+yy)*stride + x*f*4
					for xx := 0; xx < f; xx++ {
						b += uint32(pix[o])
						g += uint32(pix[o+1])
						r += uint32(pix[o+2])
						o += 4
					}
				}
				d := (y*ow + x) * 4
				dst[d], dst[d+1], dst[d+2], dst[d+3] = byte(r/n), byte(g/n), byte(b/n), 255
			}
		}
	}
	e.buf.Reset()
	_ = jpeg.Encode(&e.buf, e.img, &jpeg.Options{Quality: q})
	return e.buf.Bytes(), ow, oh
}

func wsURL(relay, room string) string {
	u := relay
	if strings.HasPrefix(u, "https://") {
		u = "wss://" + strings.TrimPrefix(u, "https://")
	} else if strings.HasPrefix(u, "http://") {
		u = "ws://" + strings.TrimPrefix(u, "http://")
	}
	return fmt.Sprintf("%s/ws/%s/host?build=%s", u, room, build)
}

// runSession holds one connection to the relay until it drops.
func runSession(parent context.Context, relay, room string, p *platform) error {
	ctx, cancel := context.WithCancel(parent)
	defer cancel()
	dctx, dcancel := context.WithTimeout(ctx, 20*time.Second)
	c, _, err := websocket.Dial(dctx, wsURL(relay, room), nil)
	dcancel()
	if err != nil {
		return err
	}
	defer c.CloseNow()
	c.SetReadLimit(1 << 20)

	pix, w, h, err := p.Capture()
	if err != nil {
		return fmt.Errorf("screen capture failed: %w", err)
	}
	_ = pix
	hello, _ := json.Marshal(map[string]any{"t": "hello", "build": build, "w": w, "h": h, "os": runtime.GOOS})
	if err := c.Write(ctx, websocket.MessageText, hello); err != nil {
		return err
	}
	p.Status("online, waiting for the viewer")

	var (
		viewers  atomic.Int32
		force    atomic.Bool
		want     atomic.Bool
		inflight atomic.Int32
		lastPong atomic.Int64
		kicked   atomic.Bool
		events   = make(chan []byte, 512)
	)
	lastPong.Store(time.Now().UnixNano())

	// Reader: control messages and input. Input goes through a channel so a slow
	// SendInput never blocks frame acks.
	readErr := make(chan error, 1)
	go func() {
		for {
			typ, data, err := c.Read(ctx)
			if err != nil {
				if websocket.CloseStatus(err) == 4000 {
					kicked.Store(true)
				}
				readErr <- err
				cancel()
				return
			}
			if typ != websocket.MessageText {
				continue
			}
			switch s := string(data); {
			case s == "pong":
				lastPong.Store(time.Now().UnixNano())
			case s == "k":
				if inflight.Add(-1) < 0 {
					inflight.Store(0)
				}
			case strings.HasPrefix(s, `{"t":"viewers"`):
				var m struct {
					N     int  `json:"n"`
					Force bool `json:"force"`
				}
				if json.Unmarshal(data, &m) == nil {
					viewers.Store(int32(m.N))
					if m.Force {
						force.Store(true)
						inflight.Store(0)
					}
					if m.N == 0 {
						select {
						case events <- []byte(`{"t":"release"}`):
						default:
						}
						p.Status("online, waiting for the viewer")
					} else {
						p.Status(fmt.Sprintf("online, %d viewer(s) connected", m.N))
					}
				}
			case s == `{"t":"want"}`:
				want.Store(true)
				inflight.Store(0)
			default:
				select {
				case events <- data:
				default: // flooded: drop rather than stall the connection
				}
			}
		}
	}()

	// Input player.
	var wg sync.WaitGroup
	wg.Add(1)
	go func() {
		defer wg.Done()
		pl := &player{in: p}
		for {
			select {
			case <-ctx.Done():
				pl.releaseAll()
				return
			case data := <-events:
				for _, e := range decodeEvents(data) {
					pl.play(e)
				}
			}
		}
	}()

	// Keepalive: the relay answers "ping" with "pong" without waking up.
	go func() {
		t := time.NewTicker(20 * time.Second)
		defer t.Stop()
		for {
			select {
			case <-ctx.Done():
				return
			case <-t.C:
				if time.Since(time.Unix(0, lastPong.Load())) > 70*time.Second {
					cancel()
					return
				}
				_ = c.Write(ctx, websocket.MessageText, []byte("ping"))
			}
		}
	}()

	// Frame loop.
	enc := &encoder{}
	q := 60
	interval := fastInterval
	var lastHash uint32
	var lastW, lastH int
	smooth := 0
	for ctx.Err() == nil {
		tick := time.Now()
		active := viewers.Load() > 0 || want.Load()
		if !active {
			sleepCtx(ctx, 150*time.Millisecond)
			continue
		}
		if inflight.Load() >= 2 {
			// the line is slower than we capture: lighter frames, a little slower
			smooth = 0
			if q > minQuality {
				q -= 5
			}
			if interval < slowInterval {
				interval += 5 * time.Millisecond
			}
			// wait for an ack, but never forever (a lost ack must not freeze the stream)
			deadline := time.Now().Add(3 * time.Second)
			for inflight.Load() >= 2 && time.Now().Before(deadline) && ctx.Err() == nil {
				time.Sleep(5 * time.Millisecond)
			}
			if inflight.Load() >= 2 {
				inflight.Store(0)
			}
			continue
		}
		pix, w, h, err := p.Capture()
		if err != nil {
			sleepCtx(ctx, 500*time.Millisecond)
			continue
		}
		if w != lastW || h != lastH {
			lastW, lastH = w, h
			hello, _ := json.Marshal(map[string]any{"t": "hello", "build": build, "w": w, "h": h, "os": runtime.GOOS})
			_ = c.Write(ctx, websocket.MessageText, hello)
			force.Store(true)
		}
		hsh := crc32.ChecksumIEEE(pix)
		forced := force.Swap(false)
		wanted := want.Swap(false)
		if hsh == lastHash && !forced && !wanted {
			sleepCtx(ctx, interval-time.Since(tick))
			continue
		}
		lastHash = hsh
		qq := q
		jpg, _, _ := enc.encode(pix, w, h, qq)
		for len(jpg) > maxFrameBytes && qq > 15 {
			qq -= 15
			jpg, _, _ = enc.encode(pix, w, h, qq)
		}
		if len(jpg) > maxFrameBytes {
			continue
		}
		inflight.Add(1)
		wctx, wc := context.WithTimeout(ctx, 10*time.Second)
		err = c.Write(wctx, websocket.MessageBinary, jpg)
		wc()
		if err != nil {
			break
		}
		smooth++
		if smooth > 20 {
			smooth = 0
			if q < maxQuality {
				q += 3
			}
			if interval > fastInterval {
				interval -= 5 * time.Millisecond
			}
		}
		sleepCtx(ctx, interval-time.Since(tick))
	}
	cancel()
	wg.Wait()
	if kicked.Load() {
		return &kickedErr{}
	}
	select {
	case err := <-readErr:
		return err
	default:
		return errors.New("connection closed")
	}
}

func sleepCtx(ctx context.Context, d time.Duration) {
	if d <= 0 {
		return
	}
	t := time.NewTimer(d)
	defer t.Stop()
	select {
	case <-ctx.Done():
	case <-t.C:
	}
}
