import SwiftUI
import TerpCore

@MainActor @Observable final class Nav {
    enum Place: String, CaseIterable, Identifiable {
        case home, history, routines, memory, settings
        var id: String { rawValue }
        var icon: String { switch self { case .home: "waveform"; case .history: "clock"; case .routines: "repeat"; case .memory: "bookmark"; case .settings: "gearshape" } }
    }
    var at = Place.home
}

struct MainView: View {
    var terp: Assistant
    @Bindable var nav: Nav
    var body: some View {
        Group {
            if terp.prefs.ready {
                HStack(spacing: 0) {
                    side
                    Rectangle().fill(Look.hair.opacity(0.6)).frame(width: 1).ignoresSafeArea()
                    ZStack {
                        switch nav.at {
                        case .home: Home(terp: terp)
                        case .history: HistoryPage(terp: terp)
                        case .routines: RoutinesPage(terp: terp)
                        case .memory: MemoryPage(terp: terp)
                        case .settings: SettingsPage(terp: terp)
                        }
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
            } else { Welcome(terp: terp) }
        }
        .frame(minWidth: 860, minHeight: 620)
        .background(Look.deep).ignoresSafeArea()
        .foregroundStyle(Look.ink).tint(Look.lime).preferredColorScheme(.dark)
    }

    private var side: some View {
        VStack(alignment: .leading, spacing: 3) {
            HStack(spacing: 9) { Mark(mood: terp.open ? terp.mood : .on, levels: terp.open ? terp.levels : nil, size: 22); Text("TerpPilot").font(.wide(14)) }.padding(.leading, 9).padding(.bottom, 20).padding(.top, 50)
            ForEach(Array(Nav.Place.allCases.enumerated()), id: \.element) { i, p in
                SideButton(place: p, on: nav.at == p) { nav.at = p }.keyboardShortcut(KeyEquivalent(Character("\(i + 1)")), modifiers: .command)
            }
            Spacer()
            VStack(alignment: .leading, spacing: 8) {
                Key(text: terp.shortcut)
                Text("Tap to talk, or hold it while you speak.").font(.system(size: 12)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
            }.padding(.horizontal, 10).padding(.bottom, 18)
        }
        .padding(.horizontal, 12).frame(width: 192).background(Look.solid)
    }
}

private struct SideButton: View {
    var place: Nav.Place, on: Bool, go: () -> Void
    @State private var over = false
    var body: some View {
        Button(action: go) {
            HStack(spacing: 10) {
                Image(systemName: place.icon).font(.system(size: 13, weight: .medium)).frame(width: 18).foregroundStyle(on ? Look.lime : Look.dim)
                Text(place.rawValue.capital).font(.system(size: 14, weight: on ? .semibold : .regular)).foregroundStyle(on ? Look.ink : Look.ink.opacity(0.78))
                Spacer(minLength: 0)
            }
            .padding(.horizontal, 9).frame(height: 34).background(on ? Look.soft : over ? Look.softer : .clear, in: .rect(cornerRadius: 10)).contentShape(.rect)
        }
        .buttonStyle(.plain).onHover { over = $0 }.accessibilityAddTraits(on ? .isSelected : [])
    }
}

// MARK: home

struct Home: View {
    var terp: Assistant
    @State private var text = ""
    @FocusState private var writing: Bool

    private var head: String { terp.line.isEmpty ? (terp.muted ? "Muted" : terp.open ? "Listening" : "What should I do?") : terp.line }
    private var under: String {
        if !terp.sub.isEmpty { return terp.sub }
        if terp.phase == .holding { return terp.open ? "Say yes or no" : "Nothing happens until you answer" }
        if terp.phase == .working { return "Working" }
        if !terp.took.isEmpty { return terp.took }
        if terp.yours { return "Go on, or pause and I start" }
        if terp.muted { return "Terp hears nothing until you unmute it" }
        return terp.open ? "Say it in your own words" : "Press \(terp.shortcut) in any app and talk, or type it here"
    }

    var body: some View {
        VStack(spacing: 0) {
            if !terp.permits.enough { Missing(terp: terp).padding(.top, 44).padding(.horizontal, 36) }
            Spacer(minLength: 20)
            VStack(spacing: 10) {
                Text(head).font(head.count > 130 ? .system(size: 18, weight: .medium) : .wide(head.count > 60 ? 22 : head.count > 26 ? 27 : 34)).multilineTextAlignment(.center).lineLimit(head.count > 130 ? 8 : 3).textSelection(.enabled).truncationMode(terp.yours ? .head : .tail).lineSpacing(3)
                    .contentTransition(.opacity).animation(.easeOut(duration: 0.15), value: head)
                HStack(spacing: 10) {
                    Text(under).font(.system(size: 15)).foregroundStyle(Look.dim).lineLimit(1)
                    if terp.undoable && !terp.busy { Button("Undo") { terp.undo() }.buttonStyle(Pill(tall: 26)) }
                }.frame(height: 26)
            }
            .frame(maxWidth: 600, minHeight: 96, alignment: .bottom).padding(.horizontal, 30)
            .accessibilityElement(children: .contain).accessibilityAddTraits(.updatesFrequently)

            Field(levels: terp.levels, mood: terp.mood, speaking: terp.speaking).frame(maxWidth: .infinity).frame(minHeight: 120, idealHeight: 210, maxHeight: 230).padding(.top, -24)

            if terp.phase == .holding { HoldCard(terp: terp).frame(maxWidth: 560).padding(.horizontal, 30) } else { entry.frame(maxWidth: 560).padding(.horizontal, 30) }
            Group { if terp.alarms.isEmpty && terp.watches.isEmpty { Tries(terp: terp) } else { Alarms(terp: terp) } }.frame(maxWidth: 560).padding(.horizontal, 30).padding(.top, 20).opacity(terp.busy ? 0 : 1).disabled(terp.busy).accessibilityHidden(terp.busy)
            Spacer(minLength: 26)
        }
        .animation(Look.ease, value: terp.phase)
    }

    private var entry: some View {
        HStack(spacing: 8) {
            TextField("Tell Terp what to do", text: $text).textFieldStyle(.plain).font(.system(size: 16)).focused($writing).onSubmit(send).padding(.leading, 20)
            if terp.phase == .working || terp.speaking { Button("Stop") { terp.stop() }.buttonStyle(Pill(tall: 40)) }
            else if !text.trimmingCharacters(in: .whitespaces).isEmpty { Button(action: send) { Image(systemName: "arrow.up").font(.system(size: 16, weight: .bold)).foregroundStyle(Look.onLime).frame(width: 40, height: 40).background(Look.lime, in: .circle) }.buttonStyle(.plain).accessibilityLabel("Send") }
            else {
                Button { terp.toggle() } label: {
                    Image(systemName: terp.open ? "stop.fill" : "mic.fill").font(.system(size: terp.open ? 13 : 16, weight: .semibold)).foregroundStyle(terp.open ? Look.ink : Look.onLime)
                        .frame(width: 40, height: 40).background(terp.open ? AnyShapeStyle(.white.opacity(0.14)) : AnyShapeStyle(Look.lime), in: .circle).contentTransition(.symbolEffect(.replace))
                }.buttonStyle(.plain).help(terp.open ? "Stop listening" : "Talk").accessibilityLabel(terp.open ? "Stop listening" : "Talk")
            }
        }
        .padding(7).background(Look.softer, in: .capsule).overlay(Capsule().strokeBorder(writing ? .white.opacity(0.24) : Look.hair)).animation(.easeOut(duration: 0.12), value: writing)
    }
    private func send() { let t = text; text = ""; terp.said(t) }
}

private struct HoldCard: View {
    var terp: Assistant
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Asked(text: terp.question, tall: 190)
            HStack(spacing: 8) {
                Button { terp.click(false) } label: { Text("No, leave it") }.buttonStyle(Pill(tall: 42, wide: true)).keyboardShortcut(.cancelAction)
                Button { terp.click(true) } label: { Text("Yes, do it") }.buttonStyle(Pill(kind: .amber, tall: 42, wide: true))
            }
        }
        .padding(16).background(Look.softer, in: .rect(cornerRadius: 22)).overlay(RoundedRectangle(cornerRadius: 22).strokeBorder(Look.amber, lineWidth: 1.5))
    }
}

/// Things to say, for the first days.
private struct Tries: View {
    var terp: Assistant
    private let all = ["Open Calculator", "Search YouTube for lofi", "Turn the volume to 30", "Safari left, Notes right", "Show numbers", "Tell me when this is done"]
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Try saying").font(.system(size: 13, weight: .medium)).foregroundStyle(Look.dim).padding(.leading, 20)
            LazyVGrid(columns: [GridItem(.flexible(), spacing: 4), GridItem(.flexible(), spacing: 4)], spacing: 0) { ForEach(all, id: \.self) { t in TryRow(text: t) { terp.request(t) } } }.padding(.horizontal, 8)
        }
    }
    private struct TryRow: View {
        var text: String, go: () -> Void
        @State private var over = false
        var body: some View {
            Button(action: go) { Text(text).font(.system(size: 14.5)).foregroundStyle(over ? Look.lime : Look.ink.opacity(0.88)).frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, 12).frame(height: 32).background(over ? Look.softer : .clear, in: .rect(cornerRadius: 9)).contentShape(.rect) }
                .buttonStyle(.plain).onHover { over = $0 }
        }
    }
}

