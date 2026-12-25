import AppKit
import ApplicationServices

/// Small helpers around the C interface.
public enum AX {
    /// Only for the practice window. A window of this very process has to be worked on the main thread; other apps see to that themselves.
    nonisolated(unsafe) public static var home: ((@escaping () -> Void) -> Void)?
    private static let selfPID = getpid()
    static func isSelf(_ e: AXUIElement) -> Bool {
        var pid: pid_t = 0
        return AXUIElementGetPid(e, &pid) == .success && pid == selfPID
    }
    /// Any AX call targeting this process runs AppKit/SwiftUI accessibility handlers synchronously on the calling thread, so hop to main when off-main.
    private static func at<T>(_ e: AXUIElement, _ f: @escaping () -> T) -> T {
        guard !Thread.isMainThread else { return f() }
        if let home {
            var out: T?
            home { out = f() }
            return out!
        }
        guard isSelf(e) else { return f() }
        return DispatchQueue.main.sync { f() }
    }

    static func get(_ e: AXUIElement, _ a: String) -> CFTypeRef? {
        at(e) { var v: CFTypeRef?; return AXUIElementCopyAttributeValue(e, a as CFString, &v) == .success ? v : nil }
    }
    static func many(_ e: AXUIElement, _ names: [String]) -> [CFTypeRef]? {
        at(e) { var v: CFArray?; return AXUIElementCopyMultipleAttributeValues(e, names as CFArray, AXCopyMultipleAttributeOptions(), &v) == .success ? v as? [CFTypeRef] : nil }
    }
    @discardableResult static func perform(_ e: AXUIElement, _ action: String) -> AXError { at(e) { AXUIElementPerformAction(e, action as CFString) } }
    static func string(_ e: AXUIElement, _ a: String) -> String? { get(e, a) as? String }
    static func element(_ e: AXUIElement, _ a: String) -> AXUIElement? {
        guard let v = get(e, a), CFGetTypeID(v) == AXUIElementGetTypeID() else { return nil }
        return (v as! AXUIElement)
    }
    static func elements(_ e: AXUIElement, _ a: String) -> [AXUIElement] { get(e, a) as? [AXUIElement] ?? [] }
    @discardableResult static func set(_ e: AXUIElement, _ a: String, _ v: CFTypeRef) -> AXError { at(e) { AXUIElementSetAttributeValue(e, a as CFString, v) } }
    static func settable(_ e: AXUIElement, _ a: String) -> Bool {
        at(e) {
            var b: DarwinBoolean = false
            return AXUIElementIsAttributeSettable(e, a as CFString, &b) == .success && b.boolValue
        }
    }
    static func actions(_ e: AXUIElement) -> [String] {
        at(e) {
            var n: CFArray?
            return AXUIElementCopyActionNames(e, &n) == .success ? n as? [String] ?? [] : []
        }
    }
    static func point(_ v: CFTypeRef?) -> CGPoint? {
        guard let v, CFGetTypeID(v) == AXValueGetTypeID() else { return nil }
        var p = CGPoint.zero
        return AXValueGetValue(v as! AXValue, .cgPoint, &p) ? p : nil
    }
    static func size(_ v: CFTypeRef?) -> CGSize? {
        guard let v, CFGetTypeID(v) == AXValueGetTypeID() else { return nil }
        var s = CGSize.zero
        return AXValueGetValue(v as! AXValue, .cgSize, &s) ? s : nil
    }
    static func frame(_ e: AXUIElement) -> CGRect? {
        guard let p = point(get(e, kAXPositionAttribute)), let s = size(get(e, kAXSizeAttribute)) else { return nil }
        return CGRect(origin: p, size: s)
    }
    static func move(_ w: AXUIElement, to r: CGRect) {
        var p = r.origin, s = r.size
        // Size, place, size: the first may be limited by the screen it is still on.
        for _ in 0..<2 {
            if let v = AXValueCreate(.cgSize, &s) { set(w, kAXSizeAttribute, v) }
            if let v = AXValueCreate(.cgPoint, &p) { set(w, kAXPositionAttribute, v) }
        }
    }
}

/// One real window, read and worked through macOS accessibility. Nothing here moves the mouse, except as a last resort in `press`.
public final class AXScreen: Screen, @unchecked Sendable {
    public private(set) var app = "", bundle = ""
    // Several threads look at these: a job, the scrolling, and what is waited for.
    @Locked private var heading = ""
    @Locked private(set) var site = ""
    public var title: String { isClosed ? Closed.title : heading }
    public var url: String { isClosed ? "" : site }
    @Locked public private(set) var rows: [Row] = []
    @Locked public private(set) var frame = CGRect.zero
    @Locked public private(set) var dialog: [String]? = nil
    @Locked public private(set) var partial = false
    public let key: Int, isBrowser: Bool
    let pid: pid_t, root: AXUIElement, window: AXUIElement
    private var elements: [Int: AXUIElement] = [:], numbers: [AXUIElement: Int] = [:], next = 1
    private var scroller: AXUIElement?, scrollArea = 0.0, menus: [[String]]?, shortcuts: [(Chord, [String])] = [], menusAt = Date.distantPast
    private let lock = NSRecursiveLock()
    /// Asked before anything is pressed or typed.
    public var stopped: () -> Bool = { false }
    private func check() throws { if stopped() { throw Halt() }; if vault { throw Trouble("I stay out of password managers") }; if isClosed { throw Closed.no } }
    private let closed: Closed
    @Locked private var covered: (at: Date, by: Shut?) = (.distantPast, nil)
    /// Looked up afresh: another page may be in this window by now than when it was read.
    public var cover: Shut? {
        guard !closed.isEmpty || isBrowser else { return nil }
        let was = covered
        if Date().timeIntervalSince(was.at) < 0.25 { return was.by }
        let name = AX.string(window, kAXTitleAttribute) ?? heading, c = closed.cover(app: app, bundle: bundle, title: name, url: !isBrowser ? "" : closed.isEmpty && !Vaults.hinted(name) ? site : Closed.page(window), browser: isBrowser)
        covered = (Date(), c)
        return c
    }
    private var vault: Bool { Self.vaults.contains(bundle) }
    /// The label of a box whose content nobody is told.
    static let hidden = "password field"
    /// The site that is in it right now, for whoever has to stay on one.
    public var host: String {
        guard isBrowser else { return "" }
        let was = hosted
        if Date().timeIntervalSince(was.at) < 0.2 { return was.name }
        let p = Closed.page(window), h = Shut.site(p.isEmpty ? site : p)
        hosted = (Date(), h)
        return h
    }
    @Locked private var hosted: (at: Date, name: String) = (.distantPast, "")
    static func secret(_ e: AXUIElement) -> Bool { AX.string(e, kAXSubroleAttribute) == "AXSecureTextField" || AX.string(e, kAXRoleAttribute) == "AXSecureTextField" }
    private lazy var isElectron = NSRunningApplication(processIdentifier: pid)?.bundleURL.map { FileManager.default.fileExists(atPath: $0.appendingPathComponent("Contents/Frameworks/Electron Framework.framework").path) } ?? false

