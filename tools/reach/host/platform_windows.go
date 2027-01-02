//go:build windows

package main

import (
	"errors"
	"fmt"
	"math"
	"runtime"
	"strings"
	"sync"
	"unicode/utf16"
	"unsafe"

	"golang.org/x/sys/windows"
)

var (
	user32   = windows.NewLazySystemDLL("user32.dll")
	gdi32    = windows.NewLazySystemDLL("gdi32.dll")
	kernel32 = windows.NewLazySystemDLL("kernel32.dll")
	shcore   = windows.NewLazySystemDLL("shcore.dll")

	pSetProcessDpiAwarenessContext = user32.NewProc("SetProcessDpiAwarenessContext")
	pSetProcessDPIAware            = user32.NewProc("SetProcessDPIAware")
	pSetProcessDpiAwareness        = shcore.NewProc("SetProcessDpiAwareness")
	pGetSystemMetrics              = user32.NewProc("GetSystemMetrics")
	pGetDC                         = user32.NewProc("GetDC")
	pReleaseDC                     = user32.NewProc("ReleaseDC")
	pSendInput                     = user32.NewProc("SendInput")
	pMapVirtualKeyW                = user32.NewProc("MapVirtualKeyW")
	pGetCursorInfo                 = user32.NewProc("GetCursorInfo")
	pGetIconInfo                   = user32.NewProc("GetIconInfo")
	pDrawIconEx                    = user32.NewProc("DrawIconEx")
	pOpenClipboard                 = user32.NewProc("OpenClipboard")
	pEmptyClipboard                = user32.NewProc("EmptyClipboard")
	pSetClipboardData              = user32.NewProc("SetClipboardData")
	pCloseClipboard                = user32.NewProc("CloseClipboard")
	pCreateCompatibleDC            = gdi32.NewProc("CreateCompatibleDC")
	pCreateDIBSection              = gdi32.NewProc("CreateDIBSection")
	pSelectObject                  = gdi32.NewProc("SelectObject")
	pDeleteObject                  = gdi32.NewProc("DeleteObject")
	pDeleteDC                      = gdi32.NewProc("DeleteDC")
	pBitBlt                        = gdi32.NewProc("BitBlt")
	pGdiFlush                      = gdi32.NewProc("GdiFlush")
	pGlobalAlloc                   = kernel32.NewProc("GlobalAlloc")
	pGlobalLock                    = kernel32.NewProc("GlobalLock")
	pGlobalUnlock                  = kernel32.NewProc("GlobalUnlock")
	pGlobalFree                    = kernel32.NewProc("GlobalFree")
	pSetConsoleTitleW              = kernel32.NewProc("SetConsoleTitleW")
	pSetCurrentConsoleFontEx       = kernel32.NewProc("SetCurrentConsoleFontEx")
	pSetThreadExecutionState       = kernel32.NewProc("SetThreadExecutionState")
	pCreateMutexW                  = kernel32.NewProc("CreateMutexW")
)

const (
	smXVirtualScreen  = 76
	smYVirtualScreen  = 77
	smCxVirtualScreen = 78
	smCyVirtualScreen = 79

	srcCopy    = 0x00CC0020
	captureBlt = 0x40000000
	diNormal   = 0x0003

	cursorShowing = 0x00000001
)

// The mutex handle that keeps a second reach from fighting the first over the link.
var instanceMutex uintptr

func singleInstance(updated bool) bool {
	name, _ := windows.UTF16PtrFromString(`Local\reach-host`)
	// After a self-update the old process may still hold the mutex for a moment.
	tries := 1
	if updated {
		tries = 40
	}
	for i := 0; i < tries; i++ {
		h, _, err := pCreateMutexW.Call(0, 0, uintptr(unsafe.Pointer(name)))
		if h != 0 && !errors.Is(err, windows.ERROR_ALREADY_EXISTS) {
			instanceMutex = h
			return true
		}
		if h != 0 {
			windows.CloseHandle(windows.Handle(h))
		}
		if i+1 < tries {
			windowsSleep(250)
		}
	}
	return false
}

func releaseInstance() {
	if instanceMutex != 0 {
		windows.CloseHandle(windows.Handle(instanceMutex))
		instanceMutex = 0
	}
}

func windowsSleep(ms uint32) { windows.SleepEx(ms, false) }

