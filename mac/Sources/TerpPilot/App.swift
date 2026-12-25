import AppKit
import SwiftUI
import TerpCore

@main enum Start {
    static func main() {
        let a = CommandLine.arguments
        if a.count > 1, a[1] == "agent" {                 // another program asks the TerpPilot that is open, see Door
            let (line, code) = Door.run(Array(a.dropFirst(2)), at: Door.path(in: Store().folder))
            print(line); exit(code)
        }
        if a.contains("--let-go") { Grip.serve() } else { TerpPilotApp.main() }          // see Grip
    }
}

struct TerpPilotApp: App {
    @NSApplicationDelegateAdaptor(Delegate.self) private var delegate
    var body: some Scene {
        // The windows are made by the delegate; this scene only brings the menus.
        Settings { EmptyView() }
            .commands {
                CommandGroup(replacing: .appSettings) { Button("Settings…") { delegate.open("settings") }.keyboardShortcut(",") }
                CommandGroup(replacing: .newItem) { Button("Open TerpPilot") { delegate.open("home") }.keyboardShortcut("0") }
                CommandGroup(replacing: .help) { Link("TerpPilot on GitHub", destination: URL(string: "https://github.com/OnlyTerp/TerpPilot")!) }
            }
    }
}

@MainActor final class Delegate: NSObject, NSApplicationDelegate, NSWindowDelegate, NSMenuDelegate {
    private(set) var terp: Assistant!
    private let nav = Nav()
    private var window: NSWindow?, bar: CapsulePanel?, item: NSStatusItem?

    func applicationDidFinishLaunching(_ n: Notification) {
        #if DEBUG
        if let i = CommandLine.arguments.firstIndex(of: "--shots") { Shots.run(to: CommandLine.arguments[i + 1]); return }
        if let i = CommandLine.arguments.firstIndex(of: "--models") {       // what a server offers, asked as the app asks it
            Task { do { let m = try await WebBrain.models(address: CommandLine.arguments[i + 1], key: ""); print(m.address, m.names) } catch { print("BAD", error) }; exit(0) }; return
        }
        if let i = CommandLine.arguments.firstIndex(of: "--type") { Shots.type(Int(CommandLine.arguments[i + 1]) ?? 10); return }
        if let i = CommandLine.arguments.firstIndex(of: "--drag") { Shots.drag(to: CommandLine.arguments[i + 1]); return }
        if let i = CommandLine.arguments.firstIndex(of: "--demo") { Demo.run(to: CommandLine.arguments[i + 1]); return }
        if let i = CommandLine.arguments.firstIndex(of: "--try") { Shots.live(to: CommandLine.arguments[i + 1]); return }
        #endif
        Grip.helper = Bundle.main.executableURL.map { ($0, ["--let-go"]) }
        terp = Assistant()
        terp.show = { [weak self] in self?.open($0) }
        terp.start()
        bar = CapsulePanel(terp)
        Task.detached(priority: .utility) { await AntigravityBrain.tidy() }          // what was still open when it was quit
        let s = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
        s.button?.image = Self.icon(); s.button?.setAccessibilityLabel("TerpPilot")
        let m = NSMenu(); m.delegate = self; s.menu = m; item = s
        // Opened by hand: show the window. Opened at login: stay in the menu bar.
        let byLogin = NSAppleEventManager.shared().currentAppleEvent?.paramDescriptor(forKeyword: keyAEPropData)?.enumCodeValue == keyAELaunchedAsLogInItem
        let quietly = byLogin || CommandLine.arguments.contains("--quiet")            // --quiet: start in the menu bar only
        if !quietly || !terp.prefs.ready { open("home") } else { NSApp.setActivationPolicy(.accessory) }
    }
    func applicationShouldHandleReopen(_ a: NSApplication, hasVisibleWindows v: Bool) -> Bool { open(nav.at.rawValue); return false }
    func applicationShouldTerminateAfterLastWindowClosed(_ a: NSApplication) -> Bool { false }

