// hey — the floating glass bar. Alex talks, it types his words into his Claude Code chat on claude.ai/code,
// and reads the answer out loud.
//
// Compiled on his Mac by the launcher (Contents/MacOS/hey) into ~/Library/Application Support/hey/HeyShell.app,
// which keeps ONE bundle id forever (us.blackreaper.hey.shell): WebKit keeps his claude.ai sign-in under it,
// and the Mac keeps the microphone permission under it. Never rename it.
//
// Arguments: argv[1] = path of the hey.app he opened (used to restart through the launcher on a new build).
// Files read from ~/Library/Application Support/hey/src: bar.html, agent.js, BUILD.

import Cocoa
import WebKit
import Speech
import AVFoundation
import Carbon
import IOKit
import IOKit.hidsystem
import ApplicationServices

let SUPPORT = (NSHomeDirectory() as NSString).appendingPathComponent("Library/Application Support/hey")
let SRC = (SUPPORT as NSString).appendingPathComponent("src")
let BASE = "https://hey.gardenbuddystore.workers.dev"
let LOG_URL = "https://kerberos.gardenbuddystore.workers.dev/push/log"
let CHAT_HOME = "https://claude.ai/code"

func readSrc(_ name: String) -> String {
    return (try? String(contentsOfFile: (SRC as NSString).appendingPathComponent(name), encoding: .utf8)) ?? ""
}
func jsString(_ s: String) -> String {
    let data = (try? JSONSerialization.data(withJSONObject: [s], options: [])) ?? Data("[\"\"]".utf8)
    let arr = String(data: data, encoding: .utf8) ?? "[\"\"]"
    return String(arr.dropFirst().dropLast())
}
func jsObject(_ d: [String: Any]) -> String {
    let data = (try? JSONSerialization.data(withJSONObject: d, options: [])) ?? Data("{}".utf8)
    return String(data: data, encoding: .utf8) ?? "{}"
}

// MARK: - the line back to Claude (client_events on Kerberos, read with the database)
func report(_ kind: String, _ detail: String) {
    var chunks: [String] = []
    var rest = Substring(detail)
    while !rest.isEmpty && chunks.count < 6 { chunks.append(String(rest.prefix(480))); rest = rest.dropFirst(480) }
    if chunks.isEmpty { chunks = [""] }
    for (i, c) in chunks.enumerated() {
        guard let url = URL(string: LOG_URL) else { return }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        let boundary = "hey" + UUID().uuidString
        req.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
        var body = ""
        let k = "hey-\(kind)" + (chunks.count > 1 ? "-\(i + 1)" : "")
        body += "--\(boundary)\r\nContent-Disposition: form-data; name=\"kind\"\r\n\r\n\(k)\r\n"
        body += "--\(boundary)\r\nContent-Disposition: form-data; name=\"detail\"\r\n\r\n\(c)\r\n--\(boundary)--\r\n"
        req.httpBody = Data(body.utf8)
        URLSession.shared.dataTask(with: req).resume()
    }
}

// MARK: - windows
final class BarPanel: NSPanel {
    override var canBecomeKey: Bool { return true }
}
final class ChatPanel: NSPanel {
    override var canBecomeKey: Bool { return true }
    // Parked off screen when folded: it must stay "on screen" to the system so the page keeps running.
    override func constrainFrameRect(_ frameRect: NSRect, to screen: NSScreen?) -> NSRect { return frameRect }
}

enum HotkeyMode: String { case cmdCaps, optSpace, cmdSpace, cmdL }

