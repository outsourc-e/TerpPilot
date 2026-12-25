import AVFoundation
import Testing
@testable import TerpCore

// A microphone of many channels: channel 0 alone still reaches the speech model.

@Suite struct ManyChannels {
    private func stereo(interleaved: Bool) throws -> AVAudioPCMBuffer {
        let f = try #require(AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 48_000, channels: 2, interleaved: interleaved))
        let b = try #require(AVAudioPCMBuffer(pcmFormat: f, frameCapacity: 4))
        b.frameLength = 4
        let c = try #require(b.floatChannelData)
        for i in 0..<4 {
            if interleaved { c[0][2 * i] = Float(i + 1); c[0][2 * i + 1] = -9 } else { c[0][i] = Float(i + 1); c[1][i] = -9 }
        }
        return b
    }
    @Test(arguments: [false, true]) func channelZeroAlone(interleaved: Bool) throws {
        let m = try #require(Ears.firstChannel(try stereo(interleaved: interleaved)))
        #expect(m.format.channelCount == 1 && m.format.sampleRate == 48_000 && m.format.commonFormat == .pcmFormatFloat32)
        #expect(m.frameLength == 4)
        let c = try #require(m.floatChannelData)
        #expect((0..<4).map { c[0][$0] } == [1, 2, 3, 4])
    }
    @Test func monoConvertsToTheSpeechFormat() throws {
        let m = try #require(Ears.firstChannel(try stereo(interleaved: false)))
        let to = try #require(AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000, channels: 1, interleaved: false))
        let c = try #require(AVAudioConverter(from: m.format, to: to))
        #expect(Ears.convert(m, c, to) != nil)
    }
    @Test func discreteSixChannelPreservesChannelZeroSignal() throws {
        let layout = try #require(AVAudioChannelLayout(layoutTag: kAudioChannelLayoutTag_DiscreteInOrder | 6))
        let f6 = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 44_100, interleaved: false, channelLayout: layout)
        let b = try #require(AVAudioPCMBuffer(pcmFormat: f6, frameCapacity: 1024))
        b.frameLength = 1024
        let c = try #require(b.floatChannelData)
        for i in 0..<1024 { c[0][i] = 0.5 * sin(Float(i) * 2 * .pi * 440 / 44_100) }
        let to = try #require(AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000, channels: 1, interleaved: true))
        var conv: AVAudioConverter?, single: AVAudioConverter?
        let out = try #require(Ears.fitBuffer(b, to: to, converter: &conv, single: &single))
        let p = try #require(out.int16ChannelData)
        var maxAbs: Int32 = 0
        for i in 0..<Int(out.frameLength) { maxAbs = max(maxAbs, abs(Int32(p[0][i]))) }
        #expect(out.frameLength > 300 && maxAbs > 5000)
    }
    @Test func punctuationOnlyIsNotHeard() {
        final class Box: @unchecked Sendable {
            private let lock = NSLock()
            private var items: [String] = []
            func add(_ s: String) { lock.withLock { items.append(s) } }
            var isEmpty: Bool { lock.withLock { items.isEmpty } }
        }
        let e = Ears(), box = Box()
        e.heard = { t, _ in box.add(t) }
        let range = CMTimeRange(start: CMTime(seconds: 0.1, preferredTimescale: 100), end: CMTime(seconds: 0.5, preferredTimescale: 100))
        e.got(".", range, false)
        e.got("...", range, true)
        #expect(box.isEmpty)
    }
    @Test func leadingSilenceDotsDoNotPrefixNextSentence() {
        final class Box: @unchecked Sendable {
            private let lock = NSLock()
            private var items: [String] = []
            func add(_ s: String) { lock.withLock { items.append(s) } }
            var last: String? { lock.withLock { items.last } }
        }
        let e = Ears(), box = Box()
        e.heard = { t, _ in box.add(t) }
        e.got(".", CMTimeRange(start: CMTime(seconds: 0.1, preferredTimescale: 100), end: CMTime(seconds: 0.3, preferredTimescale: 100)), true)
        e.got(".. Can you play the video?", CMTimeRange(start: CMTime(seconds: 0.4, preferredTimescale: 100), end: CMTime(seconds: 1.5, preferredTimescale: 100)), true)
        #expect(box.last == "Can you play the video?")
    }
}
