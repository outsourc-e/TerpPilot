import AppKit
import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

// The real mouse and keys, pictures, playing, and commands.

private final class Notes: @unchecked Sendable { private let lock = NSLock(); private var a: [String] = []; var all: [String] { lock.withLock { a } }; func add(_ s: String) { lock.withLock { a.append(s) } } }
private let room = CGRect(x: 100, y: 200, width: 800, height: 600)
private func see(_ words: [(String, Double, Double)], _ shade: UInt8 = 0) -> Sight { Sight(image: Data([1]), lines: words.map { Sight.Line($0.0, CGRect(x: room.minX + $0.1 / 1000 * room.width - 30, y: room.minY + $0.2 / 1000 * room.height - 10, width: 60, height: 20)) }, frame: room, small: [shade, shade]) }
private func blank() -> Fake { let s = Fake([]); s.app = "Chess"; s.bundle = "test.chess"; s.title = "Game"; s.place = room; return s }

@Suite struct Places {
    private func touch(_ j: String, _ g: Sight? = see([]), _ now: CGRect = room) throws -> Touch { try Pilot.touch(Step.parse(j)!, g, now) }
    @Test func count() throws {
        #expect(try touch(#"{"do":"point","x":500,"y":250}"#) == .click(CGPoint(x: 500, y: 350), right: false, times: 1, seconds: 0.05))
        #expect(try touch(#"{"do":"point","at":[0,1000],"how":"double"}"#) == .click(CGPoint(x: 100, y: 800), right: false, times: 2, seconds: 0.05))
        #expect(try touch(#"{"do":"point","x":500,"y":250}"#, see([]), room.offsetBy(dx: 40, dy: 0)) == .click(CGPoint(x: 540, y: 350), right: false, times: 1, seconds: 0.05))          // the window was moved meanwhile
        #expect(try touch(#"{"do":"drag","from":[0,0],"to":[1000,1000]}"#).places == [CGPoint(x: 100, y: 200), CGPoint(x: 900, y: 800)])
        #expect(try touch(#"{"do":"drag","path":[[0,0],[500,0],[500,500]],"seconds":2}"#).places.count == 3)
        #expect(try touch(#"{"do":"hold","keys":"W + shift","seconds":2}"#) == .hold(["w", "shift"], seconds: 2))
    }
    @Test(arguments: [#"{"do":"point","x":1200,"y":10}"#, #"{"do":"point"}"#, #"{"do":"point","x":5,"y":5,"how":"lick"}"#, #"{"do":"drag","from":[1,1]}"#, #"{"do":"hold","keys":"warp"}"#, #"{"do":"hold","keys":""}"#]) func nonsense(_ j: String) { #expect(throws: Trouble.self) { try touch(j) } }
    @Test func notWithoutLooking() {
        #expect(throws: Trouble.self) { try touch(#"{"do":"point","x":5,"y":5}"#, nil) }
        #expect(throws: Trouble.self) { try touch(#"{"do":"point","x":5,"y":5}"#, see([]), CGRect(x: 0, y: 0, width: 400, height: 600)) }          // another size
    }
}

@Suite struct WhatIsThere {
    @Test(arguments: ["Buy hints", "the Buy button", "Place order", "Delete account", "Send gift", "Send", "Move to Trash", "Reply"]) func inAGame(_ t: String) { #expect(Gate.reach([t], on: "", playing: true) != nil && Gate.reach([], on: t, playing: true) != nil) }
    @Test(arguments: ["Attack", "Call", "Run", "Trade", "Block", "Leave the cave", "New game", "7", "Discard"]) func aMove(_ t: String) { #expect(Gate.reach([t], on: t, playing: true) == nil) }
    @Test(arguments: ["Proceed to Checkout", "Confirm Purchase", "Save and Send", "Yes, Delete Account", "Cancel Delete", "Place your order right now"]) func whereverItStands(_ t: String) { #expect(Gate.reach([t], on: "blue button", playing: false) != nil) }
    @Test(arguments: ["100 Gems ($9.99)", "4,99 €", "Kaufen", "購入", "Delete my account", "Reset your progress"]) func shops(_ t: String) { #expect(Gate.reach([t], on: "", playing: true) != nil) }
    @Test func anOkInADialog() { #expect(Gate.reach(["OK"], on: "OK", playing: false, dialog: ["This will permanently erase the disk"]) != nil && Gate.reach(["Cancel"], on: "Cancel", playing: false, dialog: ["This will permanently erase the disk"]) == nil) }
    @Test func commandsAreShownAsTheyRun() { #expect(Gate.grave(Step(["do": "run", "command": "# tidy up\nrm -rf x"])) == "Run this command:\n# tidy up\nrm -rf x\n" + Gate.printed) }
    @Test func elsewhere() {
        #expect(Gate.reach([], on: "the send icon", playing: false) != nil && Gate.reach(["Post"], on: "blue button", playing: false) != nil && Gate.reach([], on: "a post button", playing: false) != nil)
        #expect(Gate.reach(["Pencil"], on: "the red pencil", playing: false) == nil)
    }
    @Test func commands() {
        #expect(Gate.grave(Step(["do": "run", "command": "ls\nrm x"]))?.contains("rm x") == true)
        for a in ["restart", "Shut Down", "log out", "empty trash", "wifi off", "sleep"] { #expect(Gate.grave(Step(["do": "pc", "act": a])) != nil, "\(a)") }
        #expect(Gate.grave(Step(["do": "pc", "act": "louder"])) == nil)
    }
}

@Suite(.serialized) struct RealKeys {
    private func made(_ t: Touch, stopAfter: Int? = nil) -> [CGEvent] {
        let old = Fingers.post; defer { Fingers.post = old }
        var all: [CGEvent] = []; Fingers.post = { all.append($0.copy()!) }
        try? Fingers.do(t) { if let n = stopAfter, all.count >= n { throw Halt() } }
        return all
    }
    @Test func everythingComesUpAgain() {
        for (t, stop) in [(Touch.hold(["w", "shift"], seconds: 5), 2), (.click(.zero, right: false, times: 1, seconds: 5), 3), (.drag([.zero, CGPoint(x: 90, y: 0)], seconds: 5, right: false), 6), (.hold(["shift", "w"], seconds: 5), 1)] {
            let all = made(t, stopAfter: stop)
            func count(_ k: CGEventType) -> Int { all.filter { $0.type == k }.count }
            #expect(count(.keyDown) == count(.keyUp) && count(.leftMouseDown) == count(.leftMouseUp), "\(t)")
            #expect(all.filter { $0.type == CGEventType.flagsChanged }.last?.flags.contains(.maskShift) != true)
            #expect(all.allSatisfy { $0.getIntegerValueField(.eventSourceUserData) == Fingers.mark })
        }
    }
    /// What the helper would let go of if Terp ended after so many events.
    @Test func theHelperKnowsWhatIsDown() {
        func down(_ t: Touch, _ n: Int) -> [String] { var h = Grip.Held(); made(t).prefix(n).compactMap(Grip.line).forEach { h.hear($0) }; return h.keys }
        #expect(down(.hold(["w", "shift"], seconds: 0.05), 1) == ["k56"] && down(.hold(["w", "shift"], seconds: 0.05), 2) == ["k56", "k13"] && down(.hold(["w", "shift"], seconds: 0.05), 99) == [])
        #expect(down(.click(.zero, right: true, times: 1, seconds: 0), 3) == ["b1"] && down(.click(.zero, right: true, times: 1, seconds: 0), 99) == [] && down(.drag([.zero, CGPoint(x: 9, y: 9)], seconds: 0.1, right: false), 4) == ["b0"])
        var h = Grip.Held(); ["+k56", "+k13", "+b0", "junk", "+"].forEach { h.hear($0) }
        #expect(h.release.map(\.type) == [.leftMouseUp, .keyUp, .flagsChanged] && h.release.allSatisfy { !$0.flags.contains(.maskShift) })
    }
    @Test func shiftIsHeldBeside() {
        let all = made(.hold(["w", "shift"], seconds: 0.05)); #expect(all.map(\.type) == [.flagsChanged, .keyDown, .keyUp, .flagsChanged]); #expect(all[1].flags.contains(.maskShift))
    }
    @Test func twiceIsDouble() { #expect(made(.click(.zero, right: true, times: 2, seconds: 0)).filter { $0.type == .rightMouseDown }.map { $0.getIntegerValueField(.mouseEventClickState) } == [1, 2]) }
    @Test func turning() { let all = made(.turn(dx: 100, dy: -30)); #expect(all.map { $0.getIntegerValueField(.mouseEventDeltaX) }.reduce(0, +) == 100 && all.map { $0.getIntegerValueField(.mouseEventDeltaY) }.reduce(0, +) == -30) }
    @Test func names() { #expect(Fingers.keys("ArrowLeft") == ["left"] && Fingers.keys("space") == ["space"] && Fingers.keys("Enter") == ["return"] && Fingers.keys("w a s d q e") == nil) }
}

@Suite struct ByPicture {
    @Test func looksPressesAndProves() async {
        let s = blank(); var on = false; s.onTouch = { _, _ in on = true }
        let (p, b) = pilot(Desk(s), [#"{"do":"point","x":500,"y":500,"on":"the lamp"}"# + "\n" + #"{"do":"done","expect":[{"shows":"Lamp on"}],"say":"The lamp is on."}"#])
        p.sight = { _ in see([(on ? "Lamp on" : "Lamp off", 500, 500)], on ? 200 : 0) }
        let o = await p.run("switch on the lamp")
        #expect(o?.status == .done && s.touched.count == 1 && b.asked[0].contains(#""Lamp off" at 500,500"#))          // a window that tells nothing is looked at without being asked to
    }
    @Test func nothingChanged() async {
        let s = blank(), l = #"{"do":"point","x":500,"y":500,"on":"the lamp"}"# + "\n" + #"{"do":"done","expect":[{"changed":0}]}"#, (p, _) = pilot(Desk(s), [l, l, l, l])
        p.sight = { _ in see([("Lamp", 500, 500)]) }; let o = await p.run("switch on the lamp"); #expect(o?.status == .unproven)
    }
    @Test func asksAndDropsAYesThatCameTooLate() async {
        for changes in [false, true] {
            let s = blank(), (p, _) = pilot(Desk(s), [#"{"do":"point","x":500,"y":500,"on":"button"}"#]), n = Notes()
            p.sight = { _ in see([(n.all.isEmpty || !changes ? "Delete" : "Buy", 500, 500)]) }; p.approve = { n.add($0); return true }
            _ = await p.run("clean this up"); #expect(n.all.first == "Delete" && s.touched.isEmpty == changes)
        }
    }
    @Test func theUserSaidNotTo() async {
        let s = blank(), (p, _) = pilot(Desk(s), [#"{"do":"point","x":500,"y":500,"on":"Send"}"#]); p.sight = { _ in see([("Send", 500, 500)]) }; p.approve = { _ in true }
        _ = await p.run("draw a cat but don't send it"); #expect(s.touched.isEmpty)
    }
    @Test func aMovedWindowIsStillRead() async {
        let s = blank(), (p, _) = pilot(Desk(s), [#"{"do":"see"}"#, #"{"do":"point","x":500,"y":500,"on":"button"}"#]), n = Notes(); p.sight = { _ in let g = see([("Delete", 500, 500)]); s.place = room.offsetBy(dx: 300, dy: 90); return g }; p.approve = { n.add($0); return false }
        _ = await p.run("clean this up"); #expect(n.all == ["Delete"] && s.touched.isEmpty)
    }
    @Test func aMissIsNoSuccess() async {
        for check in [#"{"changed":0}"#, #"{"gone":"Lamp"}"#] {
            let s = Fake(form); s.place = room; let l = #"{"do":"point","x":500,"y":500,"on":"the lamp"}"# + "\n" + #"{"do":"done","expect":["# + check + "]}", (p, _) = pilot(Desk(s), [#"{"do":"see"}"#, l, l, l, l, l])
            p.sight = { _ in see([("Lamp", 500, 500)]) }; let o = await p.run("switch on the lamp"); #expect(o?.status != .done, "\(check)")
        }
    }
    @Test func notSentWithKeysEither() async {
        let s = blank(), (p, _) = pilot(Desk(s), [#"{"do":"hold","keys":"return"}"#]); p.sight = { _ in see([]) }; p.approve = { _ in true }; _ = await p.run("write hello but don't send it"); #expect(s.touched.isEmpty)
        let t = blank(), (q, _) = pilot(Desk(t), [#"{"do":"point","x":500,"y":500,"on":"the blue button"}"#]); q.sight = { _ in see([("Send", 500, 500)]) }; q.approve = { _ in true }; _ = await q.run("write hello but don't send it"); #expect(t.touched.isEmpty)
    }
    @Test func withoutPermission() async {
        let s = blank(), (p, b) = pilot(Desk(s), [#"{"do":"see"}"#, #"{"do":"fail","say":"Switch it on."}"#]); let o = await p.run("draw a cat"); #expect(o?.status == .fail && b.asked.last?.contains("Screen Recording") == true)
    }
    @Test func keysAreJudgedAsAlways() async {
        let s = blank(), (p, _) = pilot(Desk(s), [#"{"do":"hold","keys":"cmd+q"}"#]), n = Notes(); p.sight = { _ in see([]) }; p.approve = { n.add($0); return false }
        let o = await p.run("make it go away"); #expect(o?.status == .declined && s.touched.isEmpty && n.all.count == 1)
    }
    @Test func aWatchIsEnough() async {
        for end in ["", "\n" + #"{"do":"look"}"#, "\n" + #"{"do":"see"}"#] { let s = Fake(form), (p, b) = pilot(Desk(s), [#"{"do":"watch","shows":"Order shipped"}"# + end]); let o = await p.run("tell me when the order is shipped"); #expect(o?.status == .done && b.asked.count == 1, "\(end)") }
    }
    @Test func laterMeansNotNow() async { let s = blank(), (p, _) = pilot(Desk(s), [#"{"do":"run","command":"ls"}"#, #"{"do":"hold","keys":"w"}"#, #"{"do":"ask","say":"What?"}"#]); p.sight = { _ in see([]) }; _ = await p.run("tell me when the download is finished"); #expect(s.touched.isEmpty) }
}

@Suite struct Playing {
    private let go = #"{"do":"play","how":"win"}"#
    @Test func untilItIsOver() async {
        let s = blank(); var n = 0; s.onTouch = { _, _ in n += 1 }
        let (p, b) = pilot(Desk(s), [go, #"{"do":"note","text":"three presses win"}"# + "\n" + #"{"do":"key","keys":"space"}"#, #"{"do":"point","x":10,"y":10,"on":"Attack"}"# + "\n" + #"{"do":"done","say":"won"}"#, #"{"do":"key","keys":"left"}"#, #"{"do":"done","say":"I won."}"#])
        p.sight = { _ in see([("Score \(n)", 500, 100)], UInt8(n * 40)) }; p.approve = { _ in Issue.record("asked"); return false }
        let o = await p.run("play this game for me")
        #expect(o?.status == .done && o?.say == "I won." && s.touched.count == 3)          // "done" beside a move does not count: first it looks
        #expect(b.asked[2].contains("three presses win") && b.asked[1].contains("You are now playing") && !b.asked[2].contains("You are now playing"))
    }
    @Test func moneyIsNoMove() async {
        let s = blank(), n = Notes(), (p, _) = pilot(Desk(s), [go, #"{"do":"point","x":500,"y":500,"on":"continue"}"#]); p.sight = { _ in see([("Buy 100 gems", 500, 500)]) }; p.approve = { n.add($0); return false }
        let o = await p.run("play this game for me"); #expect(o?.status == .declined && s.touched.isEmpty && n.all == ["Buy 100 gems"])
    }
    @Test func onlyInThatWindow() async {
        let s = blank(), d = Desk(s), other = Fake(form); other.key = 9; other.app = "Mail"; other.bundle = "test.mail"; s.onTouch = { _, _ in d.front = other }
        let (p, _) = pilot(d, [go, #"{"do":"key","keys":"left"}"# + "\n" + #"{"do":"key","keys":"right"}"#]); p.sight = { _ in see([("x", 1, 1)]) }
        let o = await p.run("play this game for me"); #expect(o?.status == .stopped && s.touched.count == 1 && other.touched.isEmpty)
    }
    @Test func notInAnotherBrowserWindow() async {
        let s = blank(), d = Desk(s), bank = blank(); s.isBrowser = true; bank.isBrowser = true; bank.key = 9; s.onTouch = { _, _ in d.front = bank }
        let (p, _) = pilot(d, [go, #"{"do":"key","keys":"left"}"#, #"{"do":"key","keys":"left"}"#]); p.sight = { _ in see([("x", 1, 1)]) }
        let o = await p.run("play this game for me"); #expect(o?.status == .stopped && bank.touched.isEmpty)
    }
    @Test func waitingIsNotLooking() async {
        let s = blank(), (p, b) = pilot(Desk(s), [go, #"{"do":"wait","seconds":0.1}"# + "\n" + #"{"do":"done","say":"won"}"#, #"{"do":"done","say":"won now"}"#]); p.sight = { _ in see([("x", 1, 1)]) }
        let o = await p.run("play this game for me"); #expect(o?.say == "won now" && b.asked.count == 3)
    }
    @Test func neverInATerminal() async { let s = blank(); s.bundle = "com.apple.Terminal"; let (p, _) = pilot(Desk(s), [go]); p.sight = { _ in see([("$", 1, 1)]) }; let o = await p.run("play this game for me"); #expect(o?.status == .fail && s.touched.isEmpty) }
    @Test func isToldToPlayOn() async {
        let s = blank(), (p, b) = pilot(Desk(s), [#"{"do":"point","x":5,"y":5,"on":"tile 1"}"# + "\n" + #"{"do":"see"}"#, go, #"{"do":"done","say":"won"}"#]); p.sight = { _ in see([("x", 5, 5)]) }
        let o = await p.run("play this game for me"); #expect(o?.say == "won" && b.asked[1].contains("you have begun") && b.asked[2].contains("You are now playing"))
    }
    @Test func onlyTheUserStartsIt() async {
        for (goal, bundle) in [("summarize this page", "test.browser"), ("play some lofi", "test.browser"), ("play this game for me", "com.apple.mail"), ("play this game for me", "com.tinyspeck.slackmacgap")] {
            let s = blank(); s.bundle = bundle; let (p, _) = pilot(Desk(s), [go, #"{"do":"point","x":5,"y":5,"on":"Archive"}"#]), n = Notes(); p.sight = { _ in see([("Archive", 5, 5)]) }; p.approve = { n.add($0); return false }
            let o = await p.run(goal); #expect(o?.status == .declined && s.touched.isEmpty && n.all.first?.hasPrefix("Play in") == true, "\(goal) \(bundle)")
        }
    }
    @Test func noKeysOnTheWholeScreen() async {
        let s = blank(), d = Desk(s), (p, b) = pilot(d, [#"{"do":"see","of":"screen"}"#, #"{"do":"hold","keys":"cmd+v"}"#, #"{"do":"fail","say":"no"}"#]); d.all = Display(1, room, Closed()); p.sight = { _ in see([("x", 5, 5)]) }; p.approve = { _ in true }
        _ = await p.run("paste it"); #expect(s.touched.isEmpty && b.asked.last?.contains("no keys while you look") == true)
    }
    @Test func needsEyes() async { let s = blank(), (p, _) = pilot(Desk(s), [go]); let o = await p.run("play this game for me"); #expect(o?.status == .fail && o?.say.contains("Settings") == true) }
    @Test(.timeLimit(.minutes(1))) func stop() async {
        let s = blank(), (p, _) = pilot(Desk(s), [go] + (0..<200).map { _ in #"{"do":"wait","seconds":10}"# }); p.sight = { _ in see([("x", 1, 1)]) }
        let t = Task { try? await Task.sleep(for: .milliseconds(200)); p.halt() }, from = Date(), o = await p.run("play this game for me"); await t.value; #expect(o?.status == .stopped && Date().timeIntervalSince(from) < 3)
    }
    @Test(arguments: ["play this game for me", "play chess for me", "play the game", "keep playing"]) func isNoShortCommand(_ t: String) { #expect(reflex(t, blank()) == nil) }
}

@Suite struct Commands {
    private func services() -> MacServices { let s = MacServices(store: temporary()); return s }
    @Test func tellsWhatItPrinted() throws {
        let s = services(); #expect(try s.run("echo hello; echo there >&2").contains("hello") && s.run("echo there >&2").contains("there")); let e = #expect(throws: Failed.self) { try s.run("echo hello; exit 3") }; #expect(e?.printed == "hello" && e?.description.contains("hello") == false)
        #expect(try s.run("yes | head -c 300000").count < 4000); #expect(throws: Trouble.self) { try s.run("echo x && sudo ls") }; #expect(throws: Trouble.self) { try s.run("  ") }
        for c in ["/usr/bin/sudo ls", "\\sudo ls", "'sudo' ls", "SUDO ls", "ls \u{202E}x", String(repeating: "a", count: 3001)] { #expect(throws: Trouble.self, "\(c.prefix(20))") { try s.run(c) } }
        #expect(try s.run("pwd").contains(NSHomeDirectory()))
    }
    @Test func ends() {
        let s = services(), from = Date(); #expect(throws: Unsure.self) { try s.run("sleep 30 & sleep 30", 0.3) }; s.stopped = { true }; #expect(throws: Halt.self) { try s.run("sleep 30") }; #expect(Date().timeIntervalSince(from) < 5)
    }
    @Test func nothingIsLeftBehind() throws {
        let s = services(), mark = "3\(Int.random(in: 1000...9999)).25"
        #expect(throws: Unsure.self) { try s.run("trap '' TERM; (sleep \(mark)) & sleep \(mark) | cat", 0.4) }
        Thread.sleep(forTimeInterval: 0.2)
        let p = Process(), o = Pipe(); p.executableURL = URL(fileURLWithPath: "/usr/bin/pgrep"); p.arguments = ["-f", "^sleep \(mark)"]; p.standardOutput = o; try p.run(); p.waitUntilExit()
        #expect(o.fileHandleForReading.readDataToEndOfFile().isEmpty)
    }
    @Test func aYesForEachOne() async {
        let s = Fake(form), (p, _) = pilot(Desk(s), [#"{"do":"run","command":"touch /tmp/never"}"#]), n = Notes(); p.approve = { n.add($0); return false }
        let o = await p.run("run touch /tmp/never"); #expect(o?.status == .declined && n.all.first?.contains("touch /tmp/never") == true)
    }
    @Test func wifi() { #expect(MacServices.wifi("Hardware Port: Ethernet\nDevice: en1\n\nHardware Port: Wi-Fi\nDevice: en0\nEthernet Address: x") == "en0") }
}

@Suite struct Digits {
    @Test func threeAreOne() { #expect(Eyes.third("777") == "7" && Eyes.third("16 16 16") == "16" && Eyes.third("128128128") == "128" && Eyes.third("778") == nil && Eyes.third("77") == nil && Eyes.third("") == nil) }
}

@Suite struct OwnWindow {
    @Test func recognisesOwnProcess() {
        #expect(AX.isSelf(AXUIElementCreateApplication(getpid())))
        #expect(!AX.isSelf(AXUIElementCreateApplication(1)))
    }
}