private struct Alarms: View {
    var terp: Assistant
    var body: some View {
        Block {
            ForEach(terp.watches) { w in
                HStack(spacing: 12) {
                    Image(systemName: "eye").foregroundStyle(Look.lime).frame(width: 20)
                    Text("Waiting for \(w.what)").font(.system(size: 15, weight: .medium)).lineLimit(1).truncationMode(.middle)
                    Spacer()
                    Button { terp.remove(w) } label: { Image(systemName: "xmark") }.buttonStyle(RoundIcon(size: 26)).accessibilityLabel("Stop waiting for \(w.what)")
                }
            }
            ForEach(terp.alarms.prefix(3)) { a in
                HStack(spacing: 12) {
                    Image(systemName: "timer").foregroundStyle(Look.lime).frame(width: 20)
                    Text(a.what.isEmpty ? "Timer" : (a.what.hasPrefix("to ") ? String(a.what.dropFirst(3)) : a.what).capital).font(.system(size: 15, weight: .medium)).lineLimit(1)
                    Spacer()
                    Text(timerInterval: Date()...max(Date(), a.at), countsDown: true).font(.system(size: 15).monospacedDigit()).foregroundStyle(Look.dim)
                    Button { terp.remove(a) } label: { Image(systemName: "xmark") }.buttonStyle(RoundIcon(size: 26)).accessibilityLabel(a.what.isEmpty ? "Cancel timer" : "Cancel timer for \(a.what)")
                }
            }
            if terp.alarms.count > 3 { Text("and \(terp.alarms.count - 3) more, later").font(.system(size: 13)).foregroundStyle(Look.dim) }
        }
    }
}