func setDPIAware() {
	// Per-monitor v2 (Windows 10 1703+): capture and SendInput both see physical pixels.
	if pSetProcessDpiAwarenessContext.Find() == nil {
		const perMonitorAwareV2 = ^uintptr(3) // (DPI_AWARENESS_CONTEXT)-4
		if r, _, _ := pSetProcessDpiAwarenessContext.Call(perMonitorAwareV2); r != 0 {
			return
		}
	}
	if pSetProcessDpiAwareness.Find() == nil {
		const processPerMonitorDpiAware = 2
		if r, _, _ := pSetProcessDpiAwareness.Call(processPerMonitorDpiAware); r == 0 { // S_OK
			return
		}
	}
	if pSetProcessDPIAware.Find() == nil {
		pSetProcessDPIAware.Call()
	}
}

func metric(i int) int {
	r, _, _ := pGetSystemMetrics.Call(uintptr(i))
	return int(int32(r))
}

func virtualDesk() (x, y, w, h int) {
	return metric(smXVirtualScreen), metric(smYVirtualScreen), metric(smCxVirtualScreen), metric(smCyVirtualScreen)
}

// ---------- screen ----------

type gdiScreen struct {
	mu     sync.Mutex
	memDC  uintptr
	bitmap uintptr
	old    uintptr
	bits   uintptr
	w, h   int
	out    []byte
}

func (s *gdiScreen) release() {
	if s.memDC != 0 {
		if s.old != 0 {
			pSelectObject.Call(s.memDC, s.old)
		}
		pDeleteDC.Call(s.memDC)
	}
	if s.bitmap != 0 {
		pDeleteObject.Call(s.bitmap)
	}
	s.memDC, s.bitmap, s.old, s.bits = 0, 0, 0, 0
}

func (s *gdiScreen) Capture() ([]byte, int, int, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	vx, vy, vw, vh := virtualDesk()
	if vw <= 0 || vh <= 0 {
		return nil, 0, 0, errors.New("no screen")
	}
	screenDC, _, _ := pGetDC.Call(0)
	if screenDC == 0 {
		return nil, 0, 0, errors.New("GetDC failed")
	}
	defer pReleaseDC.Call(0, screenDC)

	if s.memDC == 0 || s.w != vw || s.h != vh {
		s.release()
		memDC, _, _ := pCreateCompatibleDC.Call(screenDC)
		if memDC == 0 {
			return nil, 0, 0, errors.New("CreateCompatibleDC failed")
		}
		bi := bitmapInfo{Header: bitmapInfoHeader{
			BiWidth:    int32(vw),
			BiHeight:   -int32(vh), // negative: top-down rows
			BiPlanes:   1,
			BiBitCount: 32,
			// BiCompression 0 = BI_RGB: bytes are B, G, R, X
		}}
		bi.Header.BiSize = uint32(unsafe.Sizeof(bi.Header))
		var bits uintptr
		bmp, _, _ := pCreateDIBSection.Call(screenDC, uintptr(unsafe.Pointer(&bi)), 0 /*DIB_RGB_COLORS*/, uintptr(unsafe.Pointer(&bits)), 0, 0)
		if bmp == 0 || bits == 0 {
			pDeleteDC.Call(memDC)
			return nil, 0, 0, errors.New("CreateDIBSection failed")
		}
		old, _, _ := pSelectObject.Call(memDC, bmp)
		s.memDC, s.bitmap, s.old, s.bits, s.w, s.h = memDC, bmp, old, bits, vw, vh
		s.out = make([]byte, vw*vh*4)
	}
	r, _, _ := pBitBlt.Call(s.memDC, 0, 0, uintptr(vw), uintptr(vh), screenDC, uintptr(int32(vx)), uintptr(int32(vy)), srcCopy|captureBlt)
	if r == 0 {
		// e.g. the secure desktop (UAC prompt, lock screen) is showing
		return nil, 0, 0, errors.New("BitBlt failed")
	}
	drawCursor(s.memDC, vx, vy)
	pGdiFlush.Call()
	src := unsafe.Slice((*byte)(*(*unsafe.Pointer)(unsafe.Pointer(&s.bits))), vw*vh*4) // memory owned by the DIB section
	copy(s.out, src)
	return s.out, vw, vh, nil
}

