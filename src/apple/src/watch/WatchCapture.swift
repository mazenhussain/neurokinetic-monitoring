import CoreMotion
import SwiftUI
import WatchConnectivity

final class Capture: NSObject, ObservableObject, WCSessionDelegate {
  @Published var running = false
  @Published var message = "Ready"
  @Published var recent: [MotionSample] = []
  @Published var rate = 0.0
  private let motion = CMMotionManager()
  private var output: FileHandle?
  private var file: URL?
  private let watchID: UUID = {
    let key = "watchInstallationID"
    if let saved = UserDefaults.standard.string(forKey: key), let id = UUID(uuidString: saved) {
      return id
    }
    let id = UUID()
    UserDefaults.standard.set(id.uuidString, forKey: key)
    return id
  }()
  private var id = UUID()
  private var first: Double?
  private var last: Double?
  private var count = 0
  private var pending: [MotionSample] = []

  override init() {
    super.init()
    WCSession.default.delegate = self
    WCSession.default.activate()
  }

  func start() {
    guard !running else { return }
    guard motion.isDeviceMotionAvailable else {
      message = "Motion unavailable. Use a physical Watch."
      return
    }
    id = UUID()
    let name = RecordingName(session: id, watch: watchID)
    let url = URL.documentsDirectory.appending(path: "\(name.stem).partial")
    do {
      try Data(MotionSample.header.utf8).write(to: url)
      output = try FileHandle(forWritingTo: url)
      try output?.seekToEnd()
    } catch {
      message = error.localizedDescription
      return
    }
    file = url
    first = nil
    last = nil
    count = 0
    recent = []
    pending = []
    rate = 0
    running = true
    message = "Recording"
    motion.deviceMotionUpdateInterval = 0.01
    let sessionID = id
    motion.startDeviceMotionUpdates(to: .main) { [weak self] reading, error in
      guard let self, self.running, self.id == sessionID else { return }
      if let error {
        self.stop()
        self.message = error.localizedDescription
        return
      }
      guard let reading else { return }
      self.append(reading)
    }
  }

  private func append(_ reading: CMDeviceMotion) {
    if first == nil { first = reading.timestamp }
    let t = reading.timestamp - (first ?? reading.timestamp)
    guard last.map({ t > $0 }) ?? true else { return }
    last = t
    let r = reading.rotationRate
    let scale = 180 / Double.pi
    pending.append(MotionSample(time: t, x: r.x * scale, y: r.y * scale, z: r.z * scale))
    count += 1
    if pending.count >= 25 {
      do {
        try flush()
        rate = t > 0 ? Double(count - 1) / t : 0
      } catch { fail(error) }
    }
  }

  private func flush() throws {
    guard !pending.isEmpty, let output else { return }
    try output.write(contentsOf: Data(pending.map(\.row).joined().utf8))
    recent = Array((recent + pending).suffix(500))
    if WCSession.default.isReachable,
      let packet = try? JSONEncoder().encode(
        MotionBatch(session: id, samples: pending, watchID: watchID))
    {
      WCSession.default.sendMessageData(packet, replyHandler: nil) { _ in
        // The complete local CSV transfers separately when recording stops.
      }
    }
    pending.removeAll(keepingCapacity: true)
  }

  private func fail(_ error: Error) {
    motion.stopDeviceMotionUpdates()
    try? output?.close()
    output = nil
    running = false
    message = "Capture interrupted: \(error.localizedDescription)"
  }

  func stop() {
    guard running else { return }
    motion.stopDeviceMotionUpdates()
    do {
      try flush()
      try output?.close()
    } catch {
      fail(error)
      return
    }
    output = nil
    running = false
    guard let file else { return }
    do {
      if count == 0 {
        try FileManager.default.removeItem(at: file)
        message = "No samples"
        return
      }
      let csv = file.deletingPathExtension().appendingPathExtension("csv")
      try FileManager.default.moveItem(at: file, to: csv)
      message = "Saved on Watch"
      sendSaved()
    } catch { message = error.localizedDescription }
  }

  // Completed recordings stay in Documents until the phone transfer succeeds.
  func sendSaved() {
    let session = WCSession.default
    guard session.activationState == .activated else { return }
    do {
      let urls = try FileManager.default.contentsOfDirectory(
        at: .documentsDirectory,
        includingPropertiesForKeys: nil)
      let outstanding = Set(
        session.outstandingFileTransfers.map { $0.file.fileURL.lastPathComponent })
      for url in urls
      where url.pathExtension == "csv" && !outstanding.contains(url.lastPathComponent) {
        guard let name = RecordingName(file: url) else { continue }
        var metadata = ["session": name.session.uuidString]
        metadata["watchID"] = name.watch?.uuidString
        session.transferFile(url, metadata: metadata)
        if !running { message = "Queued for iPhone" }
      }
    } catch { message = error.localizedDescription }
  }

  func session(
    _ session: WCSession, activationDidCompleteWith state: WCSessionActivationState, error: Error?
  ) {
    DispatchQueue.main.async { self.sendSaved() }
  }

  func session(_ session: WCSession, didFinish transfer: WCSessionFileTransfer, error: Error?) {
    DispatchQueue.main.async {
      if let error {
        self.message = "Transfer failed: \(error.localizedDescription)"
        return
      }
      let url = transfer.file.fileURL
      do {
        // Keep the local original, without requeueing it on every launch.
        try FileManager.default.moveItem(
          at: url, to: url.deletingPathExtension().appendingPathExtension("sent"))
        if !self.running { self.message = "Transferred to iPhone" }
      } catch { self.message = error.localizedDescription }
    }
  }
}

@main struct WristCaptureApp: App {
  @StateObject private var capture = Capture()
  var body: some Scene {
    WindowGroup {
      ScrollView {
        VStack(alignment: .leading) {
          Text("Wrist motion").font(.headline)
          Text(capture.message).font(.caption)
          MotionTrace(samples: capture.recent).frame(height: 50)
          if capture.running {
            Text(String(format: "%.0f Hz sampling", capture.rate)).font(.caption2)
          }
          Button(capture.running ? "Stop and save" : "Start recording") {
            if capture.running { capture.stop() } else { capture.start() }
          }
          if !capture.running {
            Button("Retry saved transfers") { capture.sendSaved() }.font(.caption)
          }
        }
      }
    }
  }
}