private struct Missing: View {
    var terp: Assistant
    var body: some View {
        HStack(spacing: 14) {
            Image(systemName: "hand.raised.fill").foregroundStyle(Look.amber).font(.system(size: 17))
            VStack(alignment: .leading, spacing: 2) {
                Text(terp.permits.hands ? "Terp can't hear you yet" : "Terp can't see your windows yet").font(.system(size: 14, weight: .semibold))
                Text(terp.permits.hands ? "Allow the microphone, or just type." : "Turn on \(terp.permits.appName) in System Settings › Privacy & Security › Accessibility. Opening apps and websites already works.").font(.system(size: 13)).foregroundStyle(Look.dim)
            }
            Spacer()
            if !terp.permits.hands && terp.permits.askedHands && terp.permits.isAppBundle {
                Button("Show app") { terp.permits.revealApp() }.buttonStyle(Pill())
            }
            Button(!terp.permits.hands && terp.permits.askedHands ? "Open Settings" : "Allow") { terp.permits.hands ? terp.permits.askMic() : terp.permits.askHands() }.buttonStyle(Pill(kind: .amber))
        }
        .padding(14).background(Look.softer, in: .rect(cornerRadius: 16)).overlay(RoundedRectangle(cornerRadius: 16).strokeBorder(Look.amber.opacity(0.4)))
    }
}

// MARK: history

struct HistoryPage: View {
    var terp: Assistant
    @State private var find = ""
    @State private var open: Set<UUID> = []
    @State private var sure = false
    private var days: [(String, [Record])] {
        let w = find.trimmingCharacters(in: .whitespaces).lowercased(), c = Calendar.current
        var out: [(String, [Record])] = []
        for r in terp.history where w.isEmpty || (r.goal + " " + r.say).lowercased().contains(w) {
            let d = c.isDateInToday(r.at) ? "Today" : c.isDateInYesterday(r.at) ? "Yesterday" : c.isDate(r.at, equalTo: Date(), toGranularity: .year) ? r.at.formatted(.dateTime.weekday(.wide).day().month(.wide)) : r.at.formatted(.dateTime.day().month(.wide).year())
            if out.last?.0 == d { out[out.count - 1].1.append(r) } else { out.append((d, [r])) }
        }
        return out
    }
    var body: some View {
        Page(title: "History") {
            if !terp.history.isEmpty {
                HStack(spacing: 7) { Image(systemName: "magnifyingglass").font(.system(size: 12)).foregroundStyle(Look.dim); TextField("Search", text: $find).textFieldStyle(.plain).font(.system(size: 14)) }
                    .padding(.horizontal, 12).frame(width: 190, height: 32).background(Look.softer, in: .capsule).overlay(Capsule().strokeBorder(Look.hair))
            }
        } content: {
            if terp.history.isEmpty { Empty(title: "Nothing asked yet", hint: "Press \(terp.shortcut) and tell Terp to open something. What you ask, what it did and how long it took shows up here.") }
            else if days.isEmpty { Empty(title: "Nothing with “\(find)”", hint: "Try a shorter word.") }
            ForEach(days, id: \.0) { day, rows in
                Heading(text: day).padding(.top, day == days.first?.0 ? -26 : 0)
                Block { ForEach(rows) { r in HistoryRow(r: r, open: open.contains(r.id)) { withAnimation(Look.ease) { if open.remove(r.id) == nil { open.insert(r.id) } } } again: { terp.request(r.goal) } } }
            }
            if !terp.history.isEmpty && find.isEmpty {
                Button("Clear history") { sure = true }.buttonStyle(Pill()).padding(.top, 24)
                    .confirmationDialog("Clear all of the history?", isPresented: $sure) { Button("Clear history", role: .destructive) { terp.clearHistory() } } message: { Text("This cannot be undone.") }
            }
        }
    }
}