    func applicationWillTerminate(_ n: Notification) { terp?.renew(); MacServices.endCommands() }          // nothing that Terp started stays behind
    func open(_ page: String) {
        nav.at = Nav.Place(rawValue: page) ?? .home
        if window == nil {
            let w = Self.window(MainView(terp: terp, nav: nav))
            w.delegate = self; w.setFrameAutosaveName("main"); window = w
        }
        NSApp.setActivationPolicy(.regular)
        window?.makeKeyAndOrderFront(nil); NSApp.activate()
    }
    func windowWillClose(_ n: Notification) { window = nil; NSApp.setActivationPolicy(.accessory) }       // it lives on in the menu bar

    static func window(_ v: some View) -> NSWindow {
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 960, height: 700), styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView], backing: .buffered, defer: false)
        w.title = "TerpPilot"; w.titleVisibility = .hidden; w.titlebarAppearsTransparent = true; w.isReleasedWhenClosed = false; w.appearance = NSAppearance(named: .darkAqua)
        w.backgroundColor = NSColor(Look.deep); w.minSize = NSSize(width: 860, height: 640); w.isMovableByWindowBackground = true
        let host = NSHostingView(rootView: v); host.sizingOptions = []; w.contentView = host; w.setContentSize(NSSize(width: 960, height: 700)); w.center()
        return w
    }

    /// The five bars, as macOS wants them: one colour, which it picks itself.
    static func icon() -> NSImage {
        let i = NSImage(size: NSSize(width: 18, height: 18), flipped: false) { _ in
            for (n, h) in [4.0, 8.5, 14, 8.5, 4].enumerated() { NSColor.black.setFill(); NSBezierPath(roundedRect: NSRect(x: 1.6 + Double(n) * 3.2, y: 9 - h / 2, width: 2, height: h), xRadius: 1, yRadius: 1).fill() }
            return true
        }
        i.isTemplate = true
        return i
    }

    func menuNeedsUpdate(_ m: NSMenu) {
        m.removeAllItems()
        func add(_ t: String, _ a: Selector, _ k: String = "") { let i = m.addItem(withTitle: t, action: a, keyEquivalent: k); i.target = self }
        add(terp.open ? "Stop Listening" : "Talk (\(terp.shortcut))", #selector(talk)); add("Type…", #selector(type))
        if terp.open { add(terp.muted ? "Unmute" : "Mute", #selector(mute)) }
        if terp.phase == .holding {             // the way to answer with the keyboard alone
            asked = terp.askedAt; m.addItem(.separator())
            var lines = [""]
            for w in terp.question.flat.split(separator: " ") { if lines.last!.count + w.count > 58 { lines.append("") }; lines[lines.count - 1] += (lines.last!.isEmpty ? "" : " ") + w }
            lines.prefix(12).forEach { m.addItem(withTitle: $0.cut(90), action: nil, keyEquivalent: "") }
            add("No, Leave It", #selector(no))
            // Nobody should agree to something that is not shown.
            if lines.count > 12 || lines.contains(where: { $0.count > 90 }) { add("Read All of It and Answer…", #selector(home)) } else { add("Yes, Do It", #selector(yes)) }
            m.addItem(.separator())
        }
        if terp.busy || terp.speaking { add("Stop What Terp Is Doing", #selector(stop)) }
        m.addItem(.separator())
        add("Open TerpPilot", #selector(home)); add("Settings…", #selector(settings))
        m.addItem(.separator())
        m.addItem(withTitle: "Quit TerpPilot", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
    }
    @objc private func talk() { terp.toggle() }
    @objc private func mute() { terp.mute() }
    @objc private func type() { terp.typing = true }
    private var asked = Date.distantPast                    // the question that the open menu shows
    @objc private func yes() { terp.click(true, asked: asked) }
    @objc private func no() { terp.click(false, asked: asked) }
    @objc private func stop() { terp.stop() }
    @objc private func home() { open("home") }
    @objc private func settings() { open("settings") }
}
