import Foundation

/// How another program on this Mac gives Terp a task and reads what came of it: one line of JSON in, one line out, over a socket in the user's own Library
/// that only this user can open. It is closed unless the user opens it in Settings. A program can ask, wait, say no and stop. It can never say yes:
/// that stays with the person at the Mac.
public enum Door {
    public struct Ask: Codable, Sendable, Equatable {
        public var verb: String, text: String?, id: Int?, wait: Double?
        public init(verb: String, text: String? = nil, id: Int? = nil, wait: Double? = nil) { self.verb = verb; self.text = text; self.id = id; self.wait = wait }
    }
    /// `ok`: what was asked for is so. For `wait` that means the task is finished and worked.
    /// `state`: idle, working, asking (Terp waits for a yes or no at the Mac), finished, or off.
    public struct Reply: Codable, Sendable, Equatable {
        public var ok: Bool, state: String, id: Int?, status: String?, say: String?, question: String?, steps: [String]?, ms: Int?, error: String?, version: String?
        public init(ok: Bool, state: String, id: Int? = nil, status: String? = nil, say: String? = nil, question: String? = nil, steps: [String]? = nil, ms: Int? = nil, error: String? = nil, version: String? = nil) {
            self.ok = ok; self.state = state; self.id = id; self.status = status; self.say = say; self.question = question; self.steps = steps; self.ms = ms; self.error = error; self.version = version
        }
        public static func no(_ why: String, state: String = "idle") -> Reply { Reply(ok: false, state: state, error: why) }
        /// One line, whatever is in it.
        public var line: String {
            let j = JSONEncoder(); j.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
            return (try? j.encode(self)).map { String(decoding: $0, as: UTF8.self) } ?? #"{"ok":false,"state":"off","error":"the answer could not be written"}"#
        }
    }

    /// The tasks that came through the door, by number. One at a time.
    public struct Jobs: Sendable {
        public private(set) var now: Int?, last = 0
        private var results: [Int: Reply] = [:]
        public init() {}
        public mutating func begin() -> Int { last += 1; now = last; return last }
        /// The job that runs is over. Nothing if none came through the door.
        public mutating func end(status: Pilot.Status, say: String, steps: [String], ms: Int) {
            guard let id = now else { return }
            now = nil
            results[id] = Reply(ok: [.done, .answer].contains(status), state: "finished", id: id, status: status.rawValue, say: say, steps: steps, ms: ms)
            for old in results.keys where old <= id - 20 { results[old] = nil }
        }
        public func result(_ id: Int) -> Reply? { results[id] }
    }

    public static let off = "TerpPilot is not open, or “Let other programs give it tasks” is off in its Settings"
    public static let usage = """
        TerpPilot agent status                      is it there, and what is it doing
        TerpPilot agent send "what to do" [--wait S]  give it a task; with --wait, stay until it is over, at most S seconds
        TerpPilot agent wait [ID] [--timeout S]     stay until that task (or the last one) is over, at most S seconds (60)
        TerpPilot agent answer no | "words"         say no to what it asks, or answer a question it asked back. A yes is given at the Mac only
        TerpPilot agent stop                        stop what it is doing
        Prints one line of JSON. Ends with 0 if that is so or the task worked, with 2 if not.
        """

    /// What the words after "agent" ask for, and how long to stay for the answer.
    public static func parse(_ args: [String]) -> (ask: Ask, patience: Double)? {
        guard let verb = args.first else { return nil }
        var rest = Array(args.dropFirst()), seconds: Double?
        for flag in ["--wait", "--timeout"] {
            while let i = rest.firstIndex(of: flag) {
                guard i + 1 < rest.count, let s = Double(rest[i + 1]), s >= 0, s <= 3600 else { return nil }
                seconds = s; rest.removeSubrange(i...(i + 1))
            }
        }
        switch verb {
        case "status", "stop": return rest.isEmpty && seconds == nil ? (Ask(verb: verb), 10) : nil
        case "send": return rest.count == 1 && !rest[0].trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? (Ask(verb: verb, text: rest[0], wait: seconds), (seconds ?? 0) + 10) : nil
        case "wait":
            guard rest.count <= 1, rest.first.map({ Int($0) != nil }) ?? true else { return nil }
            return (Ask(verb: verb, id: rest.first.flatMap { Int($0) }, wait: seconds ?? 60), (seconds ?? 60) + 10)
        case "answer": return rest.count == 1 && seconds == nil && !rest[0].trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? (Ask(verb: verb, text: rest[0]), 10) : nil
        default: return nil
        }
    }

    /// The whole of `TerpPilot agent …`: gives what to print, and what to end with.
    public static func run(_ args: [String], at path: String) -> (line: String, code: Int32) {
        guard let (ask, patience) = parse(args) else { return (Reply.no("I don't know that. " + usage.replacingOccurrences(of: "\n", with: " | "), state: "off").line, 2) }
        let r = call(ask, at: path, patience: patience) ?? .no(off, state: "off")
        return (r.line, r.ok ? 0 : 2)
    }