    static let browsers: Set<String> = ["com.apple.Safari", "com.apple.SafariTechnologyPreview", "com.google.Chrome", "com.google.Chrome.canary", "com.brave.Browser", "com.microsoft.edgemac", "company.thebrowser.Browser",
                                        "company.thebrowser.dia", "org.mozilla.firefox", "com.vivaldi.Vivaldi", "com.operasoftware.Opera", "org.chromium.Chromium", "app.zen-browser.zen", "com.kagi.kagimacOS", "com.openai.atlas"]

    /// What is in these is nobody's business, also not a brain's.
    static let vaults = Vaults()

    public init(pid: pid_t, window: AXUIElement, key: Int, closed: Closed = Closed()) {
        self.closed = closed; self.pid = pid; self.window = window; self.key = key
        root = AXUIElementCreateApplication(pid)
        let a = NSRunningApplication(processIdentifier: pid)
        app = a?.localizedName ?? ""; bundle = a?.bundleIdentifier ?? ""
        isBrowser = Self.browsers.contains(bundle)
        AXUIElementSetMessagingTimeout(root, 1.5)
        heading = AX.string(window, kAXTitleAttribute) ?? ""
    }

    // MARK: eyes

    /// Of a long text only the beginning is kept in a row. `whole` gives all of it.
    static let most = 12_000
    public func whole(_ r: Row) -> String { isClosed ? "" : (lock.withLock { elements[r.id] }).flatMap { AX.get($0, kAXValueAttribute) as? String } ?? r.value }

    private static let wanted = [kAXRoleAttribute, kAXSubroleAttribute, kAXTitleAttribute, kAXDescriptionAttribute, kAXValueAttribute, kAXEnabledAttribute, kAXSelectedAttribute,
                                 kAXPositionAttribute, kAXSizeAttribute, kAXChildrenAttribute, kAXPlaceholderValueAttribute, "AXURL", kAXHelpAttribute, kAXVisibleRowsAttribute]
    private struct Node {
        let role, sub, title, about, hint, help: String, value: CFTypeRef?, enabled: Bool, selected: Bool?, frame: CGRect?, kids: [AXUIElement], url: String
    }
    private func node(_ e: AXUIElement) -> Node? {
        guard let v = AX.many(e, Self.wanted), v.count == Self.wanted.count else { return nil }
        func ok(_ i: Int) -> CFTypeRef? {
            let x = v[i]
            if CFGetTypeID(x) == CFNullGetTypeID() { return nil }
            if CFGetTypeID(x) == AXValueGetTypeID(), AXValueGetType(x as! AXValue) == .axError { return nil }
            return x
        }
        func s(_ i: Int) -> String { (ok(i) as? String ?? "").flat }
        let p = AX.point(ok(7)), z = AX.size(ok(8)), rows = ok(13) as? [AXUIElement] ?? []
        let secret = s(1) == "AXSecureTextField" || s(0) == "AXSecureTextField"
        return Node(role: s(0), sub: s(1), title: s(2), about: s(3), hint: s(10), help: s(12), value: secret ? nil : ok(4), enabled: (ok(5) as? Bool) ?? true, selected: ok(6) as? Bool,
                    frame: p.flatMap { o in z.map { CGRect(origin: o, size: $0) } }, kids: rows.isEmpty ? ok(9) as? [AXUIElement] ?? [] : rows,
                    url: (ok(11) as? URL)?.absoluteString ?? ok(11) as? String ?? "")
    }

    private static let kinds: [String: Kind] = ["AXButton": .button, "AXLink": .link, "AXTextField": .field, "AXTextArea": .area, "AXComboBox": .field, "AXSearchField": .field, "AXStaticText": .text, "AXHeading": .text,
                                                "AXCheckBox": .checkbox, "AXRadioButton": .radio, "AXPopUpButton": .popup, "AXMenuButton": .popup, "AXSlider": .slider, "AXIncrementor": .slider, "AXRow": .row,
                                                "AXMenuItem": .menu, "AXImage": .image, "AXProgressIndicator": .progress, "AXDisclosureTriangle": .button, "AXColorWell": .button, "AXDockItem": .button]

    private func number(_ e: AXUIElement) -> Int {
        if let n = numbers[e] { return n }
        numbers[e] = next; next += 1
        return next - 1
    }