private struct HistoryRow: View {
    var r: Record, open: Bool, toggle: () -> Void, again: () -> Void
    @State private var over = false
    private var tone: Color { switch r.status { case .done, .answer, .ask: Look.dim; case .stopped, .declined: Look.off; default: Look.red } }
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Button(action: toggle) {
                HStack(alignment: .firstTextBaseline, spacing: 14) {
                    Text(r.at.formatted(date: .omitted, time: .shortened)).modifier(Small()).frame(width: 64, alignment: .leading)
                    VStack(alignment: .leading, spacing: 3) {
                        Text(r.goal).font(.system(size: 15, weight: .medium)).lineLimit(open ? nil : 1)
                        Text(r.say).font(.system(size: 14)).foregroundStyle(tone).lineLimit(open ? nil : 1).lineSpacing(2)
                    }
                    Spacer(minLength: 8)
                    HStack(spacing: 5) {
                        if !r.usedModel { Image(systemName: "bolt.fill").font(.system(size: 9)).foregroundStyle(Look.lime).help("Handled without a model").accessibilityLabel("Handled without a model") }
                        Text(r.ms < 100 ? "\(r.ms) ms" : String(format: "%.1f s", Double(r.ms) / 1000)).modifier(Small())
                    }
                }.contentShape(.rect)
            }.buttonStyle(.plain)
            if open {
                VStack(alignment: .leading, spacing: 5) {
                    ForEach(Array(r.steps.enumerated()), id: \.offset) { i, s in HStack(alignment: .firstTextBaseline, spacing: 9) { Text("\(i + 1)").modifier(Small()).frame(width: 16, alignment: .trailing); Text(s).font(.system(size: 13.5)).foregroundStyle(Look.ink.opacity(0.85)) } }
                    Button("Do it again", action: again).buttonStyle(Pill(tall: 30)).padding(.top, 6)
                }.padding(.leading, 78).transition(.opacity)
            }
        }
    }
}

// MARK: routines

struct RoutinesPage: View {
    var terp: Assistant
    @State private var editing: Routine?
    var body: some View {
        Page(title: "Routines") { Button("New routine") { editing = Routine(name: "", goals: [""]) }.buttonStyle(Pill(kind: terp.routines.isEmpty ? .main : .quiet)) } content: {
            if terp.routines.isEmpty { Empty(title: "One phrase, several things", hint: "Say “when I say stream mode, open OBS, mute the sound and turn on dark mode”. From then on, “stream mode” does all of it. Or make one here.") }
            else {
                Block {
                    ForEach(terp.routines) { r in
                        HStack(alignment: .center, spacing: 12) {
                            VStack(alignment: .leading, spacing: 3) {
                                Text("“\(r.name.capital)”").font(.system(size: 15, weight: .medium))
                                Text(r.goals.joined(separator: ", then ")).font(.system(size: 14)).foregroundStyle(Look.dim).lineLimit(2).lineSpacing(2)
                            }
                            Spacer(minLength: 10)
                            Button { editing = r } label: { Image(systemName: "pencil") }.buttonStyle(RoundIcon()).help("Change").accessibilityLabel("Change \(r.name)")
                            Button("Run") { terp.run(r) }.buttonStyle(Pill()).disabled(terp.busy).accessibilityLabel("Run \(r.name)")
                        }
                    }
                }
            }
        }
        .sheet(item: $editing) { r in RoutineSheet(r: r, exists: terp.routines.contains { $0.id == r.id }, taken: Set(terp.routines.filter { $0.id != r.id }.map(\.name))) { terp.keep($0) } remove: { terp.remove(r) } }
    }
}

