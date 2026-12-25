import AppKit
import CoreMedia
import SwiftUI
import TerpCore

/// Terp, from the moment you press the key until the job is done. The windows only show what is in here.
@MainActor @Observable final class Assistant {
    enum Phase { case asleep, opening, listening, working, holding }

    // MARK: what is shown

    private(set) var phase = Phase.asleep
    private(set) var line = ""
    private(set) var sub = ""
    private(set) var yours = false                                // the words on screen are what you said
    private(set) var since = Date()
    private(set) var took = ""
    private(set) var question = ""
    private(set) var speaking = false
    private(set) var muted = false
    private(set) var quiet = false
    private(set) var dictating = false
    private(set) var failed = false
    /// What comes next. `of`: the run of a routine it belongs to.
    struct Next: Equatable { var goal: String, of: Int? = nil }
    private(set) var waiting: [Next] = []
    private(set) var undoable = false                            // for a few seconds after something that can be taken back
    private(set) var watches: [Watch] = []
    var typing = false
    private(set) var history: [Record]
    private(set) var alarms: [Alarm]
    private(set) var notes: [String]
    private(set) var routines: [Routine]
    private(set) var privates: [Shut]
    var prefs: Preferences { didSet { if prefs != oldValue { store.save("settings", prefs); applied(oldValue) } } }
    private(set) var shortcutTaken = false
    let permits = Permits(), overlay = Overlay()
    var levels: Levels { ears.levels }
    /// Open the main window, on this page.
    var show: (String) -> Void = { _ in }

    var live: Bool { phase != .asleep && phase != .opening && open }
    var busy: Bool { phase == .working || phase == .holding }
    private(set) var open = false                                // the microphone is on
    var mood: Mark.Mood { phase == .holding ? .ask : phase == .working ? .working : failed ? .broken : open && !muted ? .on : .off }
    var shortcut: String { Shortcut.choices[max(0, min(prefs.shortcut, Shortcut.choices.count - 1))].name }

    // MARK: parts

    @ObservationIgnored let store: Store
    @ObservationIgnored let services: MacServices
    @ObservationIgnored private let ears = Ears()
    @ObservationIgnored private let voice = Voice()
    @ObservationIgnored private let desktop: MacDesktop
    @ObservationIgnored private let pilot: Pilot
    @ObservationIgnored private let key = Shortcut()
    @ObservationIgnored private var brains = Brains()
    @ObservationIgnored private var talk: [String] = []
    @ObservationIgnored private var begun: (text: String, at: Date)?          // "Open", and then a pause
    @ObservationIgnored private var heard = ""
    @ObservationIgnored private var changedAt = Date()
    @ObservationIgnored private var tried = ""
    @ObservationIgnored private var deaf = Date.distantPast
    @ObservationIgnored private var answer: CheckedContinuation<Bool, Never>?
    @ObservationIgnored private var job: Task<Void, Never>?
    @ObservationIgnored private var ticker: Timer?
    @ObservationIgnored private var pressed = Date()
    @ObservationIgnored private var pushing = false
    @ObservationIgnored private var escaped = Date.distantPast
    @ObservationIgnored private var isDown = false               // the key, at this moment
    @ObservationIgnored private var opening = false
    @ObservationIgnored private var lastWord = Date()
    @ObservationIgnored private var shownAt = Date()
    @ObservationIgnored private var endAfter = false
    @ObservationIgnored private var settling = false             // the key was let go just now, and the last word may still be on its way
    @ObservationIgnored private var aiming: Task<Int?, Never>?   // the window in front when this phrase of a dictation began
    @ObservationIgnored private var round = 0                    // which opening of the microphone this is
    @ObservationIgnored private var trying = false               // a short command runs while the sentence may still go on
    @ObservationIgnored private var trial: (goal: String, place: CMTime, began: Date?, shown: Bool)?          // that command. Once it is known and takes longer, it is shown like any other job
    @ObservationIgnored private var undoAt = Date()
    @ObservationIgnored private var chain: Int?                  // the run of a routine that the job now belongs to
    @ObservationIgnored private var runs = 0
    @ObservationIgnored private var book = 0                     // which dictation this is. "Scratch that" is only for this one
    @ObservationIgnored private var sheet = 0                    // "stop" ends what is still to be written, "done" does not
    @ObservationIgnored private var halting = false
    @ObservationIgnored private var instead = false              // the no came with something else to do
    @ObservationIgnored private(set) var askedAt = Date.distantPast
    @ObservationIgnored private var writer: Task<Void, Never>?
    @ObservationIgnored private var looking = false              // at what is waited for
    @ObservationIgnored private var lookedAt = Date.distantPast
    @ObservationIgnored private var locked = false
    private(set) var streamed = ""                               // of an answer that is still being written