final class Hey: NSObject, NSApplicationDelegate, WKScriptMessageHandler, WKNavigationDelegate, WKUIDelegate,
                 AVSpeechSynthesizerDelegate, NSWindowDelegate {
    static var shared: Hey?
    var build = readSrc("BUILD").trimmingCharacters(in: .whitespacesAndNewlines)
    var outerApp = ""
    var bar: BarPanel!
    var barWeb: WKWebView!
    var chat: ChatPanel!
    var chatWeb: WKWebView!
    var chatShown = false
    var barOpen = false
    var urlObservation: NSKeyValueObservation?

    // listening
    let engine = AVAudioEngine()
    var listening = false
    var always = UserDefaults.standard.bool(forKey: "always")
    var langMode = UserDefaults.standard.string(forKey: "lang") ?? "auto"   // auto | en-US | el-GR
    var tasks: [String: SFSpeechRecognitionTask] = [:]
    var requests: [String: SFSpeechAudioBufferRecognitionRequest] = [:]
    var heard: [String: String] = [:]
    var confidence: [String: Float] = [:]
    var silence: Timer?
    var serverFallback = false
    var tapped = false

    // speaking
    let synth = AVSpeechSynthesizer()
    var speaking = false
    var lastAnswer = ""

    // hotkeys
    var hotkeyMode = HotkeyMode(rawValue: UserDefaults.standard.string(forKey: "hotkey") ?? "cmdCaps") ?? .cmdCaps
    var hotRefs: [EventHotKeyRef] = []
    var capsWas = NSEvent.modifierFlags.contains(.capsLock)
    var capsQuietUntil = Date.distantPast
    var globalMonitor: Any?
    var localMonitor: Any?
    var dragMonitor: Any?
    var dragOffset: NSPoint?
    var axTimer: Timer?
    var hintIsAX = false

    // updates and orders
    var seenCommand = ""
    var firstCommandRead = true

    func applicationDidFinishLaunching(_ note: Notification) {
        Hey.shared = self
        let args = CommandLine.arguments
        if args.count > 1 { outerApp = args[1] }
        NSApp.setActivationPolicy(.accessory)
        makeBar()
        makeChat()
        synth.delegate = self
        installCarbonHandler()
        applyHotkey()
        startDragMonitor()
        Timer.scheduledTimer(withTimeInterval: 10, repeats: true) { [weak self] _ in self?.pollCommands() }
        Timer.scheduledTimer(withTimeInterval: 1800, repeats: true) { [weak self] _ in self?.checkUpdate() }
        DispatchQueue.main.asyncAfter(deadline: .now() + 8) { [weak self] in self?.checkUpdate(); self?.pollCommands() }
        let onDevice = SFSpeechRecognizer(locale: Locale(identifier: "en-US"))?.supportsOnDeviceRecognition ?? false
        report("start", "build \(build) macOS \(ProcessInfo.processInfo.operatingSystemVersionString) ondevice \(onDevice) ax \(AXIsProcessTrusted()) hotkey \(hotkeyMode.rawValue) always \(always)")
        if always { DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { [weak self] in self?.startListening() } }
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        bar.orderFrontRegardless()
        return true
    }

    func applicationWillTerminate(_ note: Notification) {
        // Closing hey stops listening completely: microphone released, recognition stopped.
        stopListening(send: false)
        synth.stopSpeaking(at: .immediate)
    }

    // MARK: bar
    func makeBar() {
        let screen = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        let w: CGFloat = 480, h: CGFloat = 60
        let saved = UserDefaults.standard.string(forKey: "barOrigin").map { NSPointFromString($0) }
        let origin = saved ?? NSPoint(x: screen.midX - w / 2, y: screen.maxY - h - 40)
        bar = BarPanel(contentRect: NSRect(x: origin.x, y: origin.y, width: w, height: h),
                       styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        bar.isOpaque = false
        bar.backgroundColor = .clear
        bar.hasShadow = false
        bar.level = .floating
        bar.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        bar.hidesOnDeactivate = false
        bar.isReleasedWhenClosed = false
        let cfg = WKWebViewConfiguration()
        cfg.userContentController.add(self, name: "bar")
        barWeb = WKWebView(frame: NSRect(x: 0, y: 0, width: w, height: h), configuration: cfg)
        barWeb.setValue(false, forKey: "drawsBackground")
        barWeb.autoresizingMask = [.width, .height]
        bar.contentView = barWeb
        barWeb.loadHTMLString(readSrc("bar.html"), baseURL: nil)
        bar.orderFrontRegardless()
    }

    func setBar(_ d: [String: Any]) {
        barWeb.evaluateJavaScript("window.heyBar && heyBar.set(\(jsObject(d)))", completionHandler: nil)
    }
    func line(_ text: String, state: String? = nil, hint: Bool = false) {
        var d: [String: Any] = ["line": text, "hint": hint]
        if let s = state { d["state"] = s }
        setBar(d)
    }

    func resizeBar(open: Bool) {
        barOpen = open
        var f = bar.frame
        let h: CGFloat = open ? 340 : 60
        f.origin.y += f.size.height - h
        f.size.height = h
        bar.setFrame(f, display: true, animate: true)
    }

    // MARK: chat (claude.ai/code)
    func makeChat() {
        let cfg = WKWebViewConfiguration()
        cfg.websiteDataStore = WKWebsiteDataStore.default()
        cfg.userContentController.add(self, name: "hey")
        let agent = WKUserScript(source: readSrc("agent.js"), injectionTime: .atDocumentEnd, forMainFrameOnly: true)
        cfg.userContentController.addUserScript(agent)
        if #available(macOS 14.0, *) { cfg.preferences.inactiveSchedulingPolicy = .none }
        chat = ChatPanel(contentRect: NSRect(x: -30000, y: 200, width: 520, height: 700),
                         styleMask: [.titled, .closable, .resizable, .nonactivatingPanel], backing: .buffered, defer: false)
        chat.title = "hey · your chat"
        chat.isReleasedWhenClosed = false
        chat.level = .floating
        chat.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        chat.delegate = self
        chatWeb = WKWebView(frame: NSRect(x: 0, y: 0, width: 520, height: 700), configuration: cfg)
        chatWeb.customUserAgent = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15"
        chatWeb.navigationDelegate = self
        chatWeb.uiDelegate = self
        chatWeb.autoresizingMask = [.width, .height]
        chat.contentView = chatWeb
        let start = UserDefaults.standard.string(forKey: "chatURL") ?? CHAT_HOME
        if let u = URL(string: start) { chatWeb.load(URLRequest(url: u)) }
        urlObservation = chatWeb.observe(\.url, options: [.new]) { wv, _ in
            if let s = wv.url?.absoluteString, s.contains("claude.ai/code/") {
                UserDefaults.standard.set(s, forKey: "chatURL")
            }
        }
        chat.orderFrontRegardless()
    }

    func showChat(_ show: Bool) {
        chatShown = show
        if show {
            let b = bar.frame
            let f = NSRect(x: b.midX - 280, y: b.minY - 720, width: 560, height: 720)
            chat.setFrame(f, display: true)
            chat.orderFrontRegardless()
            chat.makeKey()
        } else {
            var f = chat.frame
            f.origin.x = -30000
            chat.setFrame(f, display: false)
        }
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        if sender === chat { showChat(false); return false }
        return true
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let u = navigationAction.request.url { webView.load(URLRequest(url: u)) }
        return nil
    }

    // MARK: messages from the two pages
    func userContentController(_ ucc: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let m = message.body as? [String: Any], let type = m["type"] as? String else { return }
        if message.name == "bar" { barMessage(type, m); return }
        switch type {
        case "agent":
            report("agent", "agent build \(m["build"] ?? "?") on \(chatWeb.url?.path ?? "")")
        case "status":
            line((m["text"] as? String) ?? "", state: (m["state"] as? String) == "waiting" ? "needs" : "thinking")
        case "reply":
            let text = (m["text"] as? String) ?? ""
            let lang = (m["lang"] as? String) ?? "en-US"
            lastAnswer = text
            let first = text.split(separator: "\n").first.map(String.init) ?? text
            setBar(["line": first, "more": text, "state": "speaking", "hint": false])
            speak(text, lang: lang)
        case "error":
            line((m["text"] as? String) ?? "Something went wrong.", state: "needs", hint: true)
            if always { DispatchQueue.main.asyncAfter(deadline: .now() + 2) { [weak self] in self?.resumeAlways() } }
        case "needKey":
            chat.makeKey()
        case "report":
            report((m["kind"] as? String) ?? "page", (m["detail"] as? String) ?? "")
        default: break
        }
    }

    func barMessage(_ type: String, _ m: [String: Any]) {
        switch type {
        case "ready":
            setBar(["build": build, "always": always, "state": "idle"])
            if hotkeyMode == .cmdCaps && !AXIsProcessTrusted() { askAccessibility(prompt: false) }
            else { line("hey · \(hotkeyName()) to talk", state: "idle") }
        case "mic": toggleTalk()
        case "menu": showMenu()
        case "quit": NSApp.terminate(nil)
        case "expand":
            let open = (m["open"] as? Bool) ?? false
            resizeBar(open: open)
        case "line":
            if hintIsAX { askAccessibility(prompt: true) } else { showChat(!chatShown) }
        case "drag":
            let p = NSEvent.mouseLocation
            dragOffset = NSPoint(x: p.x - bar.frame.origin.x, y: p.y - bar.frame.origin.y)
        default: break
        }
    }

    func startDragMonitor() {
        dragMonitor = NSEvent.addLocalMonitorForEvents(matching: [.leftMouseDragged, .leftMouseUp]) { [weak self] e in
            guard let self = self, let off = self.dragOffset else { return e }
            if e.type == .leftMouseUp {
                self.dragOffset = nil
                UserDefaults.standard.set(NSStringFromPoint(self.bar.frame.origin), forKey: "barOrigin")
                return e
            }
            let p = NSEvent.mouseLocation
            self.bar.setFrameOrigin(NSPoint(x: p.x - off.x, y: p.y - off.y))
            return e
        }
    }

    // MARK: menu
    func showMenu() {
        let menu = NSMenu()
        let head = NSMenuItem(title: "hey · build \(build)", action: nil, keyEquivalent: "")
        head.isEnabled = false
        menu.addItem(head)
        menu.addItem(NSMenuItem.separator())
        let a = NSMenuItem(title: "Always listen (until hey is closed)", action: #selector(toggleAlways), keyEquivalent: "")
        a.target = self; a.state = always ? .on : .off
        menu.addItem(a)
        let c = NSMenuItem(title: chatShown ? "Hide the chat" : "Show the chat (sign in, pick a session)", action: #selector(toggleChat), keyEquivalent: "")
        c.target = self
        menu.addItem(c)
        let langs = NSMenu()
        for (title, code) in [("Auto (English + Ελληνικά)", "auto"), ("English", "en-US"), ("Ελληνικά", "el-GR")] {
            let i = NSMenuItem(title: title, action: #selector(pickLang(_:)), keyEquivalent: "")
            i.target = self; i.representedObject = code; i.state = langMode == code ? .on : .off
            langs.addItem(i)
        }
        let l = NSMenuItem(title: "Language", action: nil, keyEquivalent: "")
        l.submenu = langs
        menu.addItem(l)
        let keys = NSMenu()
        for (title, mode) in [("⌘ Caps Lock", HotkeyMode.cmdCaps), ("⌥ Space", HotkeyMode.optSpace), ("⌘ Space", HotkeyMode.cmdSpace), ("⌘ L", HotkeyMode.cmdL)] {
            let i = NSMenuItem(title: title, action: #selector(pickHotkey(_:)), keyEquivalent: "")
            i.target = self; i.representedObject = mode.rawValue; i.state = hotkeyMode == mode ? .on : .off
            keys.addItem(i)
        }
        let k = NSMenuItem(title: "Talk key", action: nil, keyEquivalent: "")
        k.submenu = keys
        menu.addItem(k)
        let r = NSMenuItem(title: "Read the last answer again", action: #selector(repeatAnswer), keyEquivalent: "")
        r.target = self
        menu.addItem(r)
        menu.addItem(NSMenuItem.separator())
        let q = NSMenuItem(title: "Close hey (stops listening)", action: #selector(quitHey), keyEquivalent: "q")
        q.target = self
        menu.addItem(q)
        let p = NSPoint(x: bar.frame.width - 60, y: bar.frame.height - 54)
        _ = menu.popUp(positioning: nil, at: p, in: barWeb)
    }
    @objc func toggleAlways() {
        always.toggle()
        UserDefaults.standard.set(always, forKey: "always")
        setBar(["always": always])
        if always { startListening() } else { stopListening(send: false); line("hey · \(hotkeyName()) to talk", state: "idle") }
    }
    @objc func toggleChat() { showChat(!chatShown) }
    @objc func pickLang(_ s: NSMenuItem) { langMode = (s.representedObject as? String) ?? "auto"; UserDefaults.standard.set(langMode, forKey: "lang") }
    @objc func pickHotkey(_ s: NSMenuItem) {
        hotkeyMode = HotkeyMode(rawValue: (s.representedObject as? String) ?? "cmdCaps") ?? .cmdCaps
        UserDefaults.standard.set(hotkeyMode.rawValue, forKey: "hotkey")
        applyHotkey()
        line("talk key: \(hotkeyName())", state: "idle")
    }
    @objc func repeatAnswer() { if !lastAnswer.isEmpty { speak(lastAnswer, lang: lastAnswer.range(of: "[α-ωΑ-Ω]", options: .regularExpression) != nil ? "el-GR" : "en-US") } }
    @objc func quitHey() { NSApp.terminate(nil) }

    // MARK: hotkeys
    func hotkeyName() -> String {
        switch hotkeyMode {
        case .cmdCaps: return AXIsProcessTrusted() ? "⌘ Caps Lock" : "⌥ Space"
        case .optSpace: return "⌥ Space"
        case .cmdSpace: return "⌘ Space"
        case .cmdL: return "⌘ L"
        }
    }

    func installCarbonHandler() {
        var spec = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        InstallEventHandler(GetApplicationEventTarget(), { (_, event, _) -> OSStatus in
            var hk = EventHotKeyID()
            GetEventParameter(event, EventParamName(kEventParamDirectObject), EventParamType(typeEventHotKeyID),
                              nil, MemoryLayout<EventHotKeyID>.size, nil, &hk)
            DispatchQueue.main.async { Hey.shared?.toggleTalk() }
            return noErr
        }, 1, &spec, nil, nil)
    }

    func registerKey(_ code: Int, _ mods: Int, _ id: UInt32) {
        var ref: EventHotKeyRef?
        let hid = EventHotKeyID(signature: OSType(0x48455921), id: id)
        let st = RegisterEventHotKey(UInt32(code), UInt32(mods), hid, GetApplicationEventTarget(), 0, &ref)
        if st == noErr, let r = ref { hotRefs.append(r) } else { report("hotkey-fail", "code \(code) mods \(mods) status \(st)") }
    }

    func applyHotkey() {
        for r in hotRefs { UnregisterEventHotKey(r) }
        hotRefs.removeAll()
        if let g = globalMonitor { NSEvent.removeMonitor(g); globalMonitor = nil }
        if let l = localMonitor { NSEvent.removeMonitor(l); localMonitor = nil }
        // Option+Space always works, with no permission: it is the way in while the main key is not allowed yet.
        registerKey(kVK_Space, optionKey, 1)
        switch hotkeyMode {
        case .cmdSpace: registerKey(kVK_Space, cmdKey, 2)
        case .cmdL: registerKey(kVK_ANSI_L, cmdKey, 3)
        case .optSpace: break
        case .cmdCaps: watchCaps()
        }
    }

    // ⌘ Caps Lock is not a normal hotkey: Caps Lock only shows up as a flag change. Watching other apps' keys
    // needs the Accessibility permission, once.
    func watchCaps() {
        capsWas = NSEvent.modifierFlags.contains(.capsLock)
        localMonitor = NSEvent.addLocalMonitorForEvents(matching: .flagsChanged) { [weak self] e in self?.flags(e); return e }
        if AXIsProcessTrusted() {
            globalMonitor = NSEvent.addGlobalMonitorForEvents(matching: .flagsChanged) { [weak self] e in self?.flags(e) }
            hintIsAX = false
        } else {
            askAccessibility(prompt: false)
        }
    }

    func flags(_ e: NSEvent) {
        let caps = e.modifierFlags.contains(.capsLock)
        if caps == capsWas { return }
        capsWas = caps
        if Date() < capsQuietUntil { return }
        guard e.modifierFlags.contains(.command) else { return }
        toggleTalk()
        // Put Caps Lock back the way it was, so the shortcut does not leave it on.
        capsQuietUntil = Date().addingTimeInterval(0.6)
        if setCapsLock(!caps) { capsWas = !caps } else { report("caps-restore-fail", "could not restore caps lock") }
    }

    func setCapsLock(_ on: Bool) -> Bool {
        let service = IOServiceGetMatchingService(kIOMainPortDefault, IOServiceMatching("IOHIDSystem"))
        if service == 0 { return false }
        defer { IOObjectRelease(service) }
        var connect: io_connect_t = 0
        if IOServiceOpen(service, mach_task_self_, UInt32(kIOHIDParamConnectType), &connect) != KERN_SUCCESS { return false }
        defer { IOServiceClose(connect) }
        return IOHIDSetModifierLockState(connect, Int32(kIOHIDCapsLockState), on) == KERN_SUCCESS
    }

    func askAccessibility(prompt: Bool) {
        hintIsAX = true
        line("⌘ Caps Lock needs one permission: click here, then switch on HeyShell (⌥ Space works now)", state: "needs", hint: true)
        if prompt {
            let opts = [kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary
            _ = AXIsProcessTrustedWithOptions(opts)
            if let u = URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility") { NSWorkspace.shared.open(u) }
        }
        axTimer?.invalidate()
        axTimer = Timer.scheduledTimer(withTimeInterval: 3, repeats: true) { [weak self] t in
            guard let self = self else { t.invalidate(); return }
            if AXIsProcessTrusted() {
                t.invalidate()
                self.hintIsAX = false
                self.applyHotkey()
                self.line("hey · ⌘ Caps Lock to talk", state: "idle")
                report("ax-granted", "build \(self.build)")
            }
        }
    }

    // MARK: talking
    func toggleTalk() {
        if speaking { synth.stopSpeaking(at: .immediate); return }
        if listening { finishLine(); return }
        startListening()
    }

    func locales() -> [String] {
        if langMode == "auto" { return ["en-US", "el-GR"] }
        return [langMode]
    }

    func startListening() {
        if listening || speaking { return }
        SFSpeechRecognizer.requestAuthorization { st in
            DispatchQueue.main.async {
                if st != .authorized { self.line("Allow Speech Recognition for HeyShell in System Settings → Privacy & Security", state: "needs", hint: true); return }
                AVCaptureDevice.requestAccess(for: .audio) { ok in
                    DispatchQueue.main.async {
                        if !ok { self.line("Allow the Microphone for HeyShell in System Settings → Privacy & Security", state: "needs", hint: true); return }
                        self.beginAudio()
                    }
                }
            }
        }
    }

    func beginAudio() {
        if listening { return }
        heard = [:]; confidence = [:]; requests = [:]; tasks = [:]; serverFallback = false
        for id in locales() {
            guard let rec = SFSpeechRecognizer(locale: Locale(identifier: id)), rec.isAvailable else { continue }
            let req = SFSpeechAudioBufferRecognitionRequest()
            req.shouldReportPartialResults = true
            if rec.supportsOnDeviceRecognition { req.requiresOnDeviceRecognition = true } else { serverFallback = true }
            requests[id] = req
            tasks[id] = rec.recognitionTask(with: req) { [weak self] result, error in
                DispatchQueue.main.async { self?.onResult(id, result, error) }
            }
        }
        if requests.isEmpty { line("Speech recognition is not available on this Mac right now", state: "needs", hint: true); return }
        let input = engine.inputNode
        let fmt = input.outputFormat(forBus: 0)
        let reqs = Array(requests.values)
        if tapped { input.removeTap(onBus: 0) }
        tapped = true
        input.installTap(onBus: 0, bufferSize: 1024, format: fmt) { buf, _ in
            for r in reqs { r.append(buf) }
        }
        engine.prepare()
        do { try engine.start() } catch {
            line("The microphone could not start: \(error.localizedDescription)", state: "needs", hint: true)
            report("mic-fail", error.localizedDescription)
            return
        }
        listening = true
        line(serverFallback ? "listening… (Apple's servers transcribe this language)" : "listening…", state: "listening")
        armSilence(first: true)
    }

    func armSilence(first: Bool) {
        silence?.invalidate()
        // 1.5 s of quiet ends a line; before anything is said, give him 8 s (always-listen waits forever).
        let wait: TimeInterval = first ? (always ? 3600 : 8) : 1.5
        silence = Timer.scheduledTimer(withTimeInterval: wait, repeats: false) { [weak self] _ in self?.finishLine() }
    }

    func onResult(_ id: String, _ result: SFSpeechRecognitionResult?, _ error: Error?) {
        guard listening, let r = result else { return }
        let t = r.bestTranscription.formattedString
        heard[id] = t
        if r.isFinal {
            let segs = r.bestTranscription.segments
            if !segs.isEmpty { confidence[id] = segs.map { $0.confidence }.reduce(0, +) / Float(segs.count) }
        }
        line(best(), state: "listening")
        if !t.isEmpty { armSilence(first: false) }
    }

    func best() -> String {
        if heard.count < 2 { return heard.values.first ?? "" }
        let en = heard["en-US"] ?? "", el = heard["el-GR"] ?? ""
        let ce = confidence["en-US"] ?? 0, cg = confidence["el-GR"] ?? 0
        if ce > 0 || cg > 0 { return cg > ce ? el : en }
        // Before the final scores arrive: Greek letters in the Greek guess and a short English guess = Greek.
        let greek = el.range(of: "[α-ωΑ-Ωά-ώ]", options: .regularExpression) != nil
        return greek && en.count <= el.count + 4 ? el : en
    }

    func finishLine() {
        silence?.invalidate()
        for r in requests.values { r.endAudio() }
        // A moment for the final transcripts (they carry the confidence used to pick the language).
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.7) { [weak self] in self?.stopListening(send: true) }
    }

    func stopListening(send: Bool) {
        silence?.invalidate()
        let words = best().trimmingCharacters(in: .whitespacesAndNewlines)
        if engine.isRunning { engine.stop() }
        if tapped { engine.inputNode.removeTap(onBus: 0); tapped = false }
        for t in tasks.values { t.cancel() }
        tasks = [:]; requests = [:]
        let was = listening
        listening = false
        guard send, was else { return }
        if words.isEmpty {
            if always { resumeAlways() } else { line("didn't catch that · \(hotkeyName()) to talk", state: "idle") }
            return
        }
        sendToChat(words)
    }

    func sendToChat(_ words: String) {
        line("“\(words)”", state: "thinking")
        chatWeb.evaluateJavaScript("window.__hey ? (__hey.send(\(jsString(words))), 'ok') : 'no-agent'") { [weak self] res, err in
            if let s = res as? String, s == "ok" { return }
            self?.line("Your chat is not open yet: click here to sign in and pick it", state: "needs", hint: true)
            report("no-agent", "\(err?.localizedDescription ?? "") url \(self?.chatWeb.url?.absoluteString ?? "")")
        }
    }

    func resumeAlways() {
        if always && !speaking && !listening { startListening() }
    }

    // MARK: speaking
    func speak(_ text: String, lang: String) {
        synth.stopSpeaking(at: .immediate)
        // Never hear itself: the microphone is off while hey talks.
        if listening { stopListening(send: false) }
        let u = AVSpeechUtterance(string: String(text.prefix(4000)))
        u.voice = bestVoice(lang)
        u.rate = AVSpeechUtteranceDefaultSpeechRate
        speaking = true
        synth.speak(u)
    }

    func bestVoice(_ lang: String) -> AVSpeechSynthesisVoice? {
        let prefix = String(lang.prefix(2))
        let vs = AVSpeechSynthesisVoice.speechVoices().filter { $0.language.hasPrefix(prefix) }
        let exact = vs.filter { $0.language == lang }
        let pool = exact.isEmpty ? vs : exact
        return pool.max(by: { $0.quality.rawValue < $1.quality.rawValue }) ?? AVSpeechSynthesisVoice(language: lang)
    }

    func speechSynthesizer(_ s: AVSpeechSynthesizer, didFinish u: AVSpeechUtterance) { doneSpeaking() }
    func speechSynthesizer(_ s: AVSpeechSynthesizer, didCancel u: AVSpeechUtterance) { doneSpeaking() }
    func doneSpeaking() {
        speaking = false
        setBar(["state": always ? "listening" : "idle"])
        if always { DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) { [weak self] in self?.resumeAlways() } }
    }

    // MARK: orders from Claude, and updates
    func fetchJSON(_ path: String, _ done: @escaping ([String: Any]?) -> Void) {
        guard let u = URL(string: BASE + path + "?t=\(Int(Date().timeIntervalSince1970))") else { done(nil); return }
        URLSession.shared.dataTask(with: u) { data, _, _ in
            let obj = data.flatMap { try? JSONSerialization.jsonObject(with: $0, options: []) } as? [String: Any]
            DispatchQueue.main.async { done(obj) }
        }.resume()
    }

    // cmd.json = {id, type: say|send|reload|dump|listen|stop|open|chat, text?, url?}. Each id runs once;
    // the one already there when hey starts is never replayed.
    func pollCommands() {
        fetchJSON("/cmd.json") { [weak self] c in
            guard let self = self, let c = c, let id = c["id"] as? String, !id.isEmpty else { return }
            let last = UserDefaults.standard.string(forKey: "lastCommand") ?? ""
            if self.firstCommandRead && last.isEmpty { self.firstCommandRead = false; UserDefaults.standard.set(id, forKey: "lastCommand"); return }
            self.firstCommandRead = false
            if id == last { return }
            UserDefaults.standard.set(id, forKey: "lastCommand")
            let type = (c["type"] as? String) ?? ""
            let text = (c["text"] as? String) ?? ""
            switch type {
            case "say": self.setBar(["line": text, "more": text, "state": "speaking"]); self.speak(text, lang: text.range(of: "[α-ωΑ-Ω]", options: .regularExpression) != nil ? "el-GR" : "en-US")
            case "send": self.sendToChat(text)
            case "reload": self.chatWeb.reload()
            case "dump": self.chatWeb.evaluateJavaScript("window.__hey ? __hey.dump() : 'no-agent'") { r, _ in report("dump-reply", "\(r ?? "nil") url \(self.chatWeb.url?.absoluteString ?? "")") }
            case "listen": self.startListening()
            case "stop": self.stopListening(send: false); self.synth.stopSpeaking(at: .immediate)
            case "open": if let u = URL(string: (c["url"] as? String) ?? "") { self.chatWeb.load(URLRequest(url: u)) }
            case "chat": self.showChat(true)
            case "update": self.checkUpdate()
            default: report("cmd-unknown", type)
            }
            report("cmd-done", "\(id) \(type)")
        }
    }

    // version.json = {build, agentBuild, sha: {file: sha256}}. Different in EITHER direction = take it:
    // the agent is swapped live; anything else restarts hey through its launcher, which fetches and rebuilds.
    func checkUpdate() {
        fetchJSON("/version.json") { [weak self] v in
            guard let self = self, let v = v else { return }
            let remote = "\(v["build"] ?? "")"
            if remote.isEmpty || remote == self.build { return }
            report("update", "from \(self.build) to \(remote)")
            if self.outerApp.isEmpty { return }
            if self.listening || self.speaking { return }   // never in the middle of a sentence; the next check takes it
            let task = Process()
            task.executableURL = URL(fileURLWithPath: "/usr/bin/open")
            task.arguments = ["-n", self.outerApp, "--args", "--restart"]
            try? task.run()
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { NSApp.terminate(nil) }
        }
    }

    // MARK: navigation
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        if webView === chatWeb, let u = webView.url?.absoluteString, u.contains("/login") || u.contains("/signin") {
            line("Sign in to Claude: click here (use email, not Google)", state: "needs", hint: true)
        }
    }
}

let app = NSApplication.shared
let delegate = Hey()
app.delegate = delegate
app.run()
