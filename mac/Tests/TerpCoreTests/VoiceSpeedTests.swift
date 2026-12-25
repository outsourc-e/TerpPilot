import Testing
@testable import TerpCore

@Suite struct VoiceSpeedCommands {
    @Test func parsesRelativeAndAbsoluteSpeeds() {
        #expect(Words.voiceSpeed("could you speak 1.25 faster?", current: 1.0) == 1.25)
        #expect(Words.voiceSpeed("speak 1.25 faster", current: 1.25) == 1.55)
        #expect(Words.voiceSpeed("speak 20% faster", current: 1.0) == 1.20)
        #expect(Words.voiceSpeed("talk 25% slower", current: 1.0) == 0.75)
        #expect(Words.voiceSpeed("speak faster", current: 1.0) == 1.15)
        #expect(Words.voiceSpeed("Hey Terp, speak a little slower, please.", current: 1.0) == 0.85)
        #expect(Words.voiceSpeed("talk slower", current: 1.0) == 0.85)
        #expect(Words.voiceSpeed("slow down your voice", current: 1.0) == 0.85)
        #expect(Words.voiceSpeed("speed up your voice", current: 1.0) == 1.15)
        #expect(Words.voiceSpeed("set voice speed to 1.5", current: 1.0) == 1.50)
        #expect(Words.voiceSpeed("set voice speed to 2", current: 1.0) == 2.00)
        #expect(Words.voiceSpeed("set your voice speed to 125%", current: 1.0) == 1.25)
        #expect(Words.voiceSpeed("speech rate 1.25", current: 1.0) == 1.25)
        #expect(Words.voiceSpeed("speak at 1.5", current: 1.0) == 1.50)
        #expect(Words.voiceSpeed("speak 1.5x", current: 1.0) == 1.50)
        #expect(Words.voiceSpeed("speak at 2x", current: 1.0) == 2.00)
        #expect(Words.voiceSpeed("reset voice speed", current: 1.50) == 1.0)
        #expect(Words.voiceSpeed("speak at normal speed", current: 1.50) == 1.0)
    }

    @Test(arguments: [
        "read page 2",
        "read me the first 2 emails",
        "read faster",
        "answer question 2",
        "talk to 2 people",
        "talk at 2",
        "speak at 2pm",
        "voice memo 2",
        "speed up the voice memo",
        "play this talk at 1.5x",
        "play the talk faster",
        "talk to John about 1.5x growth",
        "tell me how to speak faster",
        "write a speech about faster trains",
        "speak faster and open Mail",
        "reset speed",
        "open Safari",
    ]) func ignoresNonVoiceSpeedRequests(_ phrase: String) {
        #expect(Words.voiceSpeed(phrase, current: 1.0) == nil)
    }
}