    /// Reads the window again. A control keeps its number for as long as it is the same control.
    public func read() throws { try read(isBrowser ? 1.6 : 1.1, 900) }
    public func readAll() throws { try read(5, 4000) }
    private func read(_ seconds: Double, _ most: Int) throws {
        lock.lock(); defer { lock.unlock() }
        covered.at = .distantPast
        do { try check() } catch { rows = []; elements = [:]; dialog = nil; throw error }
        guard let top = node(window) else {
            rows = []; elements = [:]           // nothing old may be pressed
            throw Trouble(AXIsProcessTrusted() || pid == getpid() ? "the window in front does not answer" : "Terp needs Accessibility access to see your windows")
        }
        heading = top.title; frame = top.frame ?? .zero
        var out: [Row] = [], found: [Int: AXUIElement] = [:], address = "", visits = 0, barred = false, asking = top.role == "AXSheet" || ["AXDialog", "AXSystemDialog"].contains(top.sub), short = false
        let calls = most * 7
        scroller = nil; scrollArea = 0; page = nil
        var leaf: Page?
        let end = Date().addingTimeInterval(seconds), view = frame.insetBy(dx: -2, dy: -2)

        func more() -> Bool { if barred { return false }; if visits < calls, out.count < most, Date() < end { return true }; short = true; return false }

        /// Everything written below an element, for rows and links without a name of their own.
        func words(_ e: AXUIElement, _ depth: Int = 0) -> [String] {
            guard depth < 7, more(), let n = node(e) else { return [] }
            visits += 1
            if n.sub == "AXSecureTextField" || n.role == "AXSecureTextField" { return [] }
            if n.role == "AXStaticText" || n.role == "AXHeading" || n.role == "AXTextField" { return [(n.value as? String)?.flat ?? "", n.title].filter { !$0.isEmpty }.prefix(1).map { $0 } }
            if n.role == "AXImage" || n.role == "AXButton" { return n.about.isEmpty ? [] : [n.about] }
            return n.kids.prefix(40).flatMap { words($0, depth + 1) }
        }

        func walk(_ e: AXUIElement, _ n: Node, web: Bool, depth: Int, clip: CGRect) {
            visits += 1
            guard depth < 60, more() else { return }
            if n.role == "AXSheet" || ["AXDialog", "AXSystemDialog", "AXApplicationDialog", "AXApplicationAlertDialog"].contains(n.sub) { asking = true }
            var web = web, clip = clip
            if n.role == "AXWebArea" {
                web = true
                if address.isEmpty {
                    address = n.url
                    // The page may have come up while this was being read. Nothing below it is looked at.
                    if isBrowser || !closed.isEmpty, closed.cover(app: app, bundle: bundle, title: heading, url: address, browser: isBrowser) != nil { barred = true; return }
                }
                if let f = n.frame?.intersection(clip), !f.isNull, f.width * f.height > (leaf.map { $0.area.width * $0.area.height } ?? 0) { leaf = Page(area: f, off: leaf?.off ?? []) }
            }
            if let f = n.frame, f.width > 1, f.height > 1 {
                // Out of sight. What is in a page's group may stand a little outside of it, but not a whole window away.
                if web, !f.intersects(clip), f.maxX > clip.minX, f.minX < clip.maxX, (leaf?.off.count ?? 999) < 500 { leaf?.off.append((e, f)) }
                if !f.intersects(clip), !["AXGroup", "AXCell"].contains(n.role) || !f.intersects(clip.insetBy(dx: -clip.width, dy: -clip.height)) { return }
                if n.role == "AXScrollArea" {
                    clip = clip.intersection(f)
                    if f.width * f.height > scrollArea { scrollArea = f.width * f.height; scroller = e }
                }
            }
            var kind = Self.kinds[n.role] ?? .other
            if n.sub == "AXTabButton" || n.role == "AXRadioButton" && n.sub == "AXTabButton" { kind = .tab }
            if n.sub == "AXSwitch" || n.sub == "AXToggle" { kind = .checkbox }
            if n.sub == "AXOutlineRow" || n.sub == "AXTableRow" { kind = .row }
            let secret = n.sub == "AXSecureTextField" || n.role == "AXSecureTextField"
            let caption = ["AXCloseButton", "AXMinimizeButton", "AXZoomButton", "AXFullScreenButton"].contains(n.sub)
            guard kind != .other, !secret, !caption else {
                if !secret && !caption && n.role != "AXScrollBar" && n.role != "AXMenuBar" { for k in n.kids where more() { if let c = node(k) { walk(k, c, web: web, depth: depth + 1, clip: clip) } } }
                return
            }
            var label = !n.title.isEmpty ? n.title : n.about, value = "", chosen = n.selected
            switch kind {
            case .text:
                label = (n.value as? String)?.flat ?? label
                if label.isEmpty { label = n.title.isEmpty ? n.about : n.title }
                if label.isEmpty { for k in n.kids where more() { if let c = node(k) { walk(k, c, web: web, depth: depth + 1, clip: clip) } }; return }
                chosen = nil
            case .field, .area:
                value = String((n.value as? String ?? "").prefix(Self.most)); chosen = nil
                if label.isEmpty, let t = AX.element(e, kAXTitleUIElementAttribute) { label = ((AX.get(t, kAXValueAttribute) as? String) ?? AX.string(t, kAXTitleAttribute) ?? "").flat }
            case .checkbox, .radio, .tab:
                chosen = (n.value as? NSNumber).map { $0.intValue != 0 } ?? chosen
            case .popup:
                value = (n.value as? String)?.flat ?? ""; chosen = nil
                if label.isEmpty, let t = AX.element(e, kAXTitleUIElementAttribute) { label = ((AX.get(t, kAXValueAttribute) as? String) ?? AX.string(t, kAXTitleAttribute) ?? "").flat }
            case .progress:
                chosen = nil
                let least = (AX.get(e, kAXMinValueAttribute) as? NSNumber)?.doubleValue ?? 0
                if let v = (n.value as? NSNumber)?.doubleValue, let most = (AX.get(e, kAXMaxValueAttribute) as? NSNumber)?.doubleValue, most > least { value = "\(Int((100 * min(1, max(0, (v - least) / (most - least)))).rounded(.down)))%" }
            case .slider: value = (n.value as? NSNumber)?.stringValue ?? ""; chosen = nil
            case .image: if label.isEmpty { return }; chosen = nil
            default: if kind != .row && kind != .menu { chosen = chosen == true ? true : nil }
            }
            if label.isEmpty && (kind == .link || kind == .button || kind == .row || kind == .menu) { label = words(e).joined(separator: ", ").cut(300) }
            if label.isEmpty { label = n.help }
            if kind == .tab, !web, closed.names(label) { label = "private tab" }
            let visible = n.frame.map { $0.width > 1 && $0.height > 1 && $0.intersects(clip) } ?? false
            if visible, !(kind == .button && label.isEmpty), !(kind == .link && label.isEmpty) {
                let id = number(e)
                found[id] = e
                out.append(Row(id: id, kind: kind, label: label, value: value, hint: n.hint, selected: chosen, enabled: n.enabled, frame: n.frame!.intersection(clip), url: n.url, web: web))
            }
            // What stands in a row can be worked too, but its plain words were already read.
            if kind == .row { for k in n.kids { inside(k, web: web, depth: depth + 1, clip: clip) } }
        }
        func inside(_ e: AXUIElement, web: Bool, depth: Int, clip: CGRect) {
            guard depth < 40, more(), let n = node(e) else { return }
            visits += 1
            if ["AXButton", "AXCheckBox", "AXPopUpButton", "AXLink", "AXRow", "AXTextArea"].contains(n.role) || n.role == "AXTextField" && AX.settable(e, kAXValueAttribute) { walk(e, n, web: web, depth: depth, clip: clip) }
            else { for k in n.kids { inside(k, web: web, depth: depth + 1, clip: clip) } }
        }
        for k in top.kids where more() { if let n = node(k) { walk(k, n, web: false, depth: 1, clip: view) } }
        // An open menu belongs to the app, not to the window.
        for m in AX.elements(root, kAXChildrenAttribute) where AX.string(m, kAXRoleAttribute) == kAXMenuRole { for k in AX.elements(m, kAXChildrenAttribute) { if let n = node(k) { walk(k, n, web: false, depth: 1, clip: .infinite) } } }
        if barred { rows = []; elements = [:]; site = address; dialog = nil; covered.at = .distantPast; throw Closed.no }
        rows = out; elements = found; site = address; partial = short; page = leaf
        dialog = asking ? out.filter { $0.kind == .text }.map(\.label) : nil
        if numbers.count > 8000 { let live = Set(found.keys); numbers = numbers.filter { live.contains($0.value) } }       // a page that is open for days
        if address.isEmpty && isBrowser || out.count < (isElectron ? 12 : 4) { try wake(seconds, most) }
    }

    /// Chromium and Electron only describe a page once somebody asks.
    private var woken = 0, wokenAt = Date.distantPast
    private func wake(_ seconds: Double, _ most: Int) throws {
        guard woken < 4, Date().timeIntervalSince(wokenAt) > Double(woken) * 2, pid != getpid() else { return }
        woken += 1; wokenAt = Date()
        AX.set(root, "AXManualAccessibility", kCFBooleanTrue)
        if isBrowser { AX.set(root, "AXEnhancedUserInterface", kCFBooleanTrue) }
        Thread.sleep(forTimeInterval: 0.35)
        do { try read(seconds, most) } catch let h as Halt { throw h } catch {}
    }

    private func element(_ r: Row) throws -> AXUIElement {
        lock.lock(); defer { lock.unlock() }
        guard let e = elements[r.id] else { throw Trouble("that control is gone") }
        return e
    }

    public func focused() -> Row? {
        guard !vault, !isClosed, let f = AX.element(root, kAXFocusedUIElementAttribute) else { return nil }
        lock.lock(); defer { lock.unlock() }
        if let n = numbers[f], let r = rows.first(where: { $0.id == n }) { return r }
        guard let n = node(f) else { return nil }
        if n.sub == "AXSecureTextField" || n.role == "AXSecureTextField" { return Row(id: number(f), kind: .other, label: Self.hidden) }
        let kind = Self.kinds[n.role] ?? .other
        return Row(id: number(f), kind: kind, label: n.title.isEmpty ? n.about : n.title, value: kind.holdsText ? n.value as? String ?? "" : "", hint: n.hint, frame: n.frame ?? .zero)
    }