private struct RoutineSheet: View {
    @State var r: Routine
    private struct Goal: Identifiable { let id = UUID(); var text: String }
    @State private var goals: [Goal] = []
    var exists: Bool, taken: Set<String>, save: (Routine) -> Void, remove: () -> Void
    @Environment(\.dismiss) private var dismiss
    /// Some words mean something else already, and two routines cannot share a name.
    private var clash: String? {
        let n = Words.clean(r.name).joined(separator: " ")
        return taken.contains(n) ? "There is a routine with that name." : !n.isEmpty && (Words.isStop(n) || Words.verdict(n) != nil || Words.mode(n) != nil) ? "Those words mean something else already." : nil
    }
    private var good: Bool { clash == nil && !Words.clean(r.name).isEmpty && goals.contains { !$0.text.trimmingCharacters(in: .whitespaces).isEmpty } }
    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            Text(exists ? "Change routine" : "New routine").font(.wide(19))
            VStack(alignment: .leading, spacing: 7) { Text("When I say").font(.system(size: 13)).foregroundStyle(Look.dim); Box(text: $r.name, hint: "stream mode").accessibilityLabel("When I say"); if let clash { Text(clash).font(.system(size: 13)).foregroundStyle(Look.red) } }
            VStack(alignment: .leading, spacing: 7) {
                Text("Do this, in order").font(.system(size: 13)).foregroundStyle(Look.dim)
                ForEach($goals) { $g in
                    let i = goals.firstIndex { $0.id == g.id } ?? 0
                    HStack(spacing: 6) {
                        Box(text: $g.text, hint: ["open OBS", "mute the sound", "turn on dark mode"][i % 3]).accessibilityLabel("Step \(i + 1)")
                        if goals.count > 1 { Button { goals.removeAll { $0.id == g.id } } label: { Image(systemName: "minus") }.buttonStyle(RoundIcon(size: 28)).accessibilityLabel("Remove step \(i + 1)") }
                    }
                }
                if goals.count < 12 { Button { goals.append(Goal(text: "")) } label: { Label("Add a step", systemImage: "plus") }.buttonStyle(Pill(tall: 30)) }
            }
            HStack {
                if exists { Button("Delete routine") { remove(); dismiss() }.buttonStyle(Pill()) }
                Spacer()
                Button("Cancel") { dismiss() }.buttonStyle(Pill()).keyboardShortcut(.cancelAction)
                Button("Save") { r.name = Words.clean(r.name).joined(separator: " "); r.goals = goals.map { $0.text.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }; save(r); dismiss() }.buttonStyle(Pill(kind: .main)).keyboardShortcut(.defaultAction).disabled(!good)
            }
        }
        .onAppear { if goals.isEmpty { goals = r.goals.map { Goal(text: $0) } } }
        .padding(24).frame(width: 440).background(Look.solid).foregroundStyle(Look.ink).preferredColorScheme(.dark)
    }
}

struct Box: View {
    @Binding var text: String
    var hint: String, secret = false
    @FocusState private var on: Bool
    var body: some View {
        Group { if secret { SecureField(hint, text: $text) } else { TextField(hint, text: $text) } }.textFieldStyle(.plain).font(.system(size: 14)).focused($on)
            .padding(.horizontal, 12).frame(height: 34).background(Look.softer, in: .rect(cornerRadius: 10)).overlay(RoundedRectangle(cornerRadius: 10).strokeBorder(on ? .white.opacity(0.28) : Look.hair))
    }
}

// MARK: memory

struct MemoryPage: View {
    var terp: Assistant
    var body: some View {
        Page(title: "Memory") {
            if terp.notes.isEmpty { Empty(title: "Nothing remembered yet", hint: "Say “remember that my mom's birthday is on the 4th of May”. Terp uses these notes for every request, and you can remove any of them here.") }
            else {
                Block { ForEach(terp.notes, id: \.self) { n in HStack(spacing: 12) { Text(n).font(.system(size: 15)).lineSpacing(3).textSelection(.enabled); Spacer(minLength: 10); Button("Forget") { terp.forget(n) }.buttonStyle(Pill(tall: 30)).accessibilityLabel("Forget: \(n)") } } }
                Text("Kept on this Mac. With each longer request they also go to the brain you chose.").font(.system(size: 13)).foregroundStyle(Look.dim).padding(.top, 14).padding(.leading, 2)
            }
        }
    }
}