    /// `only`: it looks at the windows of this one program and no others.
    init(store: Store = Store(), only: pid_t? = nil) {
        self.store = store
        let services = MacServices(store: store), desktop = MacDesktop(only: only, closed: services.closed), brains = brains
        self.services = services; self.desktop = desktop
        prefs = store.load("settings", Preferences()); history = store.load("history", [])
        alarms = services.alarms; notes = services.notes; routines = services.routines; privates = services.closed.all
        services.app = { [weak desktop] in desktop?.named($0) }
        pilot = Pilot(desktop: desktop, services: services, planner: { try await brains.planner() }, thinker: { try await brains.thinker(web: $0) })
        brains.use(prefs)
        services.stopped = { [weak pilot] in pilot?.halted ?? true }
        services.keep = { [weak pilot] in pilot?.keep($0) }
        services.changed = { [weak self] in Task { @MainActor in self?.refresh() } }
        pilot.emit = { [weak self] e in DispatchQueue.main.async { MainActor.assumeIsolated { self?.on(e) } } }          // in this order, and all of them before the job counts as over
        pilot.approve = { [weak self] what in await self?.ask(what) ?? false }
        // A job that broke off is still known after the app was closed, so "continue" goes on with it.
        pilot.unfinished = store.load("task", [Pilot.Unfinished]()).first
        pilot.kept = { [store] in store.save("task", $0.map { [$0] } ?? []) }
        pilot.room = { [weak self] w in await MainActor.run { self.map { $0.watches.count < 12 || $0.watches.contains { $0.same(as: w) } } ?? false } }
        ears.heard = { [weak self] t, age in Task { @MainActor in if age == self?.ears.age { self?.hear(t) } } }
        ears.broke = { [weak self] why in Task { @MainActor in self?.hangUp(); self?.tell(why, bad: true) } }
        voice.changed = { [weak self] on in self?.sounding(on) }
        key.down = { [weak self] in Task { @MainActor in self?.keyDown() } }
        key.up = { [weak self] in Task { @MainActor in self?.keyUp() } }
        overlay.pointer = prefs.pointer; overlay.recorded = prefs.recorded
        beat()
    }
    /// Twenty times a second while something goes on, twice while Terp sleeps.
    private func beat() {
        let idle = phase == .asleep && !open && !opening && line.isEmpty && job == nil
        let t = Timer(timeInterval: idle ? 0.5 : 0.05, repeats: false) { [weak self] _ in MainActor.assumeIsolated { self?.tick(); self?.beat() } }
        t.tolerance = idle ? 0.2 : 0.02
        RunLoop.main.add(t, forMode: .common)                       // also while a menu is open
        ticker = t
    }
    @ObservationIgnored private var looked = Date.distantPast
    func start() {
        Keys.learn()
        DistributedNotificationCenter.default().addObserver(forName: .init("com.apple.Carbon.TISNotifySelectedKeyboardInputSourceChanged"), object: nil, queue: .main) { _ in MainActor.assumeIsolated { Keys.learn() } }
        // Nobody is there to talk to: the microphone closes, and nothing waits for a yes.
        let away: @Sendable (Notification) -> Void = { [weak self] _ in MainActor.assumeIsolated { guard let self else { return }; if self.job != nil || self.speaking || self.dictating { self.stop() }; self.hangUp() } }
        // The numbers belong to the window they were made for.
        NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: .main) { [weak self] _ in MainActor.assumeIsolated { if let p = self?.pilot { Task.detached { p.lookAgain() } } } }
        NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.willSleepNotification, object: nil, queue: .main, using: away)
        NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.sessionDidResignActiveNotification, object: nil, queue: .main, using: away)
        DistributedNotificationCenter.default().addObserver(forName: .init("com.apple.screenIsLocked"), object: nil, queue: .main) { [weak self] n in away(n); MainActor.assumeIsolated { self?.locked = true } }
        DistributedNotificationCenter.default().addObserver(forName: .init("com.apple.screenIsUnlocked"), object: nil, queue: .main) { [weak self] _ in MainActor.assumeIsolated { self?.locked = false } }
        hang()
        shortcutTaken = !key.use(prefs.shortcut); pilot.sight = { [weak self] s in await Camera.of(s, keep: await MainActor.run { self?.prefs.pictures == true }, hidden: { self?.desktop.hidden() ?? [] }, closed: self?.services.closed) }
        if CGPreflightScreenCaptureAccess() { Task.detached(priority: .utility) { Eyes.warm() } }
        // Escape twice ends everything, in whichever app the mouse is being moved. The Escape that Terp presses in a game does not count.
        let twice: (NSEvent) -> Void = { [weak self] e in
            guard e.keyCode == 53, !e.isARepeat, e.cgEvent?.getIntegerValueField(.eventSourceUserData) != Fingers.mark else { return }
            MainActor.assumeIsolated { guard let self else { return }; if Date().timeIntervalSince(self.escaped) < 0.7, self.job != nil || self.pilot.rolling || self.speaking || self.dictating { self.stop() }; self.escaped = Date() }
        }
        self.twice = twice; listenForEscape()
        NSEvent.addLocalMonitorForEvents(matching: .keyDown) { twice($0); return $0 }          // in Terp's own windows
    }

    /// macOS passes on keys pressed in other apps only to one that was trusted when it asked for them. So it is asked for again once Accessibility is allowed.
    private func listenForEscape() {
        guard let twice, escapes == nil || trusted != permits.hands else { return }
        if let escapes { NSEvent.removeMonitor(escapes) }
        trusted = permits.hands; escapes = NSEvent.addGlobalMonitorForEvents(matching: .keyDown, handler: twice)
    }
    @ObservationIgnored private var twice: ((NSEvent) -> Void)?
    @ObservationIgnored private var escapes: Any?
    @ObservationIgnored private var trusted = false

    // MARK: tasks from other programs

    @ObservationIgnored private var door: Door.Server?
    @ObservationIgnored private var jobs = Door.Jobs()
    /// False if it should be open and is not, which Settings says.
    private(set) var doorOpen = false
    private func hang() {
        pilot.asks = prefs.asks
        if !prefs.door { door?.shut(); door = nil; doorOpen = false; return }
        if door == nil { door = Door.Server(at: Door.path(in: store.folder)) { [weak self] ask in await self?.through(ask) ?? .no(Door.off, state: "off") } }
        doorOpen = door != nil
    }
    private var state: String { phase == .holding ? "asking" : busy || job != nil || !waiting.isEmpty ? "working" : "idle" }
    private func through(_ a: Door.Ask) async -> Door.Reply {
        let version = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String
        func take(_ text: String) async -> Door.Reply {
            guard prefs.ready else { return .no("TerpPilot is not set up yet. Open it once and choose a brain") }
            guard state == "idle", !dictating else { return Door.Reply(ok: false, state: state, id: jobs.now, question: phase == .holding ? question : nil, error: "TerpPilot is busy. Wait for it, or stop it first") }
            let id = jobs.begin()
            request(text)
            // Some words are dealt with at once and start no job.
            if job == nil && !busy { jobs.end(status: .done, say: line, steps: [], ms: 0) }
            if let w = a.wait, w > 0 { return await stay(id, w) }
            return jobs.result(id) ?? Door.Reply(ok: true, state: "working", id: id)
        }
        switch a.verb {
        case "status": return Door.Reply(ok: true, state: state, id: jobs.now, question: phase == .holding ? question : nil, version: version)
        case "send": return await take(a.text ?? "")
        case "wait":
            let id = a.id ?? jobs.last
            guard id > 0, id <= jobs.last else { return .no("there is no such task", state: state) }
            return await stay(id, min(a.wait ?? 60, 3600))
        case "answer":
            let t = a.text ?? ""
            guard phase == .holding else { return await take(t) }          // what it asked back is answered like anything that is said to it
            guard Words.verdict(t, to: question) == false else { return Door.Reply(ok: false, state: "asking", id: jobs.now, question: question, error: "Only the person at the Mac can say yes to this. A program can say no, or stop") }
            reply(false)
            return Door.Reply(ok: true, state: state, id: jobs.now)
        case "stop": stop(); return Door.Reply(ok: true, state: state, id: jobs.now)
        default: return .no("I don't know “\(a.verb.cut(30))”", state: state)
        }
    }
    /// Until that task is over, or it needs the person, or the time is up.
    private func stay(_ id: Int, _ seconds: Double) async -> Door.Reply {
        let end = Date().addingTimeInterval(seconds)
        while true {
            if let r = jobs.result(id) { return r }
            if phase == .holding, jobs.now == id { return Door.Reply(ok: false, state: "asking", id: id, question: question) }
            if Date() >= end { return Door.Reply(ok: false, state: state, id: id) }
            try? await Task.sleep(for: .milliseconds(150))
        }
    }

    private func applied(_ old: Preferences) {
        hang()
        // What was said to one brain is not passed on to another.
        if prefs.brain != old.brain || prefs.serverAddress != old.serverAddress { talk = [] }
        if old.speaks && !prefs.speaks { voice.hush() }          // also in the middle of a sentence
        if prefs.shortcut != old.shortcut { shortcutTaken = !key.use(prefs.shortcut) }
        overlay.pointer = prefs.pointer; overlay.recorded = prefs.recorded
        brains.use(prefs)
    }
    private func refresh() {
        alarms = services.alarms; notes = services.notes; routines = services.routines
        guard privates != services.closed.all else { return }
        // A brain may still have such a window in its conversation. It begins a new one, but not in the middle of a job.
        privates = services.closed.all; talk = []; stale = true; renewIfStale()
    }
    @ObservationIgnored private var stale = false
    private func renewIfStale() { if stale, job == nil { stale = false; brains.reset() } }

    // MARK: the call

    private func keyDown() {
        pressed = Date(); pushing = !open && !opening; isDown = true
        if open || opening { end() } else { call() }
    }
    /// By the user. What was dictated up to here still counts.
    func end() { if dictating, !busy, !heard.isEmpty { commit() }; hangUp() }          // never a yes that was only half said
    private func keyUp() {
        isDown = false
        guard pushing, Date().timeIntervalSince(pressed) > 0.4 else { return }      // held down: push to talk
        endAfter = true; settling = true
        let mine = round
        Task {
            // The microphone may still be opening, and the last word may still be on its way.
            while self.opening && mine == self.round { try? await Task.sleep(for: .milliseconds(50)) }
            try? await Task.sleep(for: .milliseconds(380)); guard mine == self.round, self.open else { return }
            for _ in 0..<20 where Date().timeIntervalSince(self.changedAt) < 0.25 { try? await Task.sleep(for: .milliseconds(40)) }
            while self.trying { try? await Task.sleep(for: .milliseconds(40)) }
            guard mine == self.round, self.open else { return }
            self.settling = false
            if !self.heard.isEmpty, !self.speaking { self.commit() }          // also while something runs: then it waits its turn. An answer that is spoken would wipe it away
            self.finishPush()          // the numbers and the ring on the screen stay
        }
    }

    func toggle() { open || opening ? end() : call() }

    func call() {
        guard !open, !opening else { return }
        guard prefs.ready else { return show("home") }          // first choose what Terp may do, and who thinks
        opening = true; endAfter = false; settling = false; failed = false; typing = false
        round += 1
        let mine = round, start = ears.open()
        if phase == .asleep { phase = .opening; put("One moment") }
        Task {
            let got = await start.value
            guard mine == round else { return }             // ended or opened again meanwhile
            do {
                try got.get()
                open = true; heard = ""; tried = ""; lastWord = Date()
                if phase == .opening { phase = .listening }
                if !busy { put("Listening") }
                NSSound(named: "Tink")?.play()
                names(); Task { await brains.warm().value; if mine == round { readAhead() } }
            } catch {
                if phase == .opening { phase = .asleep }
                tell((error as? Down)?.description ?? "The microphone could not be opened.", bad: true)
            }
            opening = false
            permits.look()
        }
    }

    /// Names that may be said next, so that they are written as they are spelled: apps, routines, and what the buttons in front are called. Never what stands in a field.
    private func names() {
        let desktop = desktop, ears = ears, own = routines.map(\.name)
        Task.detached {
            let s = desktop.current()?.twin(); try? s?.read()          // a job may be reading the same window
            let there = (s?.rows ?? []).filter { !$0.kind.holdsText && $0.kind != .text }.map { $0.label.flat }.filter { (3...40).contains($0.count) && $0.split(separator: " ").count <= 4 }
            var seen = Set<String>()
            ears.expect(Array((own + there.prefix(80) + desktop.names()).filter { seen.insert($0.lowercased()).inserted }.prefix(160)))
        }
    }

    /// `keep`: the numbers on the screen, for the next time the key is held down.
    func hangUp(keep: Bool = false) {
        if open || opening { ears.close() }
        if !keep, job != nil { sheet += 1 }                 // what should be written after this job is not any more: nobody knows where the cursor is then
        round += 1; open = false; opening = false; dictating = false; muted = false; ears.muted = false; endAfter = false; settling = false; heard = ""; aiming = nil
        if !busy { phase = .asleep; put("") }
        pilot.stopRolling(); if !keep { pilot.dropChoice() }
    }
    func mute() { muted.toggle(); ears.muted = muted; heard = ""; tried = ""; aiming = nil; ears.cut(); put(muted ? "Muted" : "Listening") }

    // MARK: hearing

    private func hear(_ text: String) {
        guard open, !muted else { return }
        if speaking || Date() < deaf {              // it may be hearing itself. Only "stop" gets through
            if Words.isStop(text) { ears.cut(); stop() }
            return
        }
        guard text != heard else { return }
        if dictating, heard.isEmpty { aiming = job == nil ? Task.detached { [desktop] in desktop.current()?.key } : nil }
        if heard.isEmpty { readAhead() }
        heard = text; changedAt = Date(); lastWord = Date()
        if phase == .listening { line = text; sub = ""; yours = true; took = ""; shownAt = Date() }
        // "Stop" never waits for a pause.
        if Words.isStop(text) && (busy || trying || pilot.rolling) || pilot.rolling && Words.isEnough(text) { ears.cut(); heard = ""; stop() }
    }

    /// Most requests are about the window in front. A model on the user's own machine reads it while they speak: when the microphone opens, and again with the first word, because it may be another window by then.
    private func readAhead() {
        guard phase == .listening, job == nil, !dictating, waiting.isEmpty, let b = brains.near else { return }
        Task.detached { [pilot] in pilot.readAhead(b) }
    }

    private func sounding(_ on: Bool) {
        speaking = on
        guard !on else { return }
        deaf = Date().addingTimeInterval(0.35); lastWord = Date(); heard = ""; ears.cut()
        let mine = round
        Task { try? await Task.sleep(for: .milliseconds(360)); guard !self.speaking, mine == self.round else { return }; self.ears.cut(); self.finishPush() }
    }

    private func tick() {
        for a in services.due() { ring(a) }
        if !watches.isEmpty, !looking, !locked, Date().timeIntervalSince(lookedAt) > 2 { lookOut() }
        if undoable, Date().timeIntervalSince(undoAt) > 9 { undoable = false }
        if let t = trial, let b = t.began, !t.shown, phase == .listening, Date().timeIntervalSince(b) > 0.3 { promote(t.goal, t.place, b) }
        if !waiting.isEmpty, job == nil, !busy, !speaking { next() }
        if phase == .holding, Date().timeIntervalSince(askedAt) > 180 { reply(false) }          // an old question is not answered by accident
        if !busy, !speaking, !locked, !late.isEmpty { let l = late.joined(separator: ". "); late = []; put(l); speak(l) }
        if !heard.isEmpty, open, !speaking {
            let still = Date().timeIntervalSince(changedAt)
            // A no counts at once. After a yes there may still come a "wait".
            if phase == .holding { let v = Words.verdict(heard, to: question); if still > (v == true ? 0.85 : v == false ? 0.35 : 1.2) { commit() } }
            else if trying {}                               // the short command decides first, or it would be done twice
            else if !busy, !dictating, tried != heard, still > 0.32, pilot.chooses(heard) || !pilot.mayChoose(heard) && (Reflexes.shaped(heard) || services.routine(for: heard) != nil) {
                tried = heard; early(heard)
            } else if still > (dictating ? 0.9 : Words.settles(heard)) { commit() }
        }
        // What was said or done stays for a moment, then only the mark is left.
        if phase == .listening, heard.isEmpty, !line.isEmpty, !speaking, Date().timeIntervalSince(shownAt) > max(2.6, 1.2 + Double(line.count) * 0.055), line != "Muted" { put("") }
        if phase == .asleep, !line.isEmpty, !speaking, Date().timeIntervalSince(shownAt) > max(4, 1.4 + Double(line.count) * 0.06) { put(""); failed = false }
        // A microphone nobody talks to is closed again.
        if open, !busy, !speaking, !pilot.rolling, Date().timeIntervalSince(lastWord) > 180 { hangUp() }
        if Date().timeIntervalSince(looked) > 1.5 { looked = Date(); permits.look(); listenForEscape() }
    }

    private func commit() {
        let t = heard
        heard = ""; tried = ""; ears.cut(ears.place)
        guard !t.isEmpty else { return }
        said(t)
    }

    /// A finished short command does not have to wait for the pause after it.
    private func early(_ t: String) {
        guard job == nil else { return }
        if services.routine(for: t) != nil || Words.mode(t) != nil { return commit() }
        begin(t, quick: true)
    }

    /// From a button: always a new request. It never answers an open question, and is never written down as dictation.
    func request(_ t: String) { guard phase != .holding else { return }; dictating = false; said(t) }

    /// Something was said or typed.
    func said(_ raw: String) {
        let t = Words.mend(raw)
        guard !Words.clean(t).isEmpty else { return }          // a breath is sometimes written down as "."
        guard prefs.ready else { return show("home") }
        lastWord = Date()
        if phase == .holding {
            guard let yes = Words.verdict(t, to: question) else { return put(line, "Please say yes or no") }
            if !yes, !Words.onlyAnswer(t), !Words.isStop(t) { instead = true; waiting = [Next(goal: t)] }        // "no, send it to Ada instead"
            return reply(yes)
        }
        if Words.isStop(t) { return stop() }
        if dictating {
            if Words.endsDictation(t) { dictating = false; return tell("Dictation is off", aloud: false) }
            return write(t)
        }
        if Words.isGoodbye(t) && open { voice.hush(); hangUp(); return }
        switch Words.mode(t) {
        case .hush: quiet = true; return tell("Quiet mode is on", aloud: false)
        case .loud: quiet = false; return tell("I can talk again")
        case .dictate where endAfter || isDown && pushing: return tell("Tap the key instead of holding it, then say “dictation”", aloud: false)          // the microphone is only open while the key is held
        case .dictate: dictating = true; book += 1; aiming = nil; written = written.filter { $0.key > book - 4 }; spoiled = spoiled.filter { $0 > book - 20 }; put("Dictating", "Say “done” to end"); return
        case nil: break
        }
        if busy || job != nil || !waiting.isEmpty { waiting.append(Next(goal: t)); sub = "Next: \(t.cut(44))"; return }
        if let r = services.routine(for: t) { return run(r) }
        let all = begun.flatMap { Date().timeIntervalSince($0.at) < 12 ? Words.whole($0.text, t) : nil } ?? t
        begun = Words.stump(all) == nil ? nil : (all, Date())
        begin(all, quick: false)
    }

    private func write(_ t: String) {
        let desktop = desktop, before = writer, work = job, mine = sheet, book = book
        let aim = job == nil ? aiming ?? Task.detached { desktop.current()?.key } : nil; aiming = nil          // where it was said. It is not written anywhere else
        if job == nil { pilot.arm() }                       // from here on, "stop" is for this
        writer = Task.detached {
            await before?.value; await work?.value          // in the order they were said, and never into the middle of a job
            guard await MainActor.run(body: { self.sheet == mine && !self.spoiled.contains(book) }), let s = desktop.current() else { return }
            if let aim, await aim.value != s.key { return await MainActor.run { self.tell("You went to another window, so I did not write “\(t.cut(40))”", bad: true, aloud: false) } }
            let w = Words.dictated(t)
            // In a terminal, typed words can run. Dictation stays out of there.
            let step = Step(["do": "type", "text": w ?? ""])
            if Pilot.needsYes(step, s) { return await MainActor.run { self.tell("I don't dictate into a terminal.", aloud: self.wrong(book)) } }
            do {
                if let w { try s.type(w + " "); let box = s.focused()?.id; await MainActor.run { self.written[book, default: []].append((s.key, box, w + " ")) } }
                else {
                    // Only what was dictated last, and only if it still stands there. Command Z could take back something else.
                    guard let last = await MainActor.run(body: { self.written[book]?.last }), last.key == s.key, last.box == s.focused()?.id else { throw Trouble("I can only take back what I wrote last, where I wrote it") }
                    try s.retract(last.text)
                    await MainActor.run { _ = self.written[book]?.popLast() }
                }
            } catch is Halt {} catch { await MainActor.run { self.tell("\(error)".capital + ".", bad: true, aloud: self.wrong(book)) } }
        }
    }

    /// This dictation cannot go on, and nothing more of it is written. A newer one can, and nobody talks into it. Gives whether it was the newest.
    private func wrong(_ b: Int) -> Bool {
        spoiled.insert(b)
        guard b == book else { return false }
        dictating = false; return true
    }
    @ObservationIgnored private var spoiled: Set<Int> = []
    @ObservationIgnored private var written: [Int: [(key: Int, box: Int?, text: String)]] = [:]          // by dictation

    // MARK: a job

    private func begin(_ goal: String, quick: Bool, of: Int? = nil) {
        let more = of != nil && of == chain; chain = of
        voice.hush(); pilot.arm(); halting = false; trying = quick; streamed = ""
        let place = ears.place, pen = writer
        trial = quick ? (goal, place, nil, false) : nil
        if !quick { undoable = false; phase = .working; since = Date(); line = goal; sub = ""; yours = true; took = ""; failed = false }
        let past = talk, app = NSWorkspace.shared.frontmostApplication?.localizedName ?? ""
        job = Task {
            await pen?.value                                // what was dictated before is written first
            let o = await Task.detached { [pilot] in await pilot.run(goal, talk: past, quick: quick, armed: true, more: more) }.value
            brains.done()
            await withCheckedContinuation { c in DispatchQueue.main.async { c.resume() } }          // everything it told on the way has arrived by now
            let shown = trial?.shown == true
            job = nil; trying = false; trial = nil; renewIfStale()
            guard let o else {                              // not a short command after all; the pause decides
                if halting { halting = false; rested(); overlay.clear(); put(open ? "Stopped" : ""); finishPush() } else if shown || busy { begin(goal, quick: false) }
                return
            }
            finish(goal, o, app, quick && !shown && o.status != .stopped ? place : nil)
        }
    }

    /// A short command that takes a while, such as looking down a long page: it gets the Stop button, and what is said from here on stands by itself.
    private func promote(_ goal: String, _ place: CMTime, _ began: Date) {
        trial?.shown = true; undoable = false; phase = .working; since = began; took = ""; failed = false
        if yours || line.isEmpty { line = goal; sub = ""; yours = true }
        trying = false; after(place)                        // from here on, what is said waits its turn
    }
    /// What was said up to there has been dealt with. The rest is heard now, before anybody closes the microphone.
    private func after(_ place: CMTime) { heard = ""; tried = ""; let rest = ears.cut(place, tell: false); if !rest.isEmpty { hear(rest) } }
    private func rested() { if phase == .working || phase == .holding { phase = open ? .listening : .asleep } }

    /// `place`: what was said after it, while the job ran, is still to come.
    private func finish(_ goal: String, _ o: Pilot.Outcome, _ app: String, _ place: CMTime?) {
        rested()
        took = o.status == .ask || o.ms < 50 ? "" : String(format: "%.1f s", Double(o.ms) / 1000)
        let words = o.say.isEmpty ? o.status == .stopped ? "Stopped" : o.steps.last ?? "Done" : o.say
        failed = o.status == .error
        line = words; sub = ""; yours = false; shownAt = Date(); undoable = o.undo && o.status != .stopped; undoAt = Date(); streamed = ""
        talk += ["user: \(goal)", "assistant: \(words)"]; talk = talk.suffix(12)
        history.insert(Record(goal: goal, say: words, status: o.status, steps: o.steps, ms: o.ms, usedModel: o.usedModel, app: app), at: 0)
        jobs.end(status: o.status, say: words, steps: o.steps, ms: o.ms)
        if history.count > 500 { history.removeLast(history.count - 500) }
        store.save("history", history)
        overlay.rest()
        if o.aloud || o.voice != nil { speak(o.voice ?? o.say) }
        // The steps of a routine build on each other, so nothing goes on after one that did not work.
        if [.stopped, .declined, .error, .ask].contains(o.status), !instead { waiting = [] }
        else if let chain, ![.done, .answer].contains(o.status) { waiting.removeAll { $0.of == chain } }
        instead = false
        if let place { after(place) }                       // last, so that a "stop" in it has the last word
        if waiting.isEmpty { if !speaking { finishPush() }; if open { names() } } else { next() }
    }
    /// The key was let go, and everything said has been dealt with: the microphone closes.
    private func finishPush() {
        func free() -> Bool { endAfter && !settling && job == nil && !busy && !speaking && waiting.isEmpty }
        if free(), !heard.isEmpty { commit() }
        if free() { let l = line == "Listening" ? "" : line, t = took, u = undoable; hangUp(keep: true); undoable = u; line = l; took = t; shownAt = Date() }
    }
    /// An answer is spoken to its end before the next thing begins.
    private func next() {
        if let n = waiting.first, n.of == nil, let r = services.routine(for: n.goal) { waiting.replaceSubrange(0..<1, with: steps(of: r)) }
        guard !waiting.isEmpty, job == nil, !speaking else { return }
        let n = waiting.removeFirst()
        begin(n.goal, quick: false, of: n.of)
    }
    private func steps(of r: Routine) -> [Next] { runs += 1; return r.goals.map { Next(goal: $0, of: runs) } }

    func stop() {
        waiting = []; instead = false; chain = nil; dictating = false; written = [:]; book += 1; sheet += 1; heard = ""; tried = ""; aiming = nil; if open { ears.cut() }
        halting = job != nil; voice.hush(); pilot.stopRolling(); pilot.halt(); pilot.dropChoice()
        if phase == .holding { reply(false) }
        if job == nil { overlay.clear(); put(open ? "Stopped" : "") } else { line = "Stopping"; yours = false }
    }

    private func on(_ e: Pilot.Event) {
        switch e {
        case .began: if trial?.began == nil { trial?.began = Date() }
        case .thinking: if phase == .working { sub = "Thinking" }
        case .step(let what, let ok, let ms): note((ok ? "step: " : "step FAILED: ") + what + " (\(ms) ms)"); if ok { line = what; sub = ""; yours = false; shownAt = Date(); took = "" }
        case .touch(let r, let amber): overlay.touch(r, amber: amber)
        case .mark(let r, let name): overlay.mark(r, name)
        case .unmark: overlay.unmark()
        case .numbers(let all): overlay.numbers(all)
        case .said(let s):
            guard phase == .working, !halting else { return }
            streamed += (streamed.isEmpty ? "" : " ") + s; line = streamed; sub = ""; yours = false; shownAt = Date(); speak(s)
        case .watch(let w): watches.removeAll { $0.same(as: w) }; watches.append(w)
        case .unwatch: watches = []
        case .released: overlay.release()
        case .repair(let why): note("sent back: " + why)
        case .hold(let what): note("asked: " + what)
        }
    }
    /// What happened in the jobs, with why a step was sent back: `trace.log` beside the settings, for whoever looks into a job that stopped. Starts again past 256 KB.
    private func note(_ s: String) {
        let f = store.folder.appendingPathComponent("trace.log"), line = Data((ISO8601DateFormatter().string(from: Date()) + " " + s.prefix(600) + "\n").utf8)
        if let size = try? f.resourceValues(forKeys: [.fileSizeKey]).fileSize, size < 256_000, let h = try? FileHandle(forWritingTo: f) { h.seekToEndOfFile(); h.write(line); try? h.close() }
        else { FileManager.default.createFile(atPath: f.path, contents: line, attributes: [.posixPermissions: 0o600]) }
    }

    // MARK: asking

    private func ask(_ what: String) async -> Bool {
        if halting { return false }
        askedAt = Date()
        AccessibilityNotification.Announcement("TerpPilot asks: \(what.count > 300 ? what.cut(300) + " There is more on the screen." : what)").post()
        phase = .holding; question = what; line = "Should I do this?"; sub = open && !muted ? "Say yes or no" : ""; yours = false
        heard = ""; ears.cut(question: true)            // a yes from before the question does not count
        NSSound(named: "Pop")?.play()
        if open && !quiet && prefs.speaks && !NSWorkspace.shared.isVoiceOverEnabled { speak(what.count > 240 ? what.flat.cut(200) + " There is more on the screen. Should I?" : what.flat + ". Should I?") }
        return await withCheckedContinuation { answer = $0 }
    }
    /// By the mouse. A click that was already on its way when the question came up is not a yes to it.
    /// `asked`: when the question came up that was shown. Another one may have taken its place.
    func click(_ yes: Bool, asked: Date? = nil) { if let asked, asked != askedAt { return }; if !yes || Date().timeIntervalSince(askedAt) > 0.6 { reply(yes) } }
    func reply(_ yes: Bool) {
        guard let a = answer else { return }
        answer = nil; question = ""; phase = .working; line = yes ? "On it" : "Leaving it"; sub = ""
        voice.hush(); a.resume(returning: yes)
    }

    // MARK: waiting for something in a window

    private func lookOut() {
        looking = true; lookedAt = Date()
        let all = watches
        Task {
            let news = await Task.detached { all.map { ($0.id, $0.look()) } }.value
            looking = false
            for (id, n) in news where watches.contains(where: { $0.id == id }) {
                switch n {
                case .nothing: break
                case .happened(let t): watches.removeAll { $0.id == id }; NSSound(named: "Glass")?.play(); announce(t)
                case .lost(let t): watches.removeAll { $0.id == id }; announce(t + ".")
                }
            }
        }
    }
    func remove(_ w: Watch) { watches.removeAll { $0.id == w.id } }
    func undo() { guard !busy, job == nil else { return }; undoable = false; begin("undo that", quick: false) }

    // MARK: telling

    private func put(_ l: String, _ s: String = "") { line = l; sub = s; yours = false; took = ""; shownAt = Date() }
    private func tell(_ text: String, bad: Bool = false, aloud: Bool = true) { failed = bad; put(text); if aloud { speak(text) } }
    private func speak(_ t: String) { if prefs.speaks && !quiet { voice.say(t, voice: prefs.voice) } }
    func sample(_ id: String) { voice.hush(); voice.say("Hi, this is how I sound.", voice: id) }

    @ObservationIgnored private var late: [String] = []
    private func ring(_ a: Alarm) {
        for k in 0..<3 { DispatchQueue.main.asyncAfter(deadline: .now() + Double(k) * 1.1) { NSSound(named: "Glass")?.play() } }
        let what = a.what.isEmpty ? "Your timer is done" : a.what.hasPrefix("to ") ? "Time \(a.what)" : "Time for \(a.what)"          // "Time to call mom"
        announce(what)
    }
    private func announce(_ what: String) { if busy || speaking || locked { late.append(what) } else { put(what); speak(what) } }          // after the question, or the job

    // MARK: from the window

    func forget(_ note: String) { services.remove(note: note) }
    func look(at s: Shut) { services.remove(shut: s) }
    /// Gives what is wrong with it, if anything is.
    func neverLook(at name: String) -> String? { do { try services.shut(name); return nil } catch { return "\(error)".capital + "." } }
    func remove(_ r: Routine) { services.remove(routine: r.id) }
    func remove(_ a: Alarm) { services.remove(alarm: a.id) }
    func keep(_ r: Routine) { services.put(r) }
    func run(_ r: Routine) { guard !busy, job == nil else { return }; if waiting.isEmpty { voice.hush(); put(r.name.capital) }; waiting += steps(of: r); next() }          // after what is still to be done
    func clearHistory() { history = []; talk = []; pilot.unfinished = nil; store.save("task", [Pilot.Unfinished]()); brains.reset(); store.save("history", history) }
    func renew() { brains.reset() }
    func test() async -> String? {
        let server = prefs.serverAddress + prefs.serverModel
        do {
            let sees = try await brains.test()
            if let sees, prefs.brain == .server, server == prefs.serverAddress + prefs.serverModel, prefs.serverSees != sees { prefs.serverSees = sees }          // tried, not guessed
            return nil
        } catch { return (error as? Down)?.description ?? "That did not work." }
    }

    #if DEBUG
    /// For pictures of every state, without a microphone or a job.
    /// Listens without a microphone: `demoHear` brings the words instead. From there on everything is real.
    func demo() { prefs.ready = true; prefs.speaks = false; open = true; phase = .listening; ticker = Timer.scheduledTimer(withTimeInterval: 0.05, repeats: true) { [weak self] _ in MainActor.assumeIsolated { self?.tick() } } }
    func demoHear(_ t: String) { ears.levels.pretend(); hear(t) }
    func pretendAsk(_ q: String) async -> Bool { await ask(q) }
    func pretend(_ p: Phase, open o: Bool = true, _ l: String, sub s: String = "", yours y: Bool = false, took t: String = "", question q: String = "", history h: [Record]? = nil, routines r: [Routine]? = nil, notes n: [String]? = nil, privates v: [Shut]? = nil, alarms a: [Alarm]? = nil, undo: Bool = false, watches w: [Watch] = []) {
        ticker?.invalidate(); open = o; if y { ears.levels.pretend() }; phase = p; line = l; sub = s; yours = y; took = t; question = q; since = Date(); undoable = undo; watches = w
        if let h { history = h }; if let r { routines = r }; if let n { notes = n }; if let v { privates = v }; if let a { alarms = a }
    }
    #endif
}

