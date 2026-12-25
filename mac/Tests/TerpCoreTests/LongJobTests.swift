import Foundation
import Testing
@testable import TerpCore

// A job of many steps: it gets the turns it needs, it ends when it leads nowhere, and "continue" takes it up again.

private func write(_ n: Int) -> String { #"{"do":"set","id":1,"value":"line \#(n)"}"# }
private let list = "Do these six things in order: 1. write line 1. 2. write line 2. 3. write line 3. 4. write line 4. 5. write line 5. 6. write line 6 and leave it there"

@Suite struct LongJobs {
    @Test func aListOfSixIsFinished() async {
        let s = Fake(form), (p, b) = pilot(Desk(s), (1...8).map(write) + [#"{"do":"done","say":"All written","expect":[{"shows":"line 8"}]}"#])
        let o = await p.run(list)
        #expect(o?.status == .done); #expect(b.asked.count == 9); #expect(s.rows[0].value == "line 8"); #expect(p.unfinished == nil)
    }
    @Test func outOfTurnsIsSaidAndKept() async {
        let s = Fake(form), (p, b) = pilot(Desk(s), (1...9).map(write))
        var notes: [Pilot.Unfinished?] = []; p.kept = { notes.append($0) }
        p.turns = 3
        let o = await p.run(list)
        #expect(o?.status == .unproven); #expect(o?.say.contains("continue") == true); #expect(b.asked.count == 3)
        #expect(p.unfinished?.goal == list); #expect(p.unfinished?.steps.count == 3); #expect(notes.count == 1)
    }
    @Test func continueGoesOnWithTheWholeTask() async {
        let s = Fake(form), (p, b) = pilot(Desk(s), (1...3).map(write) + [write(4) + "\n" + #"{"do":"done","say":"All written","expect":[{"shows":"line 4"}]}"#])
        var notes: [Pilot.Unfinished?] = []; p.kept = { notes.append($0) }
        p.turns = 3
        _ = await p.run(list)
        #expect(await p.run("continue", quick: true) == nil)            // never a short command
        let o = await p.run("Okay, continue please")
        #expect(o?.status == .done); #expect(s.rows[0].value == "line 4")
        #expect(b.asked[3].contains("write line 6 and leave it there")); #expect(b.asked[3].contains("begun before")); #expect(b.asked[3].contains("do not ask the user to give it again"))
        #expect(p.unfinished == nil); #expect(notes.count == 2 && notes[1] == nil)
    }
    @Test func aSecondBreakKeepsAllTheSteps() async {
        let s = Fake(form), (p, _) = pilot(Desk(s), (1...9).map(write))
        p.turns = 2
        _ = await p.run(list); _ = await p.run("keep going")
        #expect(p.unfinished?.goal == list); #expect(p.unfinished?.steps.count == 4)
    }
    @Test func continueWithNothingKeptIsARequestLikeAnyOther() async {
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"ask","say":"Continue with what?"}"#])
        let o = await p.run("continue")
        #expect(o?.status == .ask); #expect(b.asked.first?.contains("begun before") == false)
    }
    @Test func anOldOneIsForgotten() async {
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"ask","say":"Continue with what?"}"#])
        p.unfinished = Pilot.Unfinished(goal: list, steps: ["Wrote line 1"], say: "", status: .unproven, at: Date().addingTimeInterval(-3 * 3600))
        _ = await p.run("continue")
        #expect(b.asked.first?.contains("write line 6") == false)
    }
    @Test func aShortCommandInBetweenKeepsIt() async {
        let m = MacServices(store: temporary()), (p, _) = pilot(Desk(Fake(form)), [], m)
        let u = Pilot.Unfinished(goal: list, steps: [], say: "", status: .stopped); p.unfinished = u
        _ = await p.run("Remember that Ada likes tea")
        #expect(p.unfinished == u)
    }
    @Test func aNewJobThatIsDoneTakesItsPlace() async {
        let s = Fake(form), (p, _) = pilot(Desk(s), [write(1) + "\n" + #"{"do":"done","say":"Written","expect":[{"shows":"line 1"}]}"#])
        p.unfinished = Pilot.Unfinished(goal: list, steps: [], say: "", status: .stopped)
        #expect(await p.run("write line 1 into the message box")?.status == .done); #expect(p.unfinished == nil)
    }
    @Test func timeIsUp() async {
        let (p, b) = pilot(Desk(Fake(form)), (1...9).map(write))
        p.minutes = 0
        let o = await p.run(list)
        #expect(o?.status == .unproven); #expect(b.asked.isEmpty); #expect(o?.say.contains("minutes") == true)
    }
    @Test func lookingAgainAndAgainEnds() async {
        let (p, b) = pilot(Desk(Fake(form)), Array(repeating: #"{"do":"look"}"#, count: 30))
        let o = await p.run(list)
        #expect(o?.status == .unproven); #expect(b.asked.count == 6)
    }
    @Test func aLongRequestIsNotCutInTheTalk() async {
        let long = "user: " + String(repeating: "step and ", count: 150) + "the very end of the list"
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"answer","say":"A form"}"#])
        _ = await p.run("what is this window for?", talk: [long, "assistant: " + String(repeating: "x", count: 900)])
        #expect(b.asked.first?.contains("the very end of the list") == true); #expect(b.asked.first?.contains(String(repeating: "x", count: 500)) == false)
    }
    @Test func aLongJobBeginsAnewWithEverythingItNeeds() async {
        let s = Fake(form), (p, b) = pilot(Desk(s), (1...12).map(write))
        p.turns = 12
        _ = await p.run(list)
        #expect(b.asked[10].hasPrefix("Goal: ")); #expect(b.asked[10].contains("write line 6 and leave it there")); #expect(b.asked[10].contains("Steps that already ran"))
        #expect(!b.asked[9].hasPrefix("Goal: "))
    }
    @Test(arguments: ["continue", "Continue.", "keep going", "ok go on", "please continue with the task", "resume the task", "carry on where you left off", "finish the checklist", "do the rest"])
    func resumes(_ t: String) { #expect(Words.resumes(t)) }
    @Test(arguments: ["continue to the next page", "go on to the settings", "resume the video", "resume", "resume it", "finish the email to Ada", "yes", "go ahead", "the rest of the page"])
    func isNoResume(_ t: String) { #expect(!Words.resumes(t)) }
}

// The window of macOS for saving a file. Return there is its Save button, and saving a file is not sending anything.

private func panel(_ field: String, _ value: String, button: String = "Save", kind: Kind = .field, texts: [String] = ["Save As:", "Tags:", "Where:"]) -> Fake {
    let s = Fake([Row(id: 1, kind: kind, label: field, value: value), Row(id: 2, kind: .button, label: "Cancel"), Row(id: 3, kind: .button, label: button)] + texts.enumerated().map { Row(id: 10 + $0.offset, kind: .text, label: $0.element) })
    s.dialog = texts; s.at = 1; s.app = "TextEdit"; return s
}
private func key(_ k: String, _ s: Fake) -> String? { Gate.risk(Step(["do": "key", "keys": k]), s, typed: nil, spoken: "save it as expenses-clean.csv in the work folder") }

@Suite struct SavingAFile {
    @Test func returnInTheNameOfAFileIsNoSending() { #expect(key("return", panel("Save As:", "expenses-clean.csv")) == nil); #expect(key("return", panel("Export As:", "report.pdf", button: "Export")) == nil) }
    @Test func aFolderToGoTo() { #expect(key("return", panel("", "~/Library/terp-nothing-here", button: "Open")) == nil); #expect(key("return", panel("", "/tmp", button: "Go")) == nil) }
    // What the second look found: a window of an app's own with a box and "Save" is not the window of macOS.
    @Test func aNameInAnAppsOwnDialogIsAsked() { #expect(key("return", panel("Name", "Launch on Friday")) != nil); #expect(key("return", panel("Go to", "general")) != nil) }
    @Test func aCommandInAChatIsNoPath() { #expect(key("return", panel("", "/giphy cats", button: "Open")) != nil); #expect(!Gate.isPath("/giphy cats")); #expect(!Gate.isPath("/remind me\nat 5")) }
    @Test func withAButtonThatSendsBesideItIsAnotherWindow() {
        let s = panel("Save As:", "a.txt"); s.rows.append(Row(id: 4, kind: .button, label: "Post"))
        #expect(key("return", s) != nil)
        let d = panel("Save As:", "a.txt"); d.rows.append(Row(id: 4, kind: .button, label: "Delete"))
        #expect(key("return", d) != nil)
    }
    @Test func replacingIsStillAskedAbout() {
        let s = panel("Save As:", "a.txt", button: "Replace", texts: ["“a.txt” already exists. Do you want to replace it?"])
        #expect(key("return", s) != nil); #expect(Gate.risk(Step(["do": "click", "id": 3]), s, typed: nil) != nil)
    }
    @Test func whatTheDialogSaysCounts() { #expect(key("return", panel("Save As:", "a.txt", texts: ["Saving will delete the older versions"])) != nil) }
    @Test func aMessageBesideASaveButtonIsStillSent() { #expect(key("return", panel("Message", "hi all")) != nil); #expect(key("return", panel("Save As:", "hi all", kind: .area)) != nil) }
    @Test func notInABrowser() { let s = panel("Save As:", "a.txt"); s.isBrowser = true; #expect(key("return", s) != nil) }
    @Test func notWithoutTheWindow() { let s = panel("Save As:", "a.txt"); s.dialog = nil; #expect(key("return", s) != nil) }
    @Test func aPageInsideAnApp() { let s = panel("Save As:", "a.txt"); s.rows[0].web = true; #expect(key("return", s) != nil) }
}

@Suite struct YesNoStopAsOnWindows {
    @Test(arguments: ["Oh no, stop!", "oh stop", "Oh, cancel that"]) func stops(_ t: String) { #expect(Words.isStop(t)) }
    @Test(arguments: ["Sure, why not", "Yeah, no problem", "why not", "No problem"]) func yes(_ t: String) { #expect(Words.verdict(t) == true) }
    @Test(arguments: ["You sure?", "why not send it tomorrow", "no", "not now", "no problem with waiting, so don't"]) func isNoYes(_ t: String) { #expect(Words.verdict(t) != true) }
    @Test func aYesToSomethingElse() { #expect(Words.verdict("sure why not", to: "Delete 3 files") == true) }
}

// "Ask before acting", switched off: one kind of question goes, and no other.

@Suite struct AskingLess {
    private func job(_ s: Fake, _ step: String, asks: Bool) async -> (asked: [String], did: [String]) {
        let (p, _) = pilot(Desk(s), [step]); p.asks = asks
        let said = Locked(wrappedValue: [String]()); p.approve = { said.wrappedValue.append($0); return false }
        _ = await p.run("do what the list says in this window")
        return (said.wrappedValue, s.did)
    }
    @Test func aShortcutNoMenuExplains() async {
        let on = await job(Fake(form), #"{"do":"key","keys":"cmd+shift+j"}"#, asks: true), off = await job(Fake(form), #"{"do":"key","keys":"cmd+shift+j"}"#, asks: false)
        #expect(on.asked == ["Press cmd+shift+j in Notes"]); #expect(!on.did.contains("key cmd+shift+j"))
        #expect(off.asked.isEmpty); #expect(off.did.contains("key cmd+shift+j"))
    }
    @Test func sendingIsAskedAllTheSame() async {
        let off = await job(Fake(form), #"{"do":"set","id":1,"value":"Hi Ada"}"# + "\n" + #"{"do":"click","id":2}"#, asks: false)
        #expect(off.asked.count == 1); #expect(!off.did.contains("press Send"))
    }
    @Test(arguments: ["Delete", "Buy now", "Pay", "Sign out", "Replace", "Install", "Empty Trash"]) func theButtonsThatCount(_ name: String) async {
        let off = await job(Fake([Row(id: 1, kind: .button, label: name)]), #"{"do":"click","id":1}"#, asks: false)
        #expect(off.asked.count == 1); #expect(off.did.isEmpty)
    }
    @Test func returnWithTextIsAskedAllTheSame() async {
        let s = Fake(form); s.rows[0].value = "Hi Ada"; s.at = 1
        let off = await job(s, #"{"do":"key","keys":"return"}"#, asks: false)
        #expect(off.asked.count == 1); #expect(!off.did.contains("key return"))
    }
    @Test func aShortcutBesideWrittenTextIsAskedAllTheSame() async {
        let s = Fake(form); s.rows[0].value = "Hi Ada"; s.at = 1
        #expect(await job(s, #"{"do":"key","keys":"cmd+shift+j"}"#, asks: false).asked.count == 1)
    }
    @Test func notInABrowserAndNotInADialog() async {
        let b = Fake(form); b.isBrowser = true; b.url = "https://example.com"
        let d = Fake(form); d.dialog = ["Are you sure?"]
        #expect(await job(b, #"{"do":"key","keys":"cmd+shift+j"}"#, asks: false).asked.count == 1)
        #expect(await job(d, #"{"do":"key","keys":"cmd+shift+j"}"#, asks: false).asked.count == 1)
    }
    @Test func aShortcutThatSendsByItsMenu() async {
        let s = Fake(form); s.commands = ["cmd+shift+d": "Message/Send"]
        #expect(await job(s, #"{"do":"key","keys":"cmd+shift+d"}"#, asks: false).asked.count == 1)
    }
    @Test func notWhenTheMenusWereNotReadToTheEnd() async {
        let s = Fake(form); s.menusKnown = false
        #expect(await job(s, #"{"do":"key","keys":"cmd+shift+j"}"#, asks: false).asked.count == 1)
    }
    @Test func onlyThatOneQuestion() {
        let s = Fake(form), k = Step(["do": "key", "keys": "cmd+shift+j"])
        #expect(Gate.light(k, s, "Press cmd+shift+j in Notes")); #expect(!Gate.light(k, s, "Quit Notes (cmd+shift+j)")); #expect(!Gate.light(Step(["do": "click", "id": 2]), s, "Press cmd+shift+j in Notes"))
        #expect(!Gate.light(Step(["do": "key", "keys": "cmd+delete"]), s, "Press cmd+delete in Notes")); #expect(!Gate.light(Step(["do": "key", "keys": "cmd+return"]), s, "Press cmd+return in Notes"))
    }
}

// Tasks from other programs.

@Suite struct TheDoor {
    private func place() -> String { let d = URL(fileURLWithPath: "/tmp/terp-door-\(UUID().uuidString.prefix(8))"); try? FileManager.default.createDirectory(at: d, withIntermediateDirectories: true); return Door.path(in: d) }

    @Test func whatIsAsked() {
        #expect(Door.parse(["status"])?.ask == Door.Ask(verb: "status")); #expect(Door.parse(["stop"])?.ask == Door.Ask(verb: "stop"))
        #expect(Door.parse(["send", "open Notes"])?.ask == Door.Ask(verb: "send", text: "open Notes")); #expect(Door.parse(["send", "open Notes", "--wait", "90"])?.ask == Door.Ask(verb: "send", text: "open Notes", wait: 90))
        #expect(Door.parse(["send", "--wait", "5", "open Notes"])?.patience == 15)
        #expect(Door.parse(["wait"])?.ask == Door.Ask(verb: "wait", wait: 60)); #expect(Door.parse(["wait", "7", "--timeout", "120"])?.ask == Door.Ask(verb: "wait", id: 7, wait: 120))
        #expect(Door.parse(["answer", "no"])?.ask == Door.Ask(verb: "answer", text: "no"))
    }
    @Test(arguments: [[], ["send"], ["send", " "], ["send", "a", "b"], ["wait", "soon"], ["wait", "--timeout"], ["wait", "--timeout", "-1"], ["status", "now"], ["approve"], ["answer"], ["send", "x", "--wait", "99999"]])
    func whatIsNot(_ a: [String]) { #expect(Door.parse(a) == nil) }

    @Test func nobodyThere() {
        let (line, code) = Door.run(["status"], at: place())
        #expect(code == 2); #expect(line.contains(#""ok":false"#)); #expect(line.contains(#""state":"off""#)); #expect(!line.contains("\n"))
        #expect(Door.run(["dance"], at: place()).code == 2)
    }
    @Test func thereAndBack() async {
        let path = place(), heard = Locked(wrappedValue: [Door.Ask]())
        let s = Door.Server(at: path) { a in heard.wrappedValue.append(a); return a.verb == "wait" ? Door.Reply(ok: false, state: "asking", id: 3, question: "Send “hi”\nto Ada?") : Door.Reply(ok: true, state: "working", id: 3) }
        #expect(s != nil)
        let sent = await Task.detached { Door.run(["send", "tell Ada “hi”\nand a second line"], at: path) }.value
        #expect(sent.code == 0); #expect(sent.line == #"{"id":3,"ok":true,"state":"working"}"#)
        #expect(heard.wrappedValue.first?.text == "tell Ada “hi”\nand a second line")
        let waited = await Task.detached { Door.run(["wait", "3", "--timeout", "1"], at: path) }.value
        #expect(waited.code == 2); #expect(!waited.line.contains("\n")); #expect(waited.line.contains(#""state":"asking""#))
        let mode = (try? FileManager.default.attributesOfItem(atPath: path)[.posixPermissions] as? Int) ?? 0
        #expect(mode == 0o600)                               // for this user only
        s?.shut()
        #expect(await Task.detached { Door.run(["status"], at: path) }.value.code == 2); #expect(!FileManager.default.fileExists(atPath: path))
    }
    @Test func onlyOneHasIt() async {
        let path = place(), a = Door.Server(at: path) { _ in Door.Reply(ok: true, state: "idle") }
        let b = await Task.detached { Door.Server(at: path) { _ in Door.Reply(ok: true, state: "idle") } == nil }.value
        #expect(a != nil); #expect(b)
        a?.shut()
    }
    @Test func oneLeftOverIsTakenAway() async {
        let path = place(); FileManager.default.createFile(atPath: path, contents: Data())
        let s = await Task.detached { Door.Server(at: path) { _ in Door.Reply(ok: true, state: "idle") } }.value
        #expect(s != nil); s?.shut()
    }
    @Test func whatIsNoRequestGetsAnAnswerToo() async {
        let path = place(), s = Door.Server(at: path) { _ in Door.Reply(ok: true, state: "idle") }
        let r = await Task.detached { Door.call(Door.Ask(verb: "status"), at: path) }.value
        #expect(r?.ok == true); s?.shut()
    }
    @Test func theTasks() {
        var j = Door.Jobs()
        j.end(status: .done, say: "x", steps: [], ms: 1)                     // a job that did not come through the door
        #expect(j.last == 0)
        let id = j.begin()
        #expect(j.now == id); #expect(j.result(id) == nil)
        j.end(status: .unproven, say: "Not finished", steps: ["Opened Notes"], ms: 1200)
        #expect(j.now == nil); #expect(j.result(id) == Door.Reply(ok: false, state: "finished", id: id, status: "unproven", say: "Not finished", steps: ["Opened Notes"], ms: 1200))
        let next = j.begin(); j.end(status: .done, say: "Done", steps: [], ms: 5)
        #expect(j.result(next)?.ok == true); #expect(j.result(id) != nil)
    }
}