func drawCursor(dc uintptr, vx, vy int) {
	ci := cursorInfo{}
	ci.CbSize = uint32(unsafe.Sizeof(ci))
	if r, _, _ := pGetCursorInfo.Call(uintptr(unsafe.Pointer(&ci))); r == 0 || ci.Flags&cursorShowing == 0 || ci.HCursor == 0 {
		return
	}
	var ii iconInfo
	hx, hy := 0, 0
	if r, _, _ := pGetIconInfo.Call(ci.HCursor, uintptr(unsafe.Pointer(&ii))); r != 0 {
		hx, hy = int(ii.XHotspot), int(ii.YHotspot)
		if ii.HbmMask != 0 {
			pDeleteObject.Call(ii.HbmMask)
		}
		if ii.HbmColor != 0 {
			pDeleteObject.Call(ii.HbmColor)
		}
	}
	x := int(ci.X) - vx - hx
	y := int(ci.Y) - vy - hy
	pDrawIconEx.Call(dc, uintptr(int32(x)), uintptr(int32(y)), ci.HCursor, 0, 0, 0, 0, diNormal)
}

// ---------- input ----------

type sendInput struct{ mu sync.Mutex }

func sendMouse(in []inputMouse) {
	if len(in) == 0 {
		return
	}
	pSendInput.Call(uintptr(len(in)), uintptr(unsafe.Pointer(&in[0])), unsafe.Sizeof(in[0]))
}

func sendKeys(in []inputKeybd) {
	if len(in) == 0 {
		return
	}
	pSendInput.Call(uintptr(len(in)), uintptr(unsafe.Pointer(&in[0])), unsafe.Sizeof(in[0]))
}

func absMove(x, y float64) inputMouse {
	return inputMouse{Type: inputMouseType, Mi: mouseInput{
		Dx:      int32(math.Round(x * 65535)),
		Dy:      int32(math.Round(y * 65535)),
		DwFlags: mouseeventfMove | mouseeventfAbsolute | mouseeventfVirtualDesk,
	}}
}

func (s *sendInput) Move(x, y float64) {
	s.mu.Lock()
	defer s.mu.Unlock()
	sendMouse([]inputMouse{absMove(x, y)})
}