/// The brains the settings ask for, kept warm between jobs.
final class Brains: @unchecked Sendable {
    private let lock = NSLock()
    private var prefs = Preferences(), plans: Brain?, thinks: Brain?, webs: Brain?

    func use(_ p: Preferences) {
        let old = lock.withLock { change(p) }
        old.forEach { $0.close() }
    }
    private func change(_ p: Preferences) -> [Brain] {
        let same = p.brain == prefs.brain && p.chatgptModel == prefs.chatgptModel && p.claudeModel == prefs.claudeModel && p.thinkerModel == prefs.thinkerModel && p.geminiModel == prefs.geminiModel && p.geminiThinker == prefs.geminiThinker && p.serverAddress == prefs.serverAddress && p.serverModel == prefs.serverModel && p.serverSees == prefs.serverSees && p.serverThinks == prefs.serverThinks
        prefs = p
        return same ? [] : drop()
    }
    private func drop() -> [Brain] { count += 1; let all = [plans, thinks, webs].compactMap { $0 }; plans = nil; thinks = nil; webs = nil; return all }
    func reset() { lock.withLock { drop() }.forEach { $0.close() } }
    /// The job is over. Antigravity would keep what was said, so that conversation ends now and is deleted; the others keep nothing.
    func done() { lock.withLock { [plans, thinks, webs].compactMap { $0 as? AntigravityBrain } }.forEach { $0.fresh() } }
    private var count = 0

