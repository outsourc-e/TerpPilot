import Testing
@testable import TerpCore

@Suite struct VoiceSpeedCommands {
    @Test func parsesRelativeAndAbsoluteSpeeds() {
        #expect(Words.voiceSpeed("could you speak 1.25 faster?", current: 1.0) == 1.25)
        #expect(Words.voiceSpeed("speak 1.25 faster", current: 1.25) == 1.55)
        #expect(Words.voiceSpeed("speak faster", current: 1.0) == 1.15)
        #expect(Words.voiceSpeed("talk slower", current: 1.0) == 0.85)
        #expect(Words.voiceSpeed("set voice speed to 1.5", current: 1.0) == 1.50)
        #expect(Words.voiceSpeed("reset voice speed", current: 1.50) == 1.0)
        #expect(Words.voiceSpeed("open Safari", current: 1.0) == nil)
    }
}
