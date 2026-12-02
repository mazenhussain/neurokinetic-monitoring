import Foundation
import SwiftUI

struct MotionSample: Codable {
  let time: Double  // Seconds since the first sensor sample.
  let x: Double  // Signed Core Motion rotation rate, degrees per second.
  let y: Double
  let z: Double

  static let header = "time_s,gyro_x_deg_s,gyro_y_deg_s,gyro_z_deg_s\n"
  var row: String { "\(time),\(x),\(y),\(z)\n" }
}

struct MotionBatch: Codable {
  let session: UUID
  let samples: [MotionSample]
  var watchID: UUID? = nil
}

// The laptop server's tremor result for one recording.
struct Analysis: Codable {
  static let decoder: JSONDecoder = {
    let decoder = JSONDecoder()
    decoder.keyDecodingStrategy = .convertFromSnakeCase
    return decoder
  }()

  let durationS: Double
  let analysedS: Double
  let tremorS: Double
  let tremorFraction: Double
  let episodes: [[Double]]  // [start_s, end_s] from the first sample
  let model: String

  var summary: String {
    guard tremorS > 0 else { return "No tremor detected" }
    let count = episodes.count == 1 ? "1 episode" : "\(episodes.count) episodes"
    return String(format: "Tremor %.1f min (%.0f%%) · ", tremorS / 60, tremorFraction * 100) + count
  }

  var episodeTimes: String {
    episodes.map { String(format: "%.0f–%.0f s", $0[0], $0[1]) }.joined(separator: ", ")
  }
}

// Legacy recordings contain only the session UUID.
struct RecordingName {
  let session: UUID
  let watch: UUID?

  var stem: String { session.uuidString + (watch.map { "_" + $0.uuidString } ?? "") }

  init(session: UUID, watch: UUID?) {
    self.session = session
    self.watch = watch
  }

  init?(file: URL) {
    let parts = file.deletingPathExtension().lastPathComponent.components(separatedBy: "_")
    guard parts.count <= 2, let session = UUID(uuidString: parts[0]) else { return nil }
    self.session = session
    if parts.count == 2 {
      guard let id = UUID(uuidString: parts[1]) else { return nil }
      watch = id
    } else {
      watch = nil
    }
  }
}

struct MotionTrace: View {
  let samples: [MotionSample]

  var body: some View {
    Canvas { context, size in
      guard let end = samples.last?.time else { return }
      let start = max(0, end - 4)
      let visible = samples.filter { $0.time >= start }
      let peak = max(10, visible.reduce(0) { max($0, abs($1.x), abs($1.y), abs($1.z)) })
      for (axis, color) in [(\MotionSample.x, Color.red), (\.y, .green), (\.z, .blue)] {
        var path = Path()
        var previous: Double?
        for sample in visible {
          let point = CGPoint(
            x: (sample.time - start) / 4 * size.width,
            y: (1 - sample[keyPath: axis] / peak) * size.height / 2)
          if let previous, sample.time - previous < 0.1 {
            path.addLine(to: point)
          } else {
            path.move(to: point)
          }
          previous = sample.time
        }
        context.stroke(path, with: .color(color), lineWidth: 1.5)
      }
    }.accessibilityLabel("Four seconds of wrist rotation on three axes")
  }
}