    private func make(_ p: Preferences, _ thinking: Bool, web: Bool) throws -> Brain {
        let rules = thinking ? Prompts.thinker : Prompts.planner
        if let no = p.brain.missing { throw Down(no) }
        switch p.brain {
        case .apple: return AppleBrain(plans: !thinking)
        case .chatgpt: return CodexBrain(model: p.chatgptModel.isEmpty ? nil : p.chatgptModel, rules: rules, web: web)
        case .claude: return ClaudeBrain(model: thinking ? p.thinkerModel : p.claudeModel, rules: rules, web: web)
        case .antigravity: return AntigravityBrain(model: thinking ? p.geminiThinker : p.geminiModel, rules: rules, web: web)
        case .anthropic:
            let key = Keychain.get("anthropic")
            guard !key.isEmpty else { throw Down("Add your Anthropic key in Settings first.") }
            return WebBrain(maker: .anthropic, address: "https://api.anthropic.com", key: key, model: thinking ? p.thinkerModel : p.claudeModel, rules: rules, web: web)
        case .server:
            guard !p.serverModel.isEmpty else { throw Down("Name the model in Settings first.") }
            return WebBrain(maker: .openai, address: p.serverAddress, key: Keychain.get(Keychain.server(p.serverAddress)), model: p.serverModel, rules: rules, sees: p.serverSees, steps: !thinking, thinks: thinking || p.serverThinks)
        }
    }
    /// Made outside of the lock: the Keychain may ask the user something first.
    private func get(_ slot: ReferenceWritableKeyPath<Brains, Brain?>, _ thinking: Bool, web: Bool) throws -> Brain {
        while true {
            let (have, p, n) = lock.withLock { (self[keyPath: slot], prefs, count) }
            if let have { return have }
            let made = try make(p, thinking, web: web)
            let got = lock.withLock { () -> Brain? in
                if count != n { return nil }                 // the settings changed meanwhile
                if self[keyPath: slot] == nil { self[keyPath: slot] = made }
                return self[keyPath: slot]
            }
            if let got { return got }
        }
    }
    func planner() async throws -> Brain { try get(\.plans, false, web: false) }
    func thinker(web: Bool) async throws -> Brain { try get(web ? \.webs : \.thinks, true, web: web) }
    /// The first answer takes longest, so what can be done before is done when a call opens.
    @discardableResult func warm() -> Task<Void, Never> { Task.detached { [self] in try? await planner().warm() } }
    /// Whoever writes the steps, if they are the user's own machine and ready.
    var near: Brain? { lock.withLock { plans.flatMap { $0.near ? $0 : nil } } }
    /// Does it answer? And for a server of the user's own: can it see? Nothing if that is not in question.
    func test() async throws -> Bool? {
        var p = lock.withLock { prefs }
        p.serverSees = true
        let b = try make(p, true, web: false)          // one of its own, so that a running job is not disturbed
        defer { b.close() }
        let from = Date(), late = Task { try await Task.sleep(for: .seconds(60)); b.close() }
        defer { late.cancel() }
        let a: String
        do { a = try await b.ask("Reply with the word ready only.", picture: nil) { _ in } } catch { if Date().timeIntervalSince(from) > 59 { throw Down("It did not answer within a minute.") }; throw error }
        if a.isEmpty { throw Down("It answered with nothing.") }
        guard p.brain == .server, let red = Eyes.plain(red: 0.9, green: 0.05, blue: 0.05) else { return nil }
        b.fresh()
        let c = try? await b.ask("What colour is this picture? Answer with one word.", picture: red) { _ in }
        return c?.lowercased().contains("red") ?? false
    }
}
