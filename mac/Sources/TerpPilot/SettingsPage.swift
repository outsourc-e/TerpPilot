import AVFoundation
import ServiceManagement
import SwiftUI
import TerpCore

private struct Line<Right: View>: View {
    var title: String, about = ""
    @ViewBuilder var right: Right
    var body: some View {
        HStack(alignment: .center, spacing: 18) {
            VStack(alignment: .leading, spacing: 3) {
                Text(title).font(.system(size: 15, weight: .medium))
                if !about.isEmpty { Text(about).font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true) }
            }
            Spacer(minLength: 12)
            right
        }
    }
}

struct SettingsPage: View {
    @Bindable var terp: Assistant
    @State private var login = SMAppService.mainApp.status == .enabled
    @State private var voices: [AVSpeechSynthesisVoice] = []
    var body: some View {
        Page(title: "Settings") {
            Heading(text: "Brain").padding(.top, -26)
            BrainPicker(terp: terp)
            Heading(text: "Talking")
            Block {
                Line(title: "Shortcut", about: terp.shortcutTaken ? "Another app uses this one. Choose a different one." : "Works in every app. Tap to talk, or hold it while you speak.") {
                    Picker("Shortcut", selection: $terp.prefs.shortcut) { ForEach(Shortcut.choices.indices, id: \.self) { Text(Shortcut.choices[$0].name).tag($0) } }.labelsHidden().fixedSize()
                }
                Line(title: "Answer out loud", about: "The speaker button on the bar does the same.") { Toggle("Answer out loud", isOn: $terp.prefs.speaks).labelsHidden().toggleStyle(Switch()) }
                if terp.prefs.speaks {
                    Line(title: "Voice", about: "Better ones are free in System Settings, Accessibility, Spoken Content.") {
                        Picker("Voice", selection: Binding(get: { Voice.best(terp.prefs.voice)?.identifier ?? "" }, set: { terp.prefs.voice = $0; terp.sample($0) })) {
                            ForEach(voices, id: \.identifier) { Text($0.name).tag($0.identifier) }
                        }.labelsHidden().fixedSize()
                    }
                    Line(title: "Voice speed", about: "Say “speak faster”, “speak slower”, or “speak 1.25 faster” at any time.") {
                        Picker("Voice speed", selection: Binding(
                            get: { Voice.speeds.min(by: { abs($0 - terp.prefs.voiceSpeed) < abs($1 - terp.prefs.voiceSpeed) }) ?? 1.0 },
                            set: { terp.prefs.voiceSpeed = $0; terp.sample(terp.prefs.voice, speed: $0) }
                        )) {
                            ForEach(Voice.speeds, id: \.self) { Text(Voice.speedLabel($0)).tag($0) }
                        }.labelsHidden().fixedSize()
                    }
                }
            }
            Heading(text: "On screen")
            Block {
                Line(title: "Show what Terp presses", about: "A pointer of its own glides to each control. Your mouse stays where it is.") { Toggle("Show what Terp presses", isOn: $terp.prefs.pointer).labelsHidden().toggleStyle(Switch()) }
                Line(title: "Keep the bar on screen", about: "Otherwise it shows up when you talk.") { Toggle("Keep the bar on screen", isOn: $terp.prefs.bar).labelsHidden().toggleStyle(Switch()) }
                Line(title: "Place of the bar", about: terp.prefs.spot == nil ? "Drag the bar anywhere on the screen. It stays there." : "Where you dragged it.") { if terp.prefs.spot != nil { Button("Put it back") { terp.prefs.spot = nil }.buttonStyle(Pill()) } }
                Line(title: "Show in recordings", about: "Off asks macOS to leave the bar and the pointer out of screen shares and recordings. Newer versions of macOS may show them all the same, so try it before you rely on it.") { Toggle("Show in recordings", isOn: $terp.prefs.recorded).labelsHidden().toggleStyle(Switch()) }
                Line(title: "Open at login") {
                    Toggle("Open at login", isOn: Binding(get: { login }, set: { on in try? on ? SMAppService.mainApp.register() : SMAppService.mainApp.unregister(); login = SMAppService.mainApp.status == .enabled; if on, SMAppService.mainApp.status == .requiresApproval { SMAppService.openSystemSettingsLoginItems() } })).labelsHidden().toggleStyle(Switch())
                }
            }
            Heading(text: "What Terp may do")
            Permissions(terp: terp, all: true)
            Heading(text: "Never look at")
            Privates(terp: terp)
            Text("Terp asks before it sends, posts, deletes, buys or allows something, and before it types into a terminal. That is decided by its code, not by a model, and it can't be turned off.")
                .font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(3).padding(.top, 14).padding(.horizontal, 2)
        }
        .onAppear { voices = Voice.all; terp.permits.look(); login = SMAppService.mainApp.status == .enabled }
    }
}