func (s *sendInput) Button(b int, down bool) {
	var f uint32
	switch {
	case b == 0 && down:
		f = mouseeventfLeftDown
	case b == 0:
		f = mouseeventfLeftUp
	case b == 1 && down:
		f = mouseeventfMiddleDown
	case b == 1:
		f = mouseeventfMiddleUp
	case b == 2 && down:
		f = mouseeventfRightDown
	default:
		f = mouseeventfRightUp
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	sendMouse([]inputMouse{{Type: inputMouseType, Mi: mouseInput{DwFlags: f}}})
}

func (s *sendInput) Wheel(dx, dy int) {
	s.mu.Lock()
	defer s.mu.Unlock()
	var in []inputMouse
	if dy != 0 {
		in = append(in, inputMouse{Type: inputMouseType, Mi: mouseInput{MouseData: uint32(int32(dy)), DwFlags: mouseeventfWheel}})
	}
	if dx != 0 {
		in = append(in, inputMouse{Type: inputMouseType, Mi: mouseInput{MouseData: uint32(int32(dx)), DwFlags: mouseeventfHWheel}})
	}
	sendMouse(in)
}

func keyEvent(vk uint16, down bool) inputKeybd {
	sc, _, _ := pMapVirtualKeyW.Call(uintptr(vk), 0 /*MAPVK_VK_TO_VSC*/)
	f := uint32(0)
	if extendedVK(vk) {
		f |= keyeventfExtendedKey
	}
	if !down {
		f |= keyeventfKeyUp
	}
	return inputKeybd{Type: inputKeyboardType, Ki: keybdInput{WVk: vk, WScan: uint16(sc), DwFlags: f}}
}

func (s *sendInput) Key(vk uint16, down bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	sendKeys([]inputKeybd{keyEvent(vk, down)})
}

func (s *sendInput) Text(text string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	text = strings.ReplaceAll(text, "\r\n", "\n")
	var batch []inputKeybd
	flush := func() { sendKeys(batch); batch = batch[:0] }
	for _, r := range text {
		switch r {
		case '\n':
			flush()
			sendKeys([]inputKeybd{keyEvent(0x0D, true), keyEvent(0x0D, false)})
			continue
		case '\t':
			flush()
			sendKeys([]inputKeybd{keyEvent(0x09, true), keyEvent(0x09, false)})
			continue
		case '\r':
			continue
		}
		for _, u := range utf16.Encode([]rune{r}) { // surrogate pairs become two events each
			batch = append(batch,
				inputKeybd{Type: inputKeyboardType, Ki: keybdInput{WScan: u, DwFlags: keyeventfUnicode}},
				inputKeybd{Type: inputKeyboardType, Ki: keybdInput{WScan: u, DwFlags: keyeventfUnicode | keyeventfKeyUp}})
		}
		if len(batch) >= 64 {
			flush()
		}
	}
	flush()
}

// ---------- console ----------

type winUI struct{ mu sync.Mutex }

func setTitle(s string) {
	p, _ := windows.UTF16PtrFromString(s)
	pSetConsoleTitleW.Call(uintptr(unsafe.Pointer(p)))
}

func bigFont() {
	h, err := windows.GetStdHandle(windows.STD_OUTPUT_HANDLE)
	if err != nil {
		return
	}
	f := consoleFontInfoEx{FontY: 26, FontFamily: 54 /*FF_MODERN|TMPF_TRUETYPE|FIXED_PITCH*/, FontWeight: 400}
	f.CbSize = uint32(unsafe.Sizeof(f))
	copy(f.FaceName[:], utf16.Encode([]rune("Consolas")))
	pSetCurrentConsoleFontEx.Call(uintptr(h), 0, uintptr(unsafe.Pointer(&f)))
}

func (u *winUI) Banner(link string, copied bool) {
	u.mu.Lock()
	defer u.mu.Unlock()
	bigFont()
	setTitle("reach  build " + build)
	fmt.Print("\n")
	fmt.Println("   ==============================================================")
	fmt.Println("     reach  -  build " + build)
	fmt.Println("   ==============================================================")
	fmt.Println()
	fmt.Println("     Open this link on your Mac:")
	fmt.Println()
	fmt.Println("     " + link)
	fmt.Println()
	if copied {
		fmt.Println("     (already copied - paste it to yourself. Also saved in reach-link.txt)")
	} else {
		fmt.Println("     (also saved in reach-link.txt next to reach.exe)")
	}
	fmt.Println()
	fmt.Println("     Keep this window open. Close it to stop sharing the screen.")
	fmt.Println()
}

func (u *winUI) Status(s string) {
	u.mu.Lock()
	defer u.mu.Unlock()
	fmt.Println("     > " + s)
	setTitle("reach  build " + build + "  -  " + s)
}

func copyToClipboard(text string) bool {
	u := utf16.Encode([]rune(text + "\x00"))
	if r, _, _ := pOpenClipboard.Call(0); r == 0 {
		return false
	}
	defer pCloseClipboard.Call()
	pEmptyClipboard.Call()
	const gmemMoveable = 0x0002
	h, _, _ := pGlobalAlloc.Call(gmemMoveable, uintptr(len(u)*2))
	if h == 0 {
		return false
	}
	p, _, _ := pGlobalLock.Call(h)
	if p == 0 {
		pGlobalFree.Call(h)
		return false
	}
	copy(unsafe.Slice((*uint16)(*(*unsafe.Pointer)(unsafe.Pointer(&p))), len(u)), u) // memory owned by GlobalAlloc
	pGlobalUnlock.Call(h)
	const cfUnicodeText = 13
	if r, _, _ := pSetClipboardData.Call(cfUnicodeText, h); r == 0 {
		pGlobalFree.Call(h) // ownership only moves to the system on success
		return false
	}
	return true
}

// keepAwake stops the PC from sleeping or blanking while reach runs, so the link
// keeps working. ES_CONTINUOUS holds only while the calling thread lives, so the
// call is made from a locked thread that never exits.
func keepAwake() {
	go func() {
		runtime.LockOSThread()
		const esContinuous, esSystemRequired, esDisplayRequired = 0x80000000, 0x1, 0x2
		pSetThreadExecutionState.Call(esContinuous | esSystemRequired | esDisplayRequired)
		select {}
	}()
}

func newPlatform() (*platform, error) {
	setDPIAware()
	s := &gdiScreen{}
	if _, _, _, err := s.Capture(); err != nil {
		return nil, fmt.Errorf("cannot read the screen: %w", err)
	}
	return &platform{Screen: s, Input: &sendInput{}, UI: &winUI{}}, nil
}