    // MARK: hands

    public func press(_ r: Row) throws {
        try check()
        let e = try element(r), can = AX.actions(e)
        if r.kind.holdsText { AX.set(e, kAXFocusedAttribute, kCFBooleanTrue); return }
        if can.contains(kAXPressAction) {
            let before = r.looks, was = heading, count = rows.count
            let got = AX.perform(e, kAXPressAction)
            if got == .success { return }
            if got == .cannotComplete { return }            // it is still busy with the press, for instance with a dialog
            // Many apps report a failure for a press that did land. So look before saying it did not, and never press twice.
            for _ in 0..<4 {
                Thread.sleep(forTimeInterval: 0.12)
                if (try? read()) == nil || row(r.id)?.looks != before || heading != was || rows.count != count { return }
            }
            if got == .failure { throw Unsure("\(app) reported a problem with \(r.name.json), and the window shows no change") }
            throw Trouble("\(r.name.json) could not be pressed")
        }
        if r.kind == .row || AX.settable(e, kAXSelectedAttribute) {
            if AX.set(e, kAXSelectedAttribute, kCFBooleanTrue) == .success { return }
        }
        if can.contains("AXOpen") { if AX.perform(e, "AXOpen") == .success { return } }
        if can.contains(kAXShowMenuAction), r.kind == .popup, AX.perform(e, kAXShowMenuAction) == .success { return }
        try click(r, e)
    }