/// Apps and sites that Terp stays out of.
struct Privates: View {
    var terp: Assistant
    @State private var name = ""
    @State private var wrong: String?
    private func add() { guard !name.trimmingCharacters(in: .whitespaces).isEmpty else { return }; wrong = terp.neverLook(at: name); if wrong == nil { name = "" } }
    var body: some View {
        Block {
            ForEach(terp.privates) { s in
                Line(title: s.name, about: s.bundle != nil ? "The app" + (s.bundle!.hasPrefix("com.apple.") ? "" : " and its site") : s.name.contains(".") ? "This site" : "Every window and page with this in its name") {
                    Button("Allow again") { terp.look(at: s) }.buttonStyle(Pill(tall: 30)).accessibilityLabel("Look at \(s.name) again")
                }
            }
            VStack(alignment: .leading, spacing: 9) {
                HStack(spacing: 8) {
                    Box(text: $name, hint: "An app, a site or a name").accessibilityLabel("An app, a site or a name to stay out of").onSubmit(add)
                    Button("Add", action: add).buttonStyle(Pill()).disabled(name.trimmingCharacters(in: .whitespaces).isEmpty)
                }
                Text(wrong ?? "Or say “never look at Chase”. Terp then reads, pictures and presses nothing there. Password managers are always left alone, also their pages in a browser.").font(.system(size: 13)).foregroundStyle(wrong == nil ? Look.dim : Look.red).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}

struct Permissions: View {
    @Bindable var terp: Assistant
    var all = false
    private var handsHelp: String {
        if terp.permits.isAppBundle {
            "To read and press buttons in the window in front. Turn on \(terp.permits.appName) in System Settings › Privacy & Security › Accessibility."
        } else {
            "Built without an app bundle. Build TerpPilot.app with ./build.sh, or turn on the terminal app that launched it in System Settings › Privacy & Security › Accessibility."
        }
    }
    var body: some View {
        Block {
            VStack(alignment: .leading, spacing: 10) {
                row("Accessibility", handsHelp, terp.permits.hands, label: terp.permits.askedHands ? "Open Settings" : "Allow") { terp.permits.askHands() }
                if !terp.permits.hands && terp.permits.askedHands && terp.permits.isAppBundle {
                    HStack(spacing: 12) {
                        Text("If \(terp.permits.appName) is already listed from an earlier build, remove it (−), add this app (+), and turn it on.")
                            .font(.system(size: 12.5)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                        Spacer(minLength: 8)
                        Button("Show app") { terp.permits.revealApp() }.buttonStyle(Pill(tall: 28))
                    }
                }
            }
            row("Microphone", "Open only while you talk to Terp. Speech becomes text on this Mac.", terp.permits.mic) { terp.permits.askMic() }
            if all {
                Line(title: "Pictures of windows", about: terp.prefs.brain == .apple ? "For games, drawings and apps without readable buttons. The brain on this Mac gets only the words in them." : "For games, drawings and apps without readable buttons. The picture goes to the brain you chose.") {
                    if terp.prefs.pictures && !terp.permits.picture { Button("Allow") { terp.permits.askPicture() }.buttonStyle(Pill()) }
                    Toggle("Pictures of windows", isOn: $terp.prefs.pictures).labelsHidden().toggleStyle(Switch())
                }
            }
        }
    }
    private func row(_ t: String, _ about: String, _ on: Bool, label: String = "Allow", _ ask: @escaping () -> Void) -> some View {
        Line(title: t, about: about) {
            if on { Label("Allowed", systemImage: "checkmark").font(.system(size: 13.5, weight: .medium)).foregroundStyle(Look.lime).frame(height: 34) } else { Button(label, action: ask).buttonStyle(Pill(kind: .main)) }
        }
    }
}

struct BrainPicker: View {
    @Bindable var terp: Assistant
    var short = false
    @State private var offered: [String] = []
    @State private var key = ""
    @State private var saved = false
    @State private var testing = false
    @State private var result: (Bool, String)?
    @State private var signed: Bool?                // nothing while it is being looked up
    @State private var signing = false
    @State private var gemini: [(id: String, title: String)] = []
    private var slot: String { terp.prefs.brain == .anthropic ? "anthropic" : Keychain.server(terp.prefs.serverAddress) }
    private var kinds: [BrainKind] { short ? BrainKind.allCases.filter { $0 != .anthropic } : BrainKind.allCases }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Block { ForEach(kinds) { k in choice(k) } }
            if signed == false { signIn }
            if !short { details } else if terp.prefs.brain == .server { mine }
        }
        .onChange(of: terp.prefs.serverAddress) { offered = []; key = "" }
        .onChange(of: terp.prefs.brain) { key = ""; result = nil }
        .task(id: terp.prefs.brain) {
            let k = terp.prefs.brain; signed = nil
            guard k.missing == nil, let yes = await k.login?.signedIn(), k == terp.prefs.brain else { return }
            signed = yes
            if yes, k == .antigravity, !short, gemini.isEmpty { gemini = await AntigravityBrain.models() }
        }
        // Not at every letter, and not while the window waits for it: the Keychain can take its time.
        .task(id: slot) {
            saved = false; let s = slot
            try? await Task.sleep(for: .milliseconds(200)); if Task.isCancelled { return }
            let have = await Task.detached { !Keychain.get(s).isEmpty }.value
            if s == slot { saved = have }
        }
    }

    private func choice(_ k: BrainKind) -> some View {
        let on = terp.prefs.brain == k, no = k.missing
        return Button { terp.prefs.brain = k } label: {
            HStack(alignment: .top, spacing: 13) {
                ZStack { Circle().strokeBorder(on ? Look.lime : Look.off, lineWidth: 1.5); if on { Circle().fill(Look.lime).padding(4.5) } }.frame(width: 18, height: 18).padding(.top, 1)
                VStack(alignment: .leading, spacing: 3) {
                    HStack(spacing: 8) { Text(k.title).font(.system(size: 15, weight: .medium)); if k.staysHere { Label("Private", systemImage: "lock.fill").font(.system(size: 11.5, weight: .medium)).foregroundStyle(Look.lime) } }
                    Text(no ?? k.about).font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 0)
            }.contentShape(.rect)
        }
        .buttonStyle(.plain).disabled(no != nil).opacity(no == nil ? 1 : 0.5).accessibilityAddTraits(on ? .isSelected : [])
    }

    /// Found, but signed out. Its own page opens in the browser, and Terp waits for it.
    private var signIn: some View {
        let k = terp.prefs.brain, name = k == .claude ? "Claude Code" : "Antigravity"
        return HStack(spacing: 12) {
            Text(signing ? "Finish in your browser. I am waiting." : k == .claude ? "Claude Code is here, but signed out. The Claude app keeps its own sign-in to itself, so Terp needs one of its own, once." : "\(name) is here, but signed out.")
                .font(.system(size: 13.5)).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
            Button(signing ? "Waiting" : "Sign in") {
                signing = true; result = nil
                Task {
                    let yes = await k.login?.signIn() ?? false
                    signing = false
                    guard terp.prefs.brain == k else { return }
                    signed = yes; terp.renew()
                    if yes { if k == .antigravity, !short { gemini = await AntigravityBrain.models() } } else { result = (false, "\(name) is still signed out.") }
                }
            }.buttonStyle(Pill(kind: .main)).disabled(signing)
        }
    }
    /// A model from the list the plan offers, or by name while there is no list.
    @ViewBuilder private func pick(_ t: String, _ v: Binding<String>, _ hint: String) -> some View {
        if gemini.isEmpty { field(t, v, hint) } else {
            HStack {
                Text(t).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
                Menu(gemini.first { $0.id == v.wrappedValue }?.title ?? v.wrappedValue) { ForEach(gemini, id: \.id) { m in Button(m.title) { v.wrappedValue = m.id } } }.menuStyle(.button).buttonStyle(Pill()).fixedSize().accessibilityLabel(t)
                Spacer(minLength: 0)
            }
        }
    }

    @ViewBuilder private var details: some View {
        let k = terp.prefs.brain
        VStack(alignment: .leading, spacing: 10) {
            switch k {
            case .apple: EmptyView()
            case .chatgpt: field("Model", $terp.prefs.chatgptModel, "Best available")
            case .claude, .anthropic:
                if k == .anthropic { secret("Key") }
                field("Model for steps", $terp.prefs.claudeModel, "claude-sonnet-5-6"); field("Model for hard questions", $terp.prefs.thinkerModel, "claude-opus-5-6")
            case .antigravity: pick("Model for steps", $terp.prefs.geminiModel, "gemini-4-hydrogen-low"); pick("Model for hard questions", $terp.prefs.geminiThinker, "gemini-4-neon-medium")
            case .server:
                field("Address", $terp.prefs.serverAddress, "http://127.0.0.1:11434/v1"); HStack(spacing: 8) { field("Model", $terp.prefs.serverModel, "Name of the model"); find }; secret("Key, if it needs one")
                Toggle("It can look at pictures", isOn: $terp.prefs.serverSees).font(.system(size: 13.5))
                Toggle("Let it think before each step (slower, and better for some small models)", isOn: $terp.prefs.serverThinks).font(.system(size: 13.5))
            }
            HStack(spacing: 12) {
                Button(testing ? "Trying" : "Try this brain") { testing = true; result = nil; Task { let no = await terp.test(); result = (no == nil, no ?? "It works."); testing = false } }.buttonStyle(Pill()).disabled(testing)
                if let result { Text(result.1).font(.system(size: 13.5)).foregroundStyle(result.0 ? Look.lime : Look.red).fixedSize(horizontal: false, vertical: true) }
            }
        }.padding(.top, 2)
    }
    /// The same on the welcome screen, in one row.
    private var mine: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 8) { Box(text: $terp.prefs.serverAddress, hint: "http://127.0.0.1:11434/v1").frame(width: 215).accessibilityLabel("Address"); Box(text: $terp.prefs.serverModel, hint: "Name of the model").accessibilityLabel("Model"); find }
            if let result { Text(result.1).font(.system(size: 13)).foregroundStyle(result.0 ? Look.lime : Look.red).fixedSize(horizontal: false, vertical: true) }
        }
    }
    /// Asks the server what it has. One model is filled in, several can be picked from.
    @ViewBuilder private var find: some View {
        if offered.count > 1 {
            Menu("Choose") { ForEach(offered, id: \.self) { n in Button(n) { terp.prefs.serverModel = n } }; Divider(); Button("Look again") { offered = [] } }.menuStyle(.button).buttonStyle(Pill()).fixedSize()
        } else {
            Button(testing ? "Looking" : "Find models") {
                testing = true; result = nil
                let asked = terp.prefs.serverAddress
                Task {
                    defer { testing = false }
                    do {
                        let (at, names) = try await WebBrain.models(address: asked, key: Keychain.get(Keychain.server(asked)))
                        guard terp.prefs.serverAddress == asked else { return }         // another address was entered meanwhile
                        // The same server under its longer name, "name.local", so its key goes along.
                        if at != asked, case let k = Keychain.get(Keychain.server(asked)), !k.isEmpty { _ = Keychain.set(Keychain.server(at), k) }
                        terp.prefs.serverAddress = at; offered = names
                        if let one = names.first, names.count == 1 || !names.contains(terp.prefs.serverModel) { terp.prefs.serverModel = one }
                        result = names.isEmpty ? (false, "The server answers but has no model yet.") : (true, names.count == 1 ? "Found it." : "Found \(names.count) models.")
                    } catch { result = (false, (error as? Down)?.description ?? "That did not work.") }
                }
            }.buttonStyle(Pill()).disabled(testing)
        }
    }
    private func field(_ t: String, _ v: Binding<String>, _ hint: String) -> some View { HStack { Text(t).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true); Box(text: v, hint: hint).accessibilityLabel(t) } }
    private func secret(_ t: String) -> some View {
        HStack {
            Text(t).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
            Box(text: $key, hint: saved ? "Saved in your Keychain" : "Paste it here", secret: true).accessibilityLabel(t)
            Button(saved && key.isEmpty ? "Remove" : "Save") {
                let k = key.trimmingCharacters(in: .whitespacesAndNewlines)
                if k.isEmpty && !key.isEmpty { key = ""; return }
                let s = slot            // macOS may ask about the old entry first, and the window goes on meanwhile
                Task {
                    let done = await Task.detached { Keychain.set(s, k) }.value
                    if done { if s == slot { saved = !k.isEmpty; key = "" }; terp.renew() } else { result = (false, "macOS did not let me change the Keychain.") }
                }
            }.buttonStyle(Pill()).disabled(key.isEmpty && !saved)
        }
    }
}

