import Foundation

/// What counts as a spoken yes, no or stop. Decided here, never by a model.
public enum Words {
    static let filler: Set<String> = ["uh", "um", "er", "please", "terp", "terppilot", "pilot", "hey", "oh", "well", "man", "bro", "thanks", "thank", "you", "just", "so", "and"]
    static let yes: Set<String> = ["yes", "yeah", "yep", "yup", "sure", "absolutely", "definitely", "confirm", "confirmed", "approved", "do it", "go ahead", "go for it", "send it",
                                   "delete it", "yes do it", "of course", "affirmative", "ok do it", "okay do it", "ok yes", "okay yes"]
    static let afterYes: Set<String> = ["yes", "yeah", "yep", "do", "it", "go", "ahead", "for", "that", "that's", "thats", "fine", "right", "correct", "i'm", "im", "sure", "delete",
                                        "send", "remove", "them", "this", "one", "now", "ok", "okay"]
    static let against: Set<String> = ["no", "nope", "nah", "not", "don't", "dont", "stop", "cancel", "never", "wait", "hold", "actually", "but", "leave", "skip", "forget", "abort",
                                       "undo", "instead"]

    private static let notWord = Rule(#"[^\p{L}\p{N}\p{M}' ]+"#)

    public static func clean(_ text: String) -> [String] {
        notWord.replace(text.folding(options: [.caseInsensitive, .diacriticInsensitive, .widthInsensitive], locale: nil).lowercased().replacingOccurrences(of: "’", with: "'"), " ").split(separator: " ").map(String.init)
    }

    static func joined(_ text: String) -> String { clean(text).joined(separator: " ") }

    /// These words as they were written before `clean`, with their accents.
    static func original(_ words: String, in text: String) -> String {
        let want = clean(words), all = text.split(whereSeparator: \.isWhitespace).map { $0.trimmingCharacters(in: .punctuationCharacters) }.filter { !$0.isEmpty }
        guard !want.isEmpty, all.count >= want.count else { return words }
        for i in (0...(all.count - want.count)).reversed() where clean(all[i..<(i + want.count)].joined(separator: " ")) == want { return all[i..<(i + want.count)].joined(separator: " ") }
        return words
    }

    // Names that listeners get wrong in the same few ways, mended before anything else looks at the words.
    private static let names: [(Rule, String)] = [
        (#"\b(?:terp|turp|turb|terb|tarp|turk) ?pilot\b"#, "TerpPilot"), (#"\bhey,? (?:turp|tarp|derp|turf|terb|turk)\b"#, "Hey Terp"),
        (#"\b(?:ex)?cal(?:i|a)?[ -]?draw\b"#, "Excalidraw"), (#"\bo ?b ?s\b"#, "OBS"), (#"\bx ?code\b"#, "Xcode"),
    ].map { (Rule($0.0, .caseInsensitive), $0.1) }

    public static func mend(_ text: String) -> String {
        names.reduce(text) { $1.0.replace($0, $1.1) }.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    // MARK: stop, yes, no

    private static let stop = Rule(#"(?:(?:no|wait|okay|ok|hey|terp|terp ?pilot|please|just|whoa|yo) )*(?:stop|cancel|abort|never ?mind|forget it|hold on|stop (?:it|that|everything|right there|now)|cancel (?:it|that|everything)|forget (?:about )?(?:it|that))(?: (?:please|terp ?pilot|terp|now|it|that))*"#)
    public static func isStop(_ text: String) -> Bool { stop.full(joined(text)) != nil }

    private static let enough = Rule(#"(?:(?:ok|okay|alright|all right|yeah|yep|terp ?pilot|terp|right|perfect|nice|cool|and|just|you can|please) )*(?:stop (?:the )?scroll(?:ing)?|stop there|(?:right )?there|that's (?:good|enough|fine|it|perfect)|enough|hold it|hold up|pause|pause it|pause (?:the )?scroll(?:ing)?|wait|good|quit scrolling|don't scroll)(?: (?:please|now|there|terp ?pilot|terp|for now|thanks|thank you))*"#)
    /// While a page scrolls by itself, more words end it.
    public static func isEnough(_ text: String) -> Bool { enough.full(joined(text)) != nil || isStop(text) }

    private static let doubts = Rule(#"^(?:(?:wait|uh|um|oh|hey) )*(?:are |is |will |did |do )?(?:you|it|that) (?:really )?(?:sure|right|correct)\b"#)
    private static let deeds: [Set<String>] = [["send", "post", "share", "publish", "submit", "reply"], ["delete", "remove", "erase", "trash", "discard", "clear", "empty"], ["buy", "pay", "order", "purchase"]]
    /// "Send it" is no yes to a question about deleting.
    private static func fits(_ said: [String], _ question: String) -> Bool {
        let about = Set(clean(question.contains("in the dialog") ? question : String(question.prefix { $0 != ":" && $0 != "“" })))          // not what stands in the message itself
        return deeds.allSatisfy { $0.isDisjoint(with: said) || !$0.isDisjoint(with: about) }
    }
    /// True for a clear yes to this question, false for a clear no, nil for anything else.
    public static func verdict(_ text: String, to question: String? = nil) -> Bool? {
        if text.contains("?") || doubts.has(joined(text)) { return nil }              // "you sure?" is a question back
        let said = clean(text).filter { !filler.contains($0) }
        if said.isEmpty { return nil }
        if said.count > 8 { return ["no", "nope", "nah", "don't", "dont", "stop", "cancel"].contains(said[0]) ? false : nil }          // "no, send it to ... instead"
        if !against.isDisjoint(with: said) { return false }
        for n in [3, 2, 1] where said.count >= n {
            if yes.contains(said.prefix(n).joined(separator: " ")), Set(said.dropFirst(n)).isSubset(of: afterYes) { return question.map { fits(said, $0) } ?? true ? true : nil }
        }
        return nil
    }

    /// Nothing in it but an answer. "No, delete the lamp order instead" is an answer and a new request.
    public static func onlyAnswer(_ text: String) -> Bool { Set(clean(text)).isSubset(of: filler.union(against).union(afterYes).union(["alone", "be", "yet", "later", "today", "all", "really", "want", "to", "i", "mind", "is", "wrong", "good"])) }

    // MARK: ways of listening

    public enum Mode: Sendable { case hush, loud, dictate }
    private static let lead = #"(?:(?:okay|ok|alright|all right|hey|yo|bro|dude|man|actually|now|and|so|please|well|terp|terp ?pilot|hang on|can you|could you|just|i need you to|i want you to|for now|oh|wait) )*"#
    private static let hush = Rule("^" + lead + #"(?:(?:be|stay|keep) (?:quiet|silent)|(?:stop|quit|no more) talking|shut up|hush|quiet mode|silent mode|don't (?:talk|say anything)|mute yourself|talk less)\b(?! about)(?! off)"#)
    private static let loud = Rule("^" + lead + #"(?:(?:you can|start) (?:talk|speak|talking|speaking)(?: again)?|unmute yourself|talk to me(?: again)?|quiet mode off|(?:turn off|end|stop|leave) (?:quiet|silent) mode|you can unmute)\b"#)
    private static let dictate = Rule("^" + lead + #"(?:type (?:everything|what|whatever) i say|(?:start|take|begin) (?:a )?dictat\w+|dictation(?: mode)?\b(?! (?:mode )?off)|write down everything i say|let me dictate|i'm (?:gonna|going to) dictate)\b"#)
    private static let done = Rule(#"(?:(?:okay|ok|alright|and|now|yeah|terp|terp ?pilot) )*(?:(?:i'm |we're |that's it |all )?done(?: (?:dictating|typing|with that))?|(?:stop|end|finish) (?:dictating|dictation|typing)|dictation off|that's (?:it|all))"#)

    public static func mode(_ text: String) -> Mode? {
        let said = joined(text)
        return dictate.has(said) ? .dictate : loud.has(said) ? .loud : hush.has(said) ? .hush : nil
    }
    public static func endsDictation(_ text: String) -> Bool { done.full(joined(text)) != nil }

    private static let scratch = Rule(#"(?:(?:um|uh|no|wait|okay|oh|actually) )*(?:scratch|delete|erase|undo|remove|forget) (?:that|the last (?:one|bit|part|sentence|line)|that last (?:one|bit|part|sentence|line))"#)
    private static let umStart = Rule(#"^(?:um+|uh+|uhm)[,.]? +"#, .caseInsensitive), um = Rule(#",? \b(?:um+|uh+|uhm)\b,?"#, .caseInsensitive)
    private static let paragraph = Rule(#"[ ,.]*\bnew paragraph\b[,.]? *"#, .caseInsensitive), line = Rule(#"[ ,.]*\b(?:new|next) line\b[,.]? *"#, .caseInsensitive)

    /// One spoken phrase as it should be written, or nil for "scratch that".
    public static func dictated(_ text: String) -> String? {
        if scratch.full(joined(text)) != nil { return nil }
        let t = um.replace(umStart.replace(text.trimmingCharacters(in: .whitespaces), ""), "")
        return line.replace(paragraph.replace(t, "\n\n"), "\n")
    }

    private static let goodbye = Rule(#"(?:(?:okay|ok|alright|all right|cool|great|perfect|thank you|thanks|thank|you|terp ?pilot|terp|well|now|so|that's (?:it|all)(?: for (?:now|today))?|we're done|i'm done|please|just|and|you can|can you|you may|go ahead and|bye|goodbye) )*(?:turn (?:yourself|your self) off|turn off yourself|shut (?:yourself|your self) (?:off|down)|hang up|end (?:the|this) call|stop listening|go to sleep|sign off|(?:good ?bye|bye bye|bye|see you later|see you|talk to you later|good night)(?: terp ?pilot| terp)?)(?: (?:now|please|terp ?pilot|terp|thanks|thank you|bro|man))*"#)
    /// Done, and the microphone should close. "Turn it off" is about something else.
    public static func isGoodbye(_ text: String) -> Bool { goodbye.full(joined(text)) != nil }

    // MARK: when is a sentence over

    private static let half = Rule(#"(?:\.\.+|…)\W*$|\b(?:and|or|but|so|because|then|to|the|a|an|some|of|with|for|like|um|uh)\W*$"#, .caseInsensitive)
    private static let wish = Rule(#"^\W*i(?:'d like| want| need| would like)\b"#, .caseInsensitive)
    private static let telling = Rule(#"^\W*(?:(?:so|well|okay|ok|and|hey|um|also|but)\W+)*(?:i|i'm|i've|i'll|we|we're|we've|my|our|there's|there|it|it's|he|she|they|this|that|the|actually|basically)\b"#, .caseInsensitive)

    /// How many seconds of quiet mean that this is all. After half a sentence more is likely to come.
    public static func settles(_ text: String) -> Double {
        if half.has(text) || stump(text) != nil { return 1.8 }
        if text.contains("?") || wish.has(text) { return 0.7 }
        return telling.has(text) ? 1.4 : 0.75
    }

    private static let begun = Rule(#"(?:(?:hey|ok|okay|please|terp|and|then|now|so|can you|could you|i want you to|i want to|let's) )*(open(?: up)?|launch|go(?: (?:back )?to)?|click(?: on)?|press|tap(?: on)?|hit|select|choose|pick|switch(?: (?:over )?to)?|type(?: in)?|write|search(?: for)?|look for|find|show me|tell me|turn(?: (?:on|off|up|down))?|set|put|add|delete|remove|move|drag|scroll to|bring up|close the|open the|go to the|click the|click on the|press the)(?: (?:the|a|an|my))?"#)
    private static let tiny: Set<String> = ["hi", "no", "ok", "up", "go", "on", "in", "so", "do", "yo", "ya", "me", "we", "it", "ai", "tv", "pc", "hm", "x"]
    private static let hums = Rule(#"(?:(?:u+h*m+|u+h+|h+m+|e+r+m*|a+h+)(?: |$))+"#)
    /// Only the start of a request: "Open", "Click on". Gives what to ask back. A scrap of a word, such as "Sc", is one too.
    public static func stump(_ text: String) -> String? {
        let w = clean(text), t = w.joined(separator: " ")
        if let m = begun.full(t), let v = m[1] { return v.capital + " what?" }
        if half.has(text), w.count < 3, w.allSatisfy({ ["and", "or", "but", "so", "because", "then", "to", "the", "a", "an", "some", "of", "with", "for", "like", "um", "uh"].contains($0) }) { return "Say that again?" }
        if hums.full(t) != nil { return "Say that again?" }
        if w.count == 1, t.count < 3, !tiny.contains(t), Int(t) == nil, t.allSatisfy({ $0.isASCII }) { return "I only caught “\(text.flat)”. Say it again?" }
        return nil
    }
    private static let anew = Rule(#"^(?:(?:please|terp|no|okay|ok|hey|can you|could you) )*(?:open|launch|go|click|press|tap|hit|select|choose|pick|switch|type|write|search|look|find|show|tell|turn|set|put|add|delete|remove|move|drag|scroll|bring|close|quit|play|pause|stop|cancel|never ?mind|forget|what|who|where|when|why|how|yes|no|mute|read|undo|remind|remember)\b"#)
    /// "Open", a pause, "the browser": one request. What begins anew stands by itself.
    public static func whole(_ begun: String, _ rest: String) -> String {
        guard Self.begun.full(joined(begun)) != nil, anew.start(joined(rest)) == nil, stump(rest) == nil else { return rest }
        return begun.trimmingCharacters(in: CharacterSet(charactersIn: " .,…!")) + " " + rest.flat
    }

    // MARK: does it ask for an answer

    private static let polite = Rule(#"^\W*(?:(?:hey|terp|ok|okay|and|so)\W+)*(?:can|could|would|will) you\b"#, .caseInsensitive)
    private static let asks = Rule(#"\b(?:tell (?:me|us)|what|what's|which|who|who's|when|where|why|how|read|explain|summari[sz]e|sum up|short version|tldr|describe|check|is there|are there|do i|did|let me know|find out|look up|count)\b"#, .caseInsensitive)
    /// Is part of the request something to be told, or only something to be done?
    public static func wantsWords(_ text: String) -> Bool { text.contains("?") && !polite.has(text) || asks.has(text) }

    // MARK: voice speed

    private static let speedJunk = Rule(#"[^\p{L}\p{N}.%×' ]+|(?<!\d)\.(?!\d)"#)
    private static let speedLead = #"(?:(?:okay|ok|alright|all right|hey|yo|actually|now|so|please|well|terp|terp ?pilot|can you|could you|would you|will you|just|i need you to|i want you to|i'd like you to|try to) )*"#
    private static let speedTail = #"(?: (?:please|for me|terp ?pilot|terp|now|thanks|thank you))*"#
    private static let speedSoft = #"(?:a (?:little|bit|little bit)|slightly|much|way)"#
    private static let speedUnit = #"(x|×|times|percent|%)"#
    private static let speedReset = Rule(speedLead + #"(?:(?:reset|restore) (?:(?:your|the) )?(?:voice|speech) (?:speed|rate)|(?:set|put|change) (?:(?:your|the) )?(?:voice|speech) (?:speed|rate) (?:back )?(?:to )?(?:normal|default)|(?:normal|default) (?:voice|speech) (?:speed|rate)|(?:speak|talk) (?:at )?(?:your )?(?:normal|default)(?: speed| rate)?)"# + speedTail)
    private static let speedSpeakDelta = Rule(speedLead + #"(?:speak|talk) (?:(?:\#(speedSoft) )|(?:(\d+(?:\.\d+)?)(?: ?\#(speedUnit))? ))?(faster|quicker|speedier|slower)(?: (?:by (\d+(?:\.\d+)?)(?: ?\#(speedUnit))?|\#(speedSoft)))?"# + speedTail)
    private static let speedVoiceDelta = Rule(speedLead + #"(?:(speed up|slow down) (?:your )?(?:voice|speech)(?: (?:by (\d+(?:\.\d+)?)(?: ?\#(speedUnit))?|\#(speedSoft)))?|(?:make )?your (?:voice|speech)(?: (?:speed|rate))? (?:(?:\#(speedSoft) )|(?:(\d+(?:\.\d+)?)(?: ?\#(speedUnit))? ))?(faster|quicker|speedier|slower))"# + speedTail)
    private static let speedSetVoice = Rule(speedLead + #"(?:(?:set|change|put|make|adjust) )?(?:(?:your|the) )?(?:voice|speech) (?:speed|rate)(?: (?:to|at))? (\d+(?:\.\d+)?)(?: ?\#(speedUnit))?"# + speedTail)
    private static let speedSetSpeak = Rule(speedLead + #"(?:speak|talk)(?: at)? (?:(\d+\.\d+)(?: ?\#(speedUnit))?|(\d+(?:\.\d+)?) ?\#(speedUnit)|(\d+(?:\.\d+)?) (?:speed|rate))"# + speedTail)

    /// Parses spoken voice-speed changes like "speak 1.25 faster", "speak faster", "talk slower", or "set voice speed to 1.5".
    public static func voiceSpeed(_ text: String, current: Double) -> Double? {
        let s = speedJunk.replace(text.folding(options: [.caseInsensitive, .diacriticInsensitive, .widthInsensitive], locale: nil).lowercased().replacingOccurrences(of: "’", with: "'"), " ").flat
        guard !s.isEmpty else { return nil }
        func clamp(_ v: Double) -> Double {
            let snapped = (v * 20).rounded() / 20
            return min(2.0, max(0.75, snapped))
        }
        func amount(_ num: String?, _ unit: String?) -> Double? {
            guard let raw = num.flatMap(Double.init), raw > 0 else { return nil }
            let isPercent = unit == "%" || unit == "percent"
            return isPercent || raw >= 50 ? raw / 100.0 : raw
        }
        func applyDelta(faster: Bool, num: String?, unit: String?) -> Double {
            if let n = amount(num, unit) {
                return clamp(faster ? (n > 1.0 && n <= 2.0 ? current * n : current + n) : (n > 1.0 && n <= 2.0 ? current / n : current - n))
            }
            return clamp(faster ? current + 0.15 : current - 0.15)
        }
        if speedReset.full(s) != nil { return 1.0 }
        if let m = speedSpeakDelta.full(s), let dir = m[3] {
            return applyDelta(faster: dir != "slower", num: m[1] ?? m[4], unit: m[2] ?? m[5])
        }
        if let m = speedVoiceDelta.full(s) {
            if let dir = m[1] { return applyDelta(faster: dir == "speed up", num: m[2], unit: m[3]) }
            if let dir = m[6] { return applyDelta(faster: dir != "slower", num: m[4], unit: m[5]) }
        }
        if let m = speedSetVoice.full(s), let n = amount(m[1], m[2]) { return clamp(n) }
        if let m = speedSetSpeak.full(s), let n = amount(m[1] ?? m[3] ?? m[5], m[2] ?? m[4]) { return clamp(n) }
        return nil
    }
}
