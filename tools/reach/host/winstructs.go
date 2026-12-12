package main

// Win32 struct layouts used through syscalls. They live in a file without a build
// tag so `go test` on Linux (GOARCH=amd64) checks their sizes and offsets against
// the documented x64 layouts; Windows itself cannot run in the build container.

// INPUT (winuser.h): DWORD type; then a union of MOUSEINPUT / KEYBDINPUT /
// HARDWAREINPUT aligned to 8 on x64. sizeof(INPUT) == 40 on x64.
type mouseInput struct {
	Dx          int32   // LONG
	Dy          int32   // LONG
	MouseData   uint32  // DWORD
	DwFlags     uint32  // DWORD
	Time        uint32  // DWORD
	DwExtraInfo uintptr // ULONG_PTR (offset 24 after 4 bytes padding)
}

type keybdInput struct {
	WVk         uint16  // WORD
	WScan       uint16  // WORD
	DwFlags     uint32  // DWORD
	Time        uint32  // DWORD
	DwExtraInfo uintptr // ULONG_PTR (offset 16)
}

type inputMouse struct {
	Type uint32 // INPUT_MOUSE = 0
	_    uint32 // padding: the union is 8-aligned on x64
	Mi   mouseInput
}

type inputKeybd struct {
	Type uint32 // INPUT_KEYBOARD = 1
	_    uint32
	Ki   keybdInput
	_    [8]byte // the union is as big as MOUSEINPUT (32 bytes)
}

// BITMAPINFOHEADER (40 bytes) + one RGBQUAD = BITMAPINFO.
type bitmapInfoHeader struct {
	BiSize          uint32
	BiWidth         int32
	BiHeight        int32
	BiPlanes        uint16
	BiBitCount      uint16
	BiCompression   uint32
	BiSizeImage     uint32
	BiXPelsPerMeter int32
	BiYPelsPerMeter int32
	BiClrUsed       uint32
	BiClrImportant  uint32
}

type bitmapInfo struct {
	Header bitmapInfoHeader
	Colors [1]uint32
}

// CURSORINFO: DWORD cbSize; DWORD flags; HCURSOR hCursor; POINT ptScreenPos. 24 bytes on x64.
type cursorInfo struct {
	CbSize  uint32
	Flags   uint32
	HCursor uintptr
	X, Y    int32
}

// ICONINFO: BOOL fIcon; DWORD xHotspot; DWORD yHotspot; HBITMAP hbmMask; HBITMAP hbmColor. 32 bytes on x64.
type iconInfo struct {
	FIcon    int32
	XHotspot uint32
	YHotspot uint32
	HbmMask  uintptr
	HbmColor uintptr
}

// CONSOLE_FONT_INFOEX: ULONG cbSize; DWORD nFont; COORD dwFontSize; UINT FontFamily;
// UINT FontWeight; WCHAR FaceName[32]. 84 bytes.
type consoleFontInfoEx struct {
	CbSize     uint32
	NFont      uint32
	FontX      int16
	FontY      int16
	FontFamily uint32
	FontWeight uint32
	FaceName   [32]uint16
}

const (
	inputMouseType    = 0
	inputKeyboardType = 1

	mouseeventfMove        = 0x0001
	mouseeventfLeftDown    = 0x0002
	mouseeventfLeftUp      = 0x0004
	mouseeventfRightDown   = 0x0008
	mouseeventfRightUp     = 0x0010
	mouseeventfMiddleDown  = 0x0020
	mouseeventfMiddleUp    = 0x0040
	mouseeventfWheel       = 0x0800
	mouseeventfHWheel      = 0x1000
	mouseeventfVirtualDesk = 0x4000
	mouseeventfAbsolute    = 0x8000

	keyeventfExtendedKey = 0x0001
	keyeventfKeyUp       = 0x0002
	keyeventfUnicode     = 0x0004
	keyeventfScanCode    = 0x0008
)

// extendedVK lists the virtual keys that need KEYEVENTF_EXTENDEDKEY (they sit on
// the E0 scan-code page): navigation block, arrows, right-hand modifiers, Win
// keys, Apps, NumLock, Divide, PrintScreen.
func extendedVK(vk uint16) bool {
	switch vk {
	case 0x21, 0x22, 0x23, 0x24, // PgUp PgDn End Home
		0x25, 0x26, 0x27, 0x28, // arrows
		0x2C, 0x2D, 0x2E, // PrintScreen Insert Delete
		0x5B, 0x5C, 0x5D, // LWin RWin Apps
		0x6F,       // Divide
		0x90,       // NumLock
		0xA3, 0xA5: // RControl RMenu
		return true
	}
	return false
}