// MARK: the first start

struct Welcome: View {
    @Bindable var terp: Assistant
    @State var step = 0
    var body: some View {
        VStack(spacing: 0) {
            Field(levels: terp.levels, mood: step == 0 || step == 3 ? .on : .off, speaking: step == 0 || step == 3).frame(height: step == 0 ? 270 : step == 3 ? 220 : step == 2 ? (terp.prefs.brain == .server ? 24 : 96) : 130).opacity(step == 2 && terp.prefs.brain == .server ? 0 : 1).padding(.top, step == 0 ? 44 : 30).padding(.horizontal, 60)
            VStack(spacing: 24) {
                switch step {
                case 0: title("Talk to your Mac.\nIt does the rest.", "Terp presses the real buttons in the apps you already have open, in the background, without touching your mouse.")
                case 1: title("Two things to allow", "macOS asks you for each. You can take them back at any time."); Permissions(terp: terp).frame(width: 540)
                case 2: title("Who does the thinking?", "Short commands never need it. For longer ones, choose where the text of your window may go."); BrainPicker(terp: terp, short: true).frame(width: 540)
                default: title("Tap this and talk", "It works in every app. Say “open Calculator”, or “set a timer for ten minutes”. Say “stop” to end anything."); Key(text: terp.shortcut).scaleEffect(1.9).padding(.vertical, 18)
                }
            }.padding(.top, step == 0 ? 20 : 8).id(step).transition(.opacity)
            Spacer(minLength: 16)
            HStack {
                if step > 0 { Button("Back") { withAnimation(Look.ease) { step -= 1 } }.buttonStyle(Pill(tall: 42)) }
                if step > 0 { Spacer() }
                Button(step == 0 ? "Get started" : step == 3 ? "Done" : step == 1 && !terp.permits.enough ? "Skip for now" : "Continue") { if step == 3 { withAnimation(Look.ease) { terp.prefs.ready = true } } else { withAnimation(Look.ease) { step += 1 } } }
                    .buttonStyle(Pill(kind: step == 1 && !terp.permits.enough ? .quiet : .main, tall: 42)).keyboardShortcut(.defaultAction).disabled(step == 2 && terp.prefs.brain.missing != nil)
            }.frame(width: 540).padding(.bottom, 40)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
    private func title(_ t: String, _ sub: String) -> some View {
        VStack(spacing: 12) {
            Text(t).font(.wide(step == 0 ? 38 : 28)).multilineTextAlignment(.center).lineSpacing(2).accessibilityAddTraits(.isHeader)
            Text(sub).font(.system(size: 16)).foregroundStyle(Look.dim).multilineTextAlignment(.center).lineSpacing(4).frame(maxWidth: 500).fixedSize(horizontal: false, vertical: true)
        }
    }
}
