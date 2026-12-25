import Foundation

/// One ability that stands by itself: the words that ask for it, the step a brain writes for it, what it asks first, and the doing.
///
/// A knack keeps nothing in itself. What has to last is in `Moment.store`, so two of them never share a state by accident.
/// What it needs macOS for is in a file of its own beside it, so that everything else can be tested anywhere.
public protocol Knack: Sendable {
    /// The values of "do" that are its own.
    var acts: Set<String> { get }
    /// For the planner: one line for each step, with an example. Nothing if only the user's own words start it.
    var guide: String { get }
    /// The step for these words, without a model, or nothing. `said` is plain: small letters, no signs, no politeness. `text` is as it was heard.
    /// All of the sentence has to be understood. Half of it is the brain's business.
    func asked(_ said: String, _ text: String) -> [String: String]?
    /// What to ask before it, or nothing. `spoken`: what the user said, so that a step a page has talked a model into can be told from one they wanted.
    func question(_ step: Step, spoken: String) -> String?
    /// What it did, for the bar and the history.
    func told(_ step: Step) -> String
    /// Does it, and gives what to say, or "". Throws `Trouble` if it did not work, and `Pass` if a brain should try.
    func serve(_ step: Step, _ m: Moment) throws -> String
    /// What a brain should know about it, or "".
    func facts(_ m: Moment) -> String
    /// Asked every other second: what is to be told or done now, without anybody asking.
    func due(_ m: Moment) -> [Due]
}
public extension Knack {
    var guide: String { "" }
    func question(_ step: Step, spoken: String) -> String? { nil }
    func told(_ step: Step) -> String { step.act.capital }
    func facts(_ m: Moment) -> String { "" }
    func due(_ m: Moment) -> [Due] { [] }
}

/// It is not for this knack after all.
public struct Pass: Error { public init() {} }

public enum Due: Equatable, Sendable {
    case say(String)
    /// With a sound, such as an alarm.
    case ring(String)
    /// A request the user made for this moment. It goes the same way as one that is spoken, so it asks before anything that needs a yes.
    case run(String)
}

/// What a knack gets to work with.
public struct Moment {
    public let screen: Screen?, store: Store
    /// The way back, for "undo".
    public let keep: (@escaping () throws -> Void) -> Void
    /// Asked again and again by whatever takes longer than a moment.
    public let stopped: () -> Bool
    /// Nothing outside of this program is touched.
    public let practice: Bool
    /// Is this app, site or name one that the user keeps private?
    public let isPrivate: (String) -> Bool

    public init(screen: Screen? = nil, store: Store, practice: Bool = true, isPrivate: @escaping (String) -> Bool = { _ in false }, stopped: @escaping () -> Bool = { false }, keep: @escaping (@escaping () throws -> Void) -> Void = { _ in }) {
        self.screen = screen; self.store = store; self.practice = practice; self.isPrivate = isPrivate; self.stopped = stopped; self.keep = keep
    }
    public func check() throws { if stopped() { throw Halt() } }
}

public enum Knacks {
    /// Asked in this order.
    public static let all: [any Knack] = [
    ]

    static let acts = all.reduce(into: Set<String>()) { $0.formUnion($1.acts) }
    static func of(_ act: String) -> (any Knack)? { all.first { $0.acts.contains(act) } }

    /// The one step for these words, or nothing.
    static func asked(_ text: String) -> [String: String]? {
        let said = Reflexes.plain(text)
        return said.isEmpty ? nil : all.lazy.compactMap { $0.asked(said, text) }.first
    }
    static func question(_ step: Step, spoken: String) -> String? { of(step.act)?.question(step, spoken: spoken) }

    /// For the planner, below the steps that everybody has.
    static let guide: String = {
        let lines = all.map(\.guide).filter { !$0.isEmpty }
        return lines.isEmpty ? "" : "\n\nMore steps, for what they say. What they find is told to you. End with done and no expect after them:\n" + lines.joined(separator: "\n")
    }()
}