    /// Only for a control that offers no other way: a real click, and the mouse goes back to where it was.
    private func click(_ r: Row, _ e: AXUIElement) throws {
        let at = CGPoint(x: r.frame.midX, y: r.frame.midY)
        var hit: AXUIElement?, owner: pid_t = 0
        AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(at.x), Float(at.y), &hit)
        if let hit { AXUIElementGetPid(hit, &owner) }
        // It has to be that control itself, or something in it. A sheet of the same app may lie on top.
        guard owner == pid, let hit, leads(hit, to: e), AX.frame(e).map({ $0.contains(at) }) ?? false else { throw Trouble("\(r.name.json) is covered by another window") }
        try check()
        let was = CGEvent(source: nil)?.location ?? at
        for t in [CGEventType.mouseMoved, .leftMouseDown, .leftMouseUp] { CGEvent(mouseEventSource: nil, mouseType: t, mouseCursorPosition: at, mouseButton: .left)?.post(tap: .cghidEventTap); Thread.sleep(forTimeInterval: 0.012) }
        CGEvent(mouseEventSource: nil, mouseType: .mouseMoved, mouseCursorPosition: was, mouseButton: .left)?.post(tap: .cghidEventTap)
    }

    /// From what lies under the mouse up to the control, without another control in between that would take the click.
    private func leads(_ hit: AXUIElement, to e: AXUIElement) -> Bool {
        var at: AXUIElement? = hit
        for _ in 0..<9 {
            guard let a = at else { return false }
            if CFEqual(a, e) { return true }
            if AX.actions(a).contains(kAXPressAction) { return false }
            at = AX.element(a, kAXParentAttribute)
        }
        return false
    }

    public func set(_ r: Row, _ value: String, add: Bool) throws {
        try check()
        let e = try element(r)
        if Self.secret(e) { throw Trouble("that is a password field, and I never type in those") }
        switch r.kind {
        case .popup: return try choose(r, e, value)
        case .checkbox:
            let on = ["true", "on", "1", "yes", "checked"].contains(value.lowercased())
            if r.selected != on { try press(r) }
            return
        case .slider:
            guard let n = Double(value) else { throw Trouble("a slider needs a number") }
            guard AX.set(e, kAXValueAttribute, n as CFNumber) == .success else { throw Trouble("\(r.name.json) could not be moved") }
            return
        case .field, .area: break
        default: throw Trouble("\(r.name.json) does not hold text")
        }
        let value = r.web && r.kind == .field ? Self.oneLine(value) : value
        let was = whole(r)
        let gap = was.isEmpty || was.hasSuffix("\n") || was.hasSuffix(" ") || value.hasPrefix("\n") ? "" : " ", text = add ? was + gap + value : value
        AX.set(e, kAXFocusedAttribute, kCFBooleanTrue)
        // At the end of what is there, so that the rest keeps its fonts and colours.
        if add, !was.isEmpty, !r.web, AX.settable(e, kAXSelectedTextRangeAttribute), AX.settable(e, kAXSelectedTextAttribute) {
            var end = CFRange(location: was.utf16.count, length: 0)
            if let v = AXValueCreate(.cfRange, &end), AX.set(e, kAXSelectedTextRangeAttribute, v) == .success, AX.set(e, kAXSelectedTextAttribute, (gap + value) as CFString) == .success, reads(e, text, 0.4) { return }
            if try written(e, text, was, r) { return }
        }
        // Pages listen for typing, not for a value that changes under them. Ordinary fields take the value itself.
        if !r.web, AX.settable(e, kAXValueAttribute), AX.set(e, kAXValueAttribute, text as CFString) == .success {
            if reads(e, text, 0.4) { return }
            if add, try written(e, text, was, r) { return }
        }
        guard let f = AX.element(root, kAXFocusedUIElementAttribute), CFEqual(f, e) || inside(f, e) else { throw Trouble("\(r.name.json) did not take the cursor") }
        if !add || was.isEmpty { try key("cmd+a"); if value.isEmpty { try key("delete") } } else { try key("cmd+down") }
        try type(add ? gap + value : value)
        if reads(e, text, 1.5) { return }
        if add, try written(e, text, was, r) { return }
        throw Trouble("\(r.name.json) does not show the text that was written")
    }
    /// After something was added: did it arrive, only written in the field's own way, such as in capitals? No: the old text still stands there, and it can be tried another way. Anything else is not tried twice.
    private func written(_ e: AXUIElement, _ text: String, _ was: String, _ r: Row) throws -> Bool {
        let now = AX.get(e, kAXValueAttribute) as? String ?? ""
        if now == was { return false }
        func bare(_ t: String) -> String { String(t.lowercased().filter { !$0.isWhitespace }) }          // 12.50 is not 1250
        if bare(now) == bare(text) { return true }
        throw Unsure("\(r.name.json) does not show the text as I added it")
    }
    private func inside(_ e: AXUIElement, _ outer: AXUIElement) -> Bool {
        var at = AX.element(e, kAXParentAttribute)
        for _ in 0..<8 { guard let a = at else { return false }; if CFEqual(a, outer) { return true }; at = AX.element(a, kAXParentAttribute) }
        return false
    }
    private func reads(_ e: AXUIElement, _ text: String, _ wait: Double) -> Bool {
        let end = Date().addingTimeInterval(wait), want = text.flat
        repeat {
            if let now = AX.get(e, kAXValueAttribute) as? String, now.flat == want { return true }
            Thread.sleep(forTimeInterval: 0.03)
        } while Date() < end
        return false
    }

    private func choose(_ r: Row, _ e: AXUIElement, _ value: String) throws {
        if r.value.lowercased() == value.lowercased() && !value.isEmpty { return }
        func items() -> [(AXUIElement, String)] {
            AX.elements(e, kAXChildrenAttribute).filter { AX.string($0, kAXRoleAttribute) == kAXMenuRole }.flatMap { AX.elements($0, kAXChildrenAttribute) }.map { ($0, (AX.string($0, kAXTitleAttribute) ?? "").flat) }.filter { !$0.1.isEmpty }
        }
        func close() { if let m = AX.elements(e, kAXChildrenAttribute).first { AX.perform(m, kAXCancelAction) } }
        var all = items()
        if all.isEmpty {
            // Opening it can keep the other app busy until the menu closes, so do not wait for its answer.
            DispatchQueue.global().async { AX.perform(e, kAXPressAction) }
            let end = Date().addingTimeInterval(1.2)
            while all.isEmpty && Date() < end { Thread.sleep(forTimeInterval: 0.04); all = items() }
        }
        let want = Words.joined(value)
        let hit = all.first { Words.joined($0.1) == want } ?? {
            let near = all.filter { let o = Words.joined($0.1); return !want.isEmpty && (o.hasPrefix(want) || o.count > 3 && want.hasPrefix(o) || o.count > 4 && alike(o, want) >= 0.85) }       // "wall clocks" is the Wall clock
            return near.count == 1 ? near[0] : nil
        }()
        guard let hit else {
            close()
            throw Trouble("\(r.name.json) has no option \(value.json). It has: \(all.prefix(40).map(\.1.json).joined(separator: ", "))")
        }
        // "Delete it" must not become "Delete all" by a near match, nor "Délete" the real one without a question.
        if Gate.sly(value, hit.1) { close(); throw Trouble("the option is called \(hit.1.json). Name it exactly") }
        if stopped() { close(); throw Halt() }
        AX.perform(hit.0, kAXPressAction)
        let end = Date().addingTimeInterval(1)
        while Date() < end {
            if ((AX.get(e, kAXValueAttribute) as? String) ?? AX.string(e, kAXTitleAttribute) ?? "").flat == hit.1 { return }
            Thread.sleep(forTimeInterval: 0.04)
        }
        throw Trouble("\(r.name.json) did not change to \(value.json)")
    }

    // MARK: keys. They go to this app only, so they work while it is behind another window.

    public func focus(_ r: Row) throws {
        try check(); try mine()
        guard AX.set(try element(r), kAXFocusedAttribute, kCFBooleanTrue) == .success else { throw Trouble("\(r.name.json) does not take the cursor") }
    }

    public func key(_ combo: String) throws {
        guard let c = Chord(combo), let code = Keys.code(c.key) else { throw Trouble("there is no key called \(combo.json)") }
        try check(); try mine()
        if Keys.ansi[c.key] != nil, c.mods.isDisjoint(with: [.cmd, .ctrl]) || c.key == "v" { try neverSecret() } else if c.key == "space" || c.erases { try neverSecret() }
        for down in [true, false] {
            guard let e = CGEvent(keyboardEventSource: nil, virtualKey: code, keyDown: down) else { throw Trouble("the key could not be sent") }
            e.flags = c.flags
            e.postToPid(pid)
            Thread.sleep(forTimeInterval: 0.008)
        }
        Thread.sleep(forTimeInterval: 0.03)
    }

    /// Keys go to the app, and there to the window that has the cursor. That has to be this one.
    private func mine() throws {
        guard pid != getpid() else { return }
        func here() -> Bool {
            guard let f = AX.element(root, kAXFocusedWindowAttribute) else { return true }
            return CFEqual(f, window) || inside(f, window) || inside(window, f)
        }
        if here() { return }
        AX.perform(window, kAXRaiseAction); AX.set(window, kAXMainAttribute, kCFBooleanTrue)
        for _ in 0..<10 { Thread.sleep(forTimeInterval: 0.04); if here() { return } }
        throw Trouble("another window of \(app) has the cursor")
    }
    private func neverSecret() throws {
        // The cursor may be in a password box without anybody having said so. Terp never types there.
        if let f = AX.element(root, kAXFocusedUIElementAttribute), Self.secret(f) { throw Trouble("that is a password field, and I never type in those") }
    }
    /// Is the cursor in a page? There shift and return make a new line. In a Mac text box they do what return does, which may send, and option makes the line.
    private var inPage: Bool {
        guard var at = AX.element(root, kAXFocusedUIElementAttribute) else { return isBrowser }
        for _ in 0..<40 {
            if AX.string(at, kAXRoleAttribute) == "AXWebArea" { return true }
            guard let up = AX.element(at, kAXParentAttribute) else { return false }
            at = up
        }
        return false
    }
    /// In a page, a new line in a box of one line would send the form.
    static func oneLine(_ t: String) -> String { breaks.replace(t, " ") }
    private static let breaks = Rule(#"[ \t]*[\r\n]\s*"#)
    public func type(_ text: String) throws {
        try check(); try mine(); try neverSecret()
        let single = text.contains(where: \.isNewline) && inPage && ["AXTextField", "AXComboBox"].contains(AX.element(root, kAXFocusedUIElementAttribute).flatMap { AX.string($0, kAXRoleAttribute) } ?? "")
        let text = (single ? Self.oneLine(text) : text).replacingOccurrences(of: "\r\n", with: "\n").replacingOccurrences(of: "\r", with: "\n")          // typed as it is, it would be Return
        let newLine = text.contains("\n") ? inPage ? "shift+return" : "alt+return" : ""
        for (n, line) in text.components(separatedBy: "\n").enumerated() {
            if n > 0 { try key(newLine); try neverSecret() }        // a new line, never "send"
            var rest = Array(line.utf16)[...]
            while !rest.isEmpty {
                try check(); try neverSecret()          // the cursor may move while this is typed
                var take = min(16, rest.count)
                if take < rest.count, UTF16.isLeadSurrogate(rest[rest.startIndex + take - 1]) { take -= 1 }
                let part = Array(rest.prefix(take)); rest = rest.dropFirst(take)
                for down in [true, false] {
                    guard let e = CGEvent(keyboardEventSource: nil, virtualKey: 0, keyDown: down) else { throw Trouble("the text could not be typed") }
                    e.flags = []
                    e.keyboardSetUnicodeString(stringLength: part.count, unicodeString: part)
                    e.postToPid(pid)
                }
                Thread.sleep(forTimeInterval: 0.006)
            }
        }
    }

    // MARK: what is selected

    private func holder() -> (AXUIElement, String)? {
        guard !vault, !isClosed, var at = AX.element(root, kAXFocusedUIElementAttribute), !Self.secret(at) else { return nil }
        for _ in 0..<30 {               // in a page it is often the page itself that knows
            if let t = AX.string(at, kAXSelectedTextAttribute), !t.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty { return (at, t) }
            guard let up = AX.element(at, kAXParentAttribute), AX.string(up, kAXRoleAttribute) != kAXWindowRole else { return nil }
            at = up
        }
        return nil
    }
    public var selection: String? { holder()?.1 }

    private func range(_ e: AXUIElement) -> NSRange? {
        var r = CFRange()
        guard let v = AX.get(e, kAXSelectedTextRangeAttribute), CFGetTypeID(v) == AXValueGetTypeID(), AXValueGetValue(v as! AXValue, .cfRange, &r), (0..<1 << 40).contains(r.location), (0..<1 << 40).contains(r.length) else { return nil }          // some say "not found" with the largest number there is
        return NSRange(location: r.location, length: r.length)
    }
    private func select(_ e: AXUIElement, _ at: Int, _ n: Int) -> Bool {
        var r = CFRange(location: at, length: n)
        return AXValueCreate(.cfRange, &r).map { AX.set(e, kAXSelectedTextRangeAttribute, $0) == .success } ?? false
    }
    private func has(_ e: AXUIElement) -> Bool { AX.element(root, kAXFocusedUIElementAttribute).map { CFEqual($0, e) || inside($0, e) } ?? false }

    public func replace(_ text: String) throws -> () throws -> Void {
        try check(); try mine(); try neverSecret()
        guard let (e, old) = holder() else { throw Trouble("nothing is selected") }
        func all() -> NSString? { AX.get(e, kAXValueAttribute) as? NSString }
        func put(_ t: String) throws {
            if AX.settable(e, kAXSelectedTextAttribute), AX.set(e, kAXSelectedTextAttribute, t as CFString) == .success { return }
            guard has(e) else { throw Trouble("the cursor went somewhere else") }
            if t.isEmpty { try key("delete") } else { try type(t) }
        }
        let n = (old as NSString).length
        guard AX.settable(e, kAXValueAttribute) || AX.settable(e, kAXSelectedTextAttribute), let r = range(e), r.length == n, let was = all(), r.location + n <= was.length, was.substring(with: NSRange(location: r.location, length: n)) == old else { throw Trouble("the selected text can't be changed here") }
        // With a little of what stands before and after it, so that it is this place and no other that looks the same.
        let from = max(0, r.location - 40), left = was.substring(with: NSRange(location: from, length: r.location - from)), right = was.substring(with: NSRange(location: r.location + n, length: min(40, was.length - r.location - n)))
        func stands(_ t: String) -> Bool { let whole = left + t + right, k = (whole as NSString).length; return all().map { from + k <= $0.length && $0.substring(with: NSRange(location: from, length: k)) == whole } ?? false }
        func waits(_ t: String, _ long: Int) -> Bool { for _ in 0..<30 { if stands(t), all()?.length == long { return true }; Thread.sleep(forTimeInterval: 0.03) }; return false }
        let k = (text as NSString).length
        try put(text)
        guard waits(text, was.length - n + k) else { throw Unsure("\(app) does not show the new text as I wrote it") }
        return { [self] in
            try check(); try mine(); try neverSecret()
            guard stands(text), let now = all()?.length else { throw Trouble("that text was changed since I wrote it, so I left it alone") }
            AX.set(e, kAXFocusedAttribute, kCFBooleanTrue)
            guard has(e), select(e, r.location, k) else { throw Trouble("the old text could not be put back") }
            try put(old)
            guard waits(old, now - k + n) else { throw Unsure("the window does not show the old text") }
        }
    }

    /// What was typed last goes away again, if it still stands right before the cursor.
    public func retract(_ text: String) throws {
        try check(); try mine(); try neverSecret()
        guard let e = AX.element(root, kAXFocusedUIElementAttribute), let r = range(e), r.length == 0, let all = AX.get(e, kAXValueAttribute) as? NSString else { throw Trouble("I can't see what stands before the cursor here, so I left it alone") }
        for t in [text, text.trimmingCharacters(in: .whitespaces)] {
            let n = (t as NSString).length
            guard n > 0, r.location >= n, r.location <= all.length, all.substring(with: NSRange(location: r.location - n, length: n)) == t else { continue }
            let from = r.location - n
            if select(e, from, n) {          // one Delete, and only for exactly these words
                var sure = false
                for _ in 0..<15 where !sure { if let now = range(e), now.location == from, now.length == n { sure = true } else { Thread.sleep(forTimeInterval: 0.02) } }
                guard sure else { _ = select(e, r.location, 0); throw Trouble("I could not mark what I wrote, so I left it alone") }
                try key("delete")
            } else { for _ in t { try check(); try key("delete") } }
            for _ in 0..<30 { if (AX.get(e, kAXValueAttribute) as? NSString)?.length == all.length - n { return }; Thread.sleep(forTimeInterval: 0.03) }
            throw Unsure("\(app) does not show that it is gone")
        }
        throw Trouble("something else stands before the cursor now, so I left it alone")
    }

    public func twin() -> Screen { AXScreen(pid: pid, window: window, key: key, closed: closed) }

    // MARK: scrolling

    /// A page in a browser, or in an app made of one. `off`: what is in it, but not in sight.
    private struct Page { var area: CGRect, off: [(e: AXUIElement, at: CGRect)] }
    private var page: Page?

    /// Never says it scrolled when nothing moved: browsers silently drop a turn of the wheel that is sent to them.
    public func scroll(_ to: String) throws {
        try check()
        let creep = to.hasPrefix("creep"), up = to.hasSuffix("up") || to == "top", far = to == "top" || to == "bottom"
        func now() -> (AXUIElement?, Page?) { lock.withLock { (scroller, page) } }          // somebody else may be reading this window
        var (pane, leaf) = now()
        if pane == nil && leaf == nil || !creep && (isBrowser || leaf != nil) { try read(); (pane, leaf) = now() }
        // The scroll bar, unless it belongs to something beside the page.
        if let s = pane, leaf.map({ l in AX.frame(s).map { let i = $0.intersection(l.area); return !i.isNull && i.width * i.height > 0.8 * l.area.width * l.area.height } ?? false }) ?? true,
           let bar = AX.element(s, kAXVerticalScrollBarAttribute), let now = (AX.get(bar, kAXValueAttribute) as? NSNumber)?.doubleValue {
            var part = 0.25
            if let doc = AX.elements(s, kAXContentsAttribute).first.flatMap(AX.frame) ?? AX.elements(s, kAXChildrenAttribute).first.flatMap(AX.frame), let port = AX.frame(s), doc.height > port.height { part = port.height * 0.85 / (doc.height - port.height) }
            if creep { part *= 0.006 }
            let aim = far ? up ? 0 : 1 : min(1, max(0, now + (up ? -part : part)))
            if AX.set(bar, kAXValueAttribute, aim as CFNumber) == .success { return }
        }
        if creep { return try crawl(up) }
        let before = marks()
        if turn(up, far, before) {
            if far { for _ in 0..<5 { try check(); try read(); if !turn(up, true, marks()) { break } } }
            return
        }
        try check()
        if !far, wheel(up, Int32(max(200, frame.height * 0.7))), moved(before) { return }
        if focused()?.kind.holdsText != true {
            try key(far ? up ? "cmd+up" : "cmd+down" : up ? "pageup" : "pagedown")
            if moved(before) { return }
        }
        guard before.isEmpty else { throw Trouble(up ? "nothing moved, so this may be the top already" : "nothing moved, so this may be the end already") }
        roll(up, Int32(max(200, frame.height * 0.7)))?.postToPid(pid)
        throw Unsure("I can't see whether \(app) scrolled")
    }

    /// A few things in sight, and where they are. If one of them is somewhere else later, the window has moved.
    private func marks() -> [(e: AXUIElement, at: CGRect)] {
        let (all, area) = lock.withLock { (rows.compactMap { r in elements[r.id].map { ($0, r) } }, page?.area) }
        let there = all.filter { area == nil || $0.1.web }
        return stride(from: 0, to: there.count, by: max(1, there.count / 8)).compactMap { i in AX.frame(there[i].0).map { (there[i].0, $0) } }
    }
    private func moved(_ was: [(e: AXUIElement, at: CGRect)], _ wait: Double = 0.7) -> Bool {
        guard !was.isEmpty else { return false }
        let end = Date().addingTimeInterval(wait)
        repeat {
            for m in was { if let f = AX.frame(m.e), abs(f.minY - m.at.minY) > 5 { return true } }
            Thread.sleep(forTimeInterval: 0.04)
        } while Date() < end && !stopped()
        return false
    }

    /// Asks the page to show something that is about a page further on. This is how screen readers do it, and it works behind other windows, too.
    private func turn(_ up: Bool, _ far: Bool, _ was: [(e: AXUIElement, at: CGRect)]) -> Bool {
        guard let p = lock.withLock({ page }), p.area.height > 40 else { return false }
        let ahead = p.off.filter { up ? $0.at.midY < p.area.minY : $0.at.midY > p.area.maxY }
        guard !ahead.isEmpty else { return false }
        let aim = p.area.midY + (up ? -1 : 1) * p.area.height * 0.8
        let to = far ? ahead.max { abs($0.at.midY - aim) < abs($1.at.midY - aim) }! : ahead.min { abs($0.at.midY - aim) < abs($1.at.midY - aim) }!
        var e = to.e, at = to.at
        for _ in 0..<8 where at.height > p.area.height * 0.5 {          // a whole article: something in it
            let kids = AX.elements(e, kAXChildrenAttribute).prefix(60).compactMap { k in AX.frame(k).map { (k, $0) } }.filter { $0.1.height > 1 && (up ? $0.1.midY < p.area.minY : $0.1.midY > p.area.maxY) }
            guard let k = far ? kids.max(by: { abs($0.1.midY - aim) < abs($1.1.midY - aim) }) : kids.min(by: { abs($0.1.midY - aim) < abs($1.1.midY - aim) }) else { break }
            (e, at) = k
        }
        AX.perform(e, "AXScrollToVisible")
        return moved(was)
    }

    private func roll(_ up: Bool, _ n: Int32) -> CGEvent? {
        let e = CGEvent(scrollWheelEvent2Source: nil, units: .pixel, wheelCount: 1, wheel1: up ? n : -n, wheel2: 0, wheel3: 0)
        e?.location = CGPoint(x: frame.midX, y: frame.midY)
        return e
    }
    /// A real turn of the wheel goes to whatever lies under the mouse. So only if that is this window.
    private func wheel(_ up: Bool, _ n: Int32) -> Bool {
        guard pid != getpid(), let at = CGEvent(source: nil)?.location, frame.contains(at) else { return false }
        var hit: AXUIElement?, owner: pid_t = 0
        AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(at.x), Float(at.y), &hit)
        guard let hit, AXUIElementGetPid(hit, &owner) == .success, owner == pid, AX.element(hit, kAXWindowAttribute).map({ CFEqual($0, window) }) ?? false, let e = roll(up, n) else { return false }
        e.location = at
        e.post(tap: .cghidEventTap)
        return true
    }
    /// A page without a scroll bar, a little at a time: with the wheel while the mouse is over it, otherwise a part of the page every few seconds.
    @Locked private var crawled = Date.distantPast
    private func crawl(_ up: Bool) throws {
        if wheel(up, 3) { return }
        guard Date().timeIntervalSince(crawled) > 3 else { return }
        try read(); let before = marks()
        if !turn(up, false, before) { try key(up ? "pageup" : "pagedown"); if !moved(before) { throw Trouble("nothing moves any more") } }
        crawled = Date()
    }

    // MARK: menus

    private func titled(_ e: AXUIElement) -> String { (AX.string(e, kAXTitleAttribute) ?? "").flat }
    private func below(_ e: AXUIElement) -> [AXUIElement] { AX.elements(e, kAXChildrenAttribute).flatMap { AX.string($0, kAXRoleAttribute) == kAXMenuRole ? AX.elements($0, kAXChildrenAttribute) : [$0] } }

    private static let asked = [kAXTitleAttribute, kAXChildrenAttribute, kAXMenuItemCmdCharAttribute, kAXMenuItemCmdModifiersAttribute, kAXMenuItemCmdVirtualKeyAttribute, kAXRoleAttribute]
    /// The shortcut of a menu command. The modifiers are what macOS calls them: command is there unless the 8 is set.
    static func shortcut(_ char: String?, _ mods: Int, _ code: Int?) -> Chord? {
        var m: Set<Chord.Mod> = mods & 8 == 0 ? [.cmd] : []
        if mods & 1 != 0 { m.insert(.shift) }; if mods & 2 != 0 { m.insert(.alt) }; if mods & 4 != 0 { m.insert(.ctrl) }
        if let c = char?.lowercased(), !c.isEmpty {
            if let k = ["\r": "return", "\u{3}": "return", "\u{8}": "delete", "\u{7f}": "delete", "\u{1b}": "escape", " ": "space", "\t": "tab"][c] { return Chord(m, k) }
            if Keys.ansi[c] != nil { return Chord(m, c) }
        }
        return code.flatMap { n in Keys.fixed.first { Int($0.value) == n && n != 0 }?.key }.map { Chord(m, $0) }
    }
    private func readMenus() {
        lock.lock(); defer { lock.unlock() }
        if menus != nil, Date().timeIntervalSince(menusAt) < 30 { return }
        guard !vault, let bar = AX.element(root, kAXMenuBarAttribute) else { return }
        var out: [[String]] = [], keys: [(Chord, [String])] = []
        let end = Date().addingTimeInterval(0.8)
        func item(_ e: AXUIElement, _ path: [String]) {
            guard Date() < end, out.count < 700, let v = AX.many(e, Self.asked), v.count == Self.asked.count else { return }
            let name = (v[0] as? String ?? "").flat
            guard !name.isEmpty else { return }
            let kids = (v[1] as? [AXUIElement] ?? []).flatMap { AX.elements($0, kAXChildrenAttribute) }
            if kids.isEmpty || path.count > 1 {
                out.append(path + [name])
                if let c = Self.shortcut(v[2] as? String, (v[3] as? NSNumber)?.intValue ?? 0, (v[4] as? NSNumber)?.intValue) { keys.append((c, path + [name])) }
            } else { kids.prefix(30).forEach { item($0, path + [name]) } }
        }
        for top in AX.elements(bar, kAXChildrenAttribute).dropFirst() {          // not the Apple menu: shutting down is not for here
            let name = titled(top)
            below(top).forEach { item($0, [name]) }
        }
        // An unfinished list would take a shortcut for unknown. It is made again soon.
        menus = out; shortcuts = keys; menusAt = Date() < end && out.count < 700 ? Date() : Date().addingTimeInterval(-27)
    }
    /// Every command in the menu bar, as full paths. Nothing has to be opened for this.
    public func menuCommands() -> [[String]] {
        if isClosed { return [] }
        readMenus()
        let all = lock.withLock { menus ?? [] }
        return closed.isEmpty ? all : all.filter { !$0.dropFirst().contains(where: closed.names) }          // the History and Window menus name pages
    }
    /// What this shortcut does in this app: the menu command, with its path.
    public func command(_ c: Chord) -> [String]? { readMenus(); return lock.withLock { shortcuts.first { $0.0 == c }?.1 } }
    public func shortcut(_ path: [String]) -> String? { readMenus(); return lock.withLock { shortcuts.first { $0.1 == path }?.0.signs } }
    public func spot(_ path: [String]) -> (at: CGRect, name: String, last: Bool)? {
        guard let bar = AX.element(root, kAXMenuBarAttribute) else { return nil }
        var level = AX.elements(bar, kAXChildrenAttribute), out: (CGRect, String, Bool)?
        for (i, name) in path.enumerated() {
            guard let e = level.first(where: { titled($0) == name }), let f = AX.frame(e), f.width > 1, f.height > 1 else { break }
            out = (f, name, i == path.count - 1)
            guard AX.get(e, kAXSelectedAttribute) as? Bool == true else { break }          // that menu is not open
            level = below(e)
        }
        return out
    }

    private func only(_ all: [AXUIElement]) -> AXUIElement? { all.count == 1 ? all[0] : nil }
    public func menu(_ path: [String]) throws {
        guard path.count > 1, let bar = AX.element(root, kAXMenuBarAttribute) else { throw Trouble("give the full path of the menu command") }
        var level = Array(AX.elements(bar, kAXChildrenAttribute).dropFirst()), at: AXUIElement?
        for name in path {
            let want = Words.joined(name)
            guard let hit = level.first(where: { titled($0) == name }) ?? only(level.filter { !want.isEmpty && Words.joined(titled($0)) == want }) else { throw Trouble("there is no menu command \(name.json) there") }
            if titled(hit) != name, Gate.sly(name, titled(hit)) { throw Trouble("the menu command is called \(titled(hit).json). Name it exactly") }
            at = hit; level = below(hit)
        }
        guard let at else { return }
        try check(); try mine()
        if Words.clean(path.last!).contains("paste") { try neverSecret() }
        guard AX.get(at, kAXEnabledAttribute) as? Bool ?? true else { throw Trouble("the menu command \(path.last!.json) is greyed out right now") }
        let got = AX.perform(at, kAXPressAction)
        lock.withLock { menus = nil }           // "Show Sidebar" may be "Hide Sidebar" now
        if got == .failure { throw Unsure("\(app) reported a problem with the menu command \(path.last!.json)") }
        guard [.success, .cannotComplete].contains(got) else { throw Trouble("the menu command \(path.last!.json) could not be chosen") }
    }

    // MARK: the window itself

    public var place: CGRect? { AX.frame(window) }
    public func move(to r: CGRect) throws {
        AX.move(window, to: r)
        let got = AX.frame(window) ?? .zero
        // Many windows have a smallest or largest size, but they have to end up in that place.
        if abs(got.minX - r.minX) > 40 || abs(got.minY - r.minY) > 40 { throw Trouble("that window does not let itself be moved") }
    }
    private var before: CGRect?
    public func window(_ act: String) throws {
        // The part of each screen that is not menu bar or Dock, counted from the top left.
        let all = onMain { () -> [(whole: CGRect, free: CGRect)] in
            let top = NSScreen.screens.first?.frame.height ?? 0, flip = { (f: CGRect) in CGRect(x: f.minX, y: top - f.maxY, width: f.width, height: f.height) }
            return NSScreen.screens.map { (flip($0.frame), flip($0.visibleFrame)) }
        }
        let now = AX.frame(window) ?? frame
        guard let a = all.max(by: { $0.whole.intersection(now).size.area < $1.whole.intersection(now).size.area })?.free else { throw Trouble("there is no screen") }
        func put(_ r: CGRect) throws {
            before = now
            try move(to: r)
        }
        switch act {
        case "minimize": guard AX.set(window, kAXMinimizedAttribute, kCFBooleanTrue) == .success else { throw Trouble("that window cannot be minimized") }
        case "maximize": try put(a)
        case "restore": if let b = before { try move(to: b) } else { throw Trouble("I did not move that window") }
        case "left half": try put(CGRect(x: a.minX, y: a.minY, width: a.width / 2, height: a.height))
        case "right half": try put(CGRect(x: a.midX, y: a.minY, width: a.width / 2, height: a.height))
        case "left third", "left two thirds", "right third", "right two thirds":
            let w = (a.width * (act.hasSuffix("two thirds") ? 2 : 1) / 3).rounded()
            try put(CGRect(x: act.hasPrefix("left") ? a.minX : a.maxX - w, y: a.minY, width: w, height: a.height))
        case "other screen":
            guard all.count > 1, let i = all.firstIndex(where: { $0.free == a }) else { throw Trouble("there is only one screen") }
            let o = all[(i + 1) % all.count].free               // with three, it goes round
            let z = CGSize(width: min(now.width, o.width), height: min(now.height, o.height))
            func along(_ v: CGFloat, _ free: CGFloat, _ room: CGFloat) -> CGFloat { free > 1 ? min(1, max(0, v / free)) * room : 0 }      // as far from the edges as before
            try put(CGRect(x: o.minX + along(now.minX - a.minX, a.width - now.width, o.width - z.width), y: o.minY + along(now.minY - a.minY, a.height - now.height, o.height - z.height), width: z.width, height: z.height))
        case "full screen", "leave full screen":
            guard AX.set(window, "AXFullScreen", act == "full screen" ? kCFBooleanTrue : kCFBooleanFalse) == .success else { throw Trouble("that window cannot go full screen") }
        case "close":
            guard let b = AX.element(window, kAXCloseButtonAttribute) else { throw Trouble("that window has no close button") }
            guard [.success, .cannotComplete].contains(AX.perform(b, kAXPressAction)) else { throw Trouble("that window did not close") }
        default: throw Trouble("I can't do \(act.json) with a window")
        }
    }
    public func touch(_ t: Touch) throws { try check(); try mine(); try Front.touch(t, pid, app, closed, check) }
    public func called(_ at: CGPoint) -> String? {
        // First what lies on top there now, which may be a sheet over the rows.
        (pid == getpid() ? nil : Front.name(at)) ?? rows.filter { ($0.kind.pressable || $0.kind.holdsText) && $0.frame.contains(at) }.min { $0.frame.size.area < $1.frame.size.area }?.name
    }
    public func raise() {
        AX.perform(window, kAXRaiseAction)
        AX.set(window, kAXMinimizedAttribute, kCFBooleanFalse)
        NSRunningApplication(processIdentifier: pid)?.activate()
    }
}
/// For the parts of AppKit that belong to the main thread.
func onMain<T>(_ f: () -> T) -> T { Thread.isMainThread ? f() : DispatchQueue.main.sync(execute: f) }
extension CGSize { var area: CGFloat { width * height } }
