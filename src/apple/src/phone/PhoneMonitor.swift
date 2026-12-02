import SwiftUI
import WatchConnectivity

final class Receiver: NSObject, ObservableObject, WCSessionDelegate {
  @Published var samples: [MotionSample] = []
  @Published var files: [URL] = []
  @Published var analyses: [String: Analysis] = [:]  // by recording file name
  @Published var lastUpdate: Date?
  @Published var problem: String?
  @Published var forwarding =
    UserDefaults.standard.object(forKey: "serverForwarding") as? Bool ?? true
  {
    didSet {
      UserDefaults.standard.set(forwarding, forKey: "serverForwarding")
      relayStatus = forwarding ? "Ready to forward" : "Off"
    }
  }
  @Published var relayStatus = "Ready to forward"
  private var server: URL? {
    guard let text = Bundle.main.object(forInfoDictionaryKey: "MotionReceiverURL") as? String,
      let url = URL(string: text), url.scheme == "https", url.host != nil
    else { return nil }
    return url
  }
  private var pendingBatches = 0
  private var sessionID: UUID?

  // The complete Watch file repairs any gaps from an unavailable or slow network.
  private func forward(_ packet: Data, session: UUID) {
    guard forwarding else { return }
    guard pendingBatches < 4 else {
      relayStatus = "Network behind · full file follows at Stop"
      return
    }
    guard let server else {
      relayStatus = "Receiver address missing from this build"
      return
    }
    var request = URLRequest(url: server.appendingPathComponent("batch/\(session)"))
    request.httpMethod = "POST"
    pendingBatches += 1
    request.timeoutInterval = 4
    request.setValue("application/json", forHTTPHeaderField: "Content-Type")
    URLSession.shared.uploadTask(with: request, from: packet) { _, response, _ in
      DispatchQueue.main.async {
        self.pendingBatches -= 1
        guard self.forwarding else { return }
        self.relayStatus =
          (response as? HTTPURLResponse)?.statusCode == 204
          ? "Sending live motion" : "Server unreachable · CSV stays on phone"
      }
    }.resume()
  }

  // The server returns the tremor result, saved beside the recording as <stem>.json.
  func analyze(_ file: URL) {
    guard let name = RecordingName(file: file) else { return }
    guard let server else {
      relayStatus = "Receiver address missing from this build"
      return
    }
    var request = URLRequest(url: server.appendingPathComponent("complete/\(name.session)"))
    request.httpMethod = "POST"
    request.setValue(name.watch?.uuidString, forHTTPHeaderField: "X-Watch-ID")
    request.setValue("text/csv", forHTTPHeaderField: "Content-Type")
    relayStatus = "Analyzing…"
    URLSession.shared.uploadTask(with: request, fromFile: file) { data, response, _ in
      DispatchQueue.main.async {
        guard (response as? HTTPURLResponse)?.statusCode == 200, let data,
          let analysis = try? Analysis.decoder.decode(Analysis.self, from: data)
        else {
          self.relayStatus = "Analysis failed · retry from Saved recordings"
          return
        }
        try? data.write(to: file.deletingPathExtension().appendingPathExtension("json"))
        self.analyses[file.lastPathComponent] = analysis
        self.relayStatus = "Analyzed"
      }
    }.resume()
  }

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
      analyses = files.reduce(into: [:]) { found, url in
        let saved = url.deletingPathExtension().appendingPathExtension("json")
        if let data = try? Data(contentsOf: saved),
          let analysis = try? Analysis.decoder.decode(Analysis.self, from: data)
        {
          found[url.lastPathComponent] = analysis
        }
      }
    } catch { problem = error.localizedDescription }
  }

  func session(_ session: WCSession, didReceiveMessageData data: Data) {
    guard let batch = try? JSONDecoder().decode(MotionBatch.self, from: data),
      !batch.samples.isEmpty
    else { return }
    DispatchQueue.main.async {
      self.forward(data, session: batch.session)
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
    let watch = (file.metadata?["watchID"] as? String).flatMap(UUID.init(uuidString:))
    let name = RecordingName(session: id, watch: watch)
    let destination = URL.documentsDirectory.appending(path: "\(name.stem).csv")
    do {
      // WatchConnectivity removes its temporary file after this callback.
      if !FileManager.default.fileExists(atPath: destination.path) {
        try FileManager.default.copyItem(at: file.fileURL, to: destination)
      }
      DispatchQueue.main.async {
        self.reload()
        if self.forwarding { self.analyze(destination) }
      }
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
          Section("Home server") {
            Toggle("Forward recordings", isOn: $receiver.forwarding)
            if receiver.forwarding { Text(receiver.relayStatus).font(.caption) }
          }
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
              if receiver.forwarding {
                Button(receiver.analyses[url.lastPathComponent] == nil ? "Analyze" : "Re-analyze") {
                  receiver.analyze(url)
                }
              }
              if let analysis = receiver.analyses[url.lastPathComponent] {
                VStack(alignment: .leading) {
                  Text(analysis.summary)
                  if !analysis.episodes.isEmpty {
                    Text(analysis.episodeTimes).font(.caption).foregroundStyle(.secondary)
                  }
                }
              }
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