    public static func path(in folder: URL) -> String { folder.appendingPathComponent("door.sock").path }

    // MARK: the socket

    private static func address(_ path: String) -> sockaddr_un? {
        var a = sockaddr_un(); a.sun_family = sa_family_t(AF_UNIX)
        let bytes = Array(path.utf8)
        guard bytes.count < MemoryLayout.size(ofValue: a.sun_path) else { return nil }
        withUnsafeMutableBytes(of: &a.sun_path) { $0.copyBytes(from: bytes) }
        return a
    }
    private static func line(from fd: Int32, most: Int = 1 << 20) -> Data? {
        var all = Data(), one = [UInt8](repeating: 0, count: 4096)
        while all.count < most {
            let n = read(fd, &one, one.count)
            if n <= 0 { break }
            if let end = one[..<n].firstIndex(of: 10) { all.append(contentsOf: one[..<end]); return all }
            all.append(contentsOf: one[..<n])
        }
        return all.isEmpty ? nil : all
    }
    private static func send(_ text: String, to fd: Int32) {
        let bytes = Array((text + "\n").utf8)
        var sent = 0
        while sent < bytes.count {
            let n = bytes[sent...].withUnsafeBytes { write(fd, $0.baseAddress, $0.count) }
            if n <= 0 { return }
            sent += n
        }
    }

    /// One question to the app that is open. Nothing if nobody is there.
    public static func call(_ ask: Ask, at path: String, patience: Double = 10) -> Reply? {
        guard var a = address(path), let body = try? JSONEncoder().encode(ask) else { return nil }
        let fd = socket(AF_UNIX, SOCK_STREAM, 0)
        guard fd >= 0 else { return nil }
        defer { close(fd) }
        var on: Int32 = 1; setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &on, socklen_t(MemoryLayout<Int32>.size))
        var t = timeval(tv_sec: Int(patience), tv_usec: 0); setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &t, socklen_t(MemoryLayout<timeval>.size))
        let joined = withUnsafePointer(to: &a) { $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { connect(fd, $0, socklen_t(MemoryLayout<sockaddr_un>.size)) } }
        guard joined == 0 else { return nil }
        send(String(decoding: body, as: UTF8.self), to: fd)
        guard let d = line(from: fd) else { return nil }
        return try? JSONDecoder().decode(Reply.self, from: d)
    }

    /// The side of the app. Open as long as it is kept.
    public final class Server: @unchecked Sendable {
        private let fd: Int32, path: String
        private let lock = NSLock()
        private var closed = false

        /// Nothing if the socket could not be made, such as when another TerpPilot has it.
        public init?(at path: String, answer: @escaping @Sendable (Ask) async -> Reply) {
            guard var a = Door.address(path) else { return nil }
            // One that nobody answers on is left over from a start that ended badly.
            if FileManager.default.fileExists(atPath: path) { if Door.call(Ask(verb: "status"), at: path, patience: 2) != nil { return nil }; unlink(path) }
            let fd = socket(AF_UNIX, SOCK_STREAM, 0)
            guard fd >= 0 else { return nil }
            // The folder it lies in is the user's alone, so it is from the first moment. The mask of the whole app is not touched for it.
            let bound = withUnsafePointer(to: &a) { $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { bind(fd, $0, socklen_t(MemoryLayout<sockaddr_un>.size)) } }
            guard bound == 0, listen(fd, 8) == 0 else { close(fd); return nil }
            chmod(path, 0o600)
            self.fd = fd; self.path = path
            let t = Thread { [weak self, fd] in
                while true {
                    let c = accept(fd, nil, nil)
                    if c < 0 { if self?.isClosed ?? true { return }; if errno == EINTR { continue }; return }
                    var on: Int32 = 1; setsockopt(c, SOL_SOCKET, SO_NOSIGPIPE, &on, socklen_t(MemoryLayout<Int32>.size))
                    var t = timeval(tv_sec: 5, tv_usec: 0); setsockopt(c, SOL_SOCKET, SO_RCVTIMEO, &t, socklen_t(MemoryLayout<timeval>.size))
                    // Only this user, whatever the file says.
                    var uid: uid_t = 0, gid: gid_t = 0
                    guard getpeereid(c, &uid, &gid) == 0, uid == getuid() else { close(c); continue }
                    Task.detached {
                        defer { close(c) }
                        guard let d = Door.line(from: c, most: 1 << 16), let ask = try? JSONDecoder().decode(Ask.self, from: d) else { return Door.send(Reply.no("that was no request").line, to: c) }
                        Door.send(await answer(ask).line, to: c)
                    }
                }
            }
            t.name = "TerpPilot door"; t.start()
        }
        private var isClosed: Bool { lock.withLock { closed } }
        public func shut() {
            let was = lock.withLock { let w = closed; closed = true; return w }
            if !was { unlink(path); close(fd) }
        }
        deinit { shut() }
    }
}
