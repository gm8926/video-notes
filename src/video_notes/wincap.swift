// wincap — list windows / capture the audio of one window's app via ScreenCaptureKit.
//   wincap list                      → JSON array of on-screen windows
//   wincap capture <windowID> [sec]  → raw PCM s16le, 16 kHz, mono on stdout
// Needs Screen Recording permission for the app that runs it (Terminal / Claude).
import Foundation
import ScreenCaptureKit
import CoreMedia
import AVFoundation
import AppKit

setvbuf(stdout, nil, _IONBF, 0)
_ = NSApplication.shared  // initialise the CoreGraphics session (needed for displays / capture)

func fail(_ msg: String) -> Never {
    FileHandle.standardError.write((msg + "\n").data(using: .utf8)!)
    exit(1)
}

func shareable() async -> SCShareableContent {
    do {
        return try await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: false)
    } catch {
        fail("ERROR: cannot read windows (\(error.localizedDescription)). Grant Screen Recording permission in System Settings → Privacy & Security → Screen & System Audio Recording, then restart the app.")
    }
}

final class AudioSink: NSObject, SCStreamOutput, SCStreamDelegate {
    func stream(_ stream: SCStream, didOutputSampleBuffer sb: CMSampleBuffer, of type: SCStreamOutputType) {
        guard type == .audio, sb.isValid else { return }
        var abl = AudioBufferList()
        var block: CMBlockBuffer?
        let status = CMSampleBufferGetAudioBufferListWithRetainedBlockBuffer(
            sb, bufferListSizeNeededOut: nil, bufferListOut: &abl,
            bufferListSize: MemoryLayout<AudioBufferList>.size, blockBufferAllocator: nil,
            blockBufferMemoryAllocator: nil, flags: 0, blockBufferOut: &block)
        guard status == noErr else { return }
        let buf = abl.mBuffers
        guard let ptr = buf.mData else { return }
        let n = Int(buf.mDataByteSize) / MemoryLayout<Float>.size
        let floats = ptr.bindMemory(to: Float.self, capacity: n)
        var out = [Int16](repeating: 0, count: n)
        for i in 0..<n {
            let v = max(-1.0, min(1.0, floats[i]))
            out[i] = Int16(v * 32767)
        }
        out.withUnsafeBufferPointer { p in
            FileHandle.standardOutput.write(Data(buffer: p))
        }
    }
    func stream(_ stream: SCStream, didStopWithError error: Error) {
        fail("ERROR: capture stopped: \(error.localizedDescription)")
    }
}

let args = CommandLine.arguments
guard args.count >= 2 else { fail("usage: wincap list | wincap capture <windowID> [seconds]") }

switch args[1] {
case "list":
    let content = await shareable()
    let rows: [[String: Any]] = content.windows
        .filter { $0.windowLayer == 0 && $0.frame.width > 200 && $0.frame.height > 150 }
        .map { w in [
            "id": Int(w.windowID),
            "app": w.owningApplication?.applicationName ?? "?",
            "bundle": w.owningApplication?.bundleIdentifier ?? "?",
            "title": w.title ?? "", "onScreen": w.isOnScreen,
        ] }
    let data = try! JSONSerialization.data(withJSONObject: rows, options: [.prettyPrinted, .withoutEscapingSlashes])
    print(String(data: data, encoding: .utf8)!)

case "capture":
    guard args.count >= 3, let wid = UInt32(args[2]) else { fail("usage: wincap capture <windowID> [seconds]") }
    let seconds = args.count >= 4 ? Double(args[3]) : nil
    let content = await shareable()
    guard let win = content.windows.first(where: { $0.windowID == wid }) else { fail("ERROR: window \(wid) not found") }
    guard let app = win.owningApplication else { fail("ERROR: window has no owning app") }
    // Audio in ScreenCaptureKit is per application: prefer an app filter on a display,
    // fall back to a single-window filter (works even when no display is reported).
    let filter: SCContentFilter
    if let display = content.displays.first {
        filter = SCContentFilter(display: display, including: [app], exceptingWindows: [])
    } else {
        filter = SCContentFilter(desktopIndependentWindow: win)
    }
    let cfg = SCStreamConfiguration()
    cfg.capturesAudio = true
    cfg.excludesCurrentProcessAudio = true
    cfg.sampleRate = 16000
    cfg.channelCount = 1
    cfg.width = 2
    cfg.height = 2
    cfg.minimumFrameInterval = CMTime(value: 1, timescale: 1)
    let sink = AudioSink()
    let stream = SCStream(filter: filter, configuration: cfg, delegate: sink)
    do {
        try stream.addStreamOutput(sink, type: .audio, sampleHandlerQueue: DispatchQueue(label: "audio"))
        try await stream.startCapture()
    } catch {
        fail("ERROR: cannot start capture: \(error.localizedDescription)")
    }
    FileHandle.standardError.write("CAPTURING app=\(app.applicationName) window=\(wid)\n".data(using: .utf8)!)
    signal(SIGINT, SIG_IGN); signal(SIGTERM, SIG_IGN)
    let stopper: () -> Void = {
        Task { try? await stream.stopCapture(); exit(0) }
    }
    let s1 = DispatchSource.makeSignalSource(signal: SIGINT, queue: .main); s1.setEventHandler(handler: stopper); s1.resume()
    let s2 = DispatchSource.makeSignalSource(signal: SIGTERM, queue: .main); s2.setEventHandler(handler: stopper); s2.resume()
    if let s = seconds { DispatchQueue.main.asyncAfter(deadline: .now() + s, execute: stopper) }
    while true { try? await Task.sleep(nanoseconds: 3_600_000_000_000) }

default:
    fail("unknown command \(args[1])")
}
