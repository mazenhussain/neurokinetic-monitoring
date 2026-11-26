import SwiftUI
import WatchConnectivity

final class Receiver: NSObject, ObservableObject, WCSessionDelegate {
  @Published var samples: [MotionSample] = []
  @Published var files: [URL] = []
  @Published var lastUpdate: Date?
  @Published var problem: String?
  private var sessionID: UUID?

  override init() {
    super.init()
    reload()
    if WCSession.isSupported() {
      WCSession.default.delegate = self
      WCSession.default.activate()
    }
  }

  private func reload() {
    do {
      let urls = try FileManager.default.contentsOfDirectory(
        at: .documentsDirectory,
        includingPropertiesForKeys: [.creationDateKey])
      files = urls.filter { $0.pathExtension == "csv" }.sorted {
        let a = try? $0.resourceValues(forKeys: [.creationDateKey]).creationDate
        let b = try? $1.resourceValues(forKeys: [.creationDateKey]).creationDate
        return (a ?? .distantPast) > (b ?? .distantPast)
      }
    } catch { problem = error.localizedDescription }
  }

  func session(_ session: WCSession, didReceiveMessageData data: Data) {
    guard let batch = try? JSONDecoder().decode(MotionBatch.self, from: data),
      !batch.samples.isEmpty
    else { return }
    DispatchQueue.main.async {
      if batch.session != self.sessionID {
        self.sessionID = batch.session
        self.samples.removeAll()
      }
      let previous = self.samples.last?.time ?? -1
      let fresh = batch.samples.filter { $0.time > previous }
      guard !fresh.isEmpty else { return }
      self.samples = Array((self.samples + fresh).suffix(500))
      self.lastUpdate = Date()
    }
  }

  func session(_ session: WCSession, didReceive file: WCSessionFile) {
    guard let text = file.metadata?["session"] as? String, let id = UUID(uuidString: text) else {
      return
    }
    let destination = URL.documentsDirectory.appending(path: "\(id).csv")
    do {
      // WatchConnectivity removes its temporary file after this callback.
      if !FileManager.default.fileExists(atPath: destination.path) {
        try FileManager.default.copyItem(at: file.fileURL, to: destination)
      }
      DispatchQueue.main.async { self.reload() }
    } catch { DispatchQueue.main.async { self.problem = error.localizedDescription } }
  }

  func session(
    _ session: WCSession, activationDidCompleteWith state: WCSessionActivationState, error: Error?
  ) {
    if let error { DispatchQueue.main.async { self.problem = error.localizedDescription } }
  }
  func sessionDidBecomeInactive(_ session: WCSession) {}
  func sessionDidDeactivate(_ session: WCSession) { session.activate() }
}

@main struct WristMonitorApp: App {
  @StateObject private var receiver = Receiver()

  var body: some Scene {
    WindowGroup {
      NavigationStack {
        List {
          Section("Wrist rotation") {
            TimelineView(.periodic(from: .now, by: 1)) { clock in
              Text(
                receiver.lastUpdate.map {
                  clock.date.timeIntervalSince($0) < 2
                    ? "Receiving live motion" : "Stream paused"
                } ?? "Start recording on your Watch")
            }
            MotionTrace(samples: receiver.samples).frame(height: 140)
            Text("X red · Y green · Z blue   |   °/s · last 4 s").font(.caption)
          }
          Section("Saved recordings") {
            if receiver.files.isEmpty {
              Text("Recordings arrive after you stop the Watch.").foregroundStyle(.secondary)
            }
            ForEach(receiver.files, id: \.self) { url in
              ShareLink(item: url) {
                Label(url.lastPathComponent, systemImage: "square.and.arrow.up")
              }
            }
          }
          if let problem = receiver.problem { Text(problem).foregroundStyle(.red) }
        }
        .navigationTitle("Wrist monitor")
      }
    }
  }
}
