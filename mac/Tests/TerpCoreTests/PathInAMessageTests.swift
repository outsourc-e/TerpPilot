import Foundation
import Testing
@testable import TerpCore

@Suite struct PathInAMessage {
    private func box(_ name: String, _ value: String) -> Fake {
        let s = Fake([Row(id: 1, kind: .field, label: name, value: value), Row(id: 2, kind: .button, label: "Cancel"), Row(id: 3, kind: .button, label: "Save")])
        s.dialog = ["Edit Message"]; s.at = 1; s.app = "Telegram"; return s
    }
    @Test func aPathInAMessageBoxIsAskedAbout() {
        for m in ["~/Downloads is full, clean it up", "/tmp/notes are up", "/tmp"] {
            #expect(Gate.risk(Step(["do": "key", "keys": "return"]), box("Message", m), typed: nil, spoken: "fix my last message") != nil)
        }
    }
    @Test func aTildeBeforeWordsIsNoPath() {
        #expect(!Gate.isPath("~ hi all")); #expect(!Gate.isPath("~hi all")); #expect(Gate.isPath("~")); #expect(Gate.isPath("~/Desktop/a.txt"))
        #expect(Gate.risk(Step(["do": "key", "keys": "return"]), box("Name", "~ hi all"), typed: nil, spoken: "rename it") != nil)
    }
    @Test func aPathInAFileBoxStillGoesThrough() {
        #expect(Gate.risk(Step(["do": "key", "keys": "return"]), box("Name", "~/Desktop/a.txt"), typed: nil, spoken: "save it") == nil)
    }
}

@Suite struct SaveWindowWithoutItsButton {
    private func sheet(_ extra: [String] = [], texts: [String] = ["—", "Untitled", "Save As:"]) -> Fake {
        var rows = [Row(id: 1, kind: .field, label: "Save As:", value: "a.txt")]
        rows += (["Eject", "back", "New Folder", "Cancel"] + extra).enumerated().map { Row(id: 2 + $0.offset, kind: .button, label: $0.element) }
        let s = Fake(rows); s.dialog = texts; s.at = 1; s.app = "TextEdit"; return s
    }
    private func ret(_ s: Fake) -> String? { Gate.risk(Step(["do": "key", "keys": "return"]), s, typed: nil, spoken: "save it as a.txt") }
    @Test func returnSaves() { #expect(ret(sheet()) == nil) }
    @Test func notBesideAButtonThatSendsOrReplaces() { #expect(ret(sheet(["Post"])) != nil); #expect(ret(sheet(["Replace"])) != nil) }
    @Test func notWhenItSaysSomethingIsLost() { #expect(ret(sheet(texts: ["“a.txt” already exists. Do you want to replace it?"])) != nil) }
    @Test func notWithoutNewFolder() { let s = sheet(); s.rows.removeAll { $0.label == "New Folder" }; #expect(ret(s) != nil) }
}
