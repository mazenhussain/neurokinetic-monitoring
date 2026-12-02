// Run from the repository root using the command in src/apple/README.md.
import Foundation

let samples = [
  MotionSample(time: 0, x: -12.5, y: 4, z: 0),
  MotionSample(time: 0.01, x: 3.5, y: -8, z: 2),
]
let batch = MotionBatch(session: UUID(), samples: samples)
let decoded = try JSONDecoder().decode(MotionBatch.self, from: JSONEncoder().encode(batch))
precondition(decoded.session == batch.session)
precondition(decoded.samples.map(\.row) == samples.map(\.row))
let csv = MotionSample.header + samples.map(\.row).joined()
precondition(
  csv == "time_s,gyro_x_deg_s,gyro_y_deg_s,gyro_z_deg_s\n0.0,-12.5,4.0,0.0\n0.01,3.5,-8.0,2.0\n")
print("Passed synthetic Watch message round-trip and detector CSV contract.")

let watch = UUID()
let recording = RecordingName(session: batch.session, watch: watch)
let saved = URL(fileURLWithPath: recording.stem + ".csv")
precondition(RecordingName(file: saved)?.watch == watch)
precondition(RecordingName(file: saved)?.session == batch.session)
precondition(
  RecordingName(file: URL(fileURLWithPath: batch.session.uuidString + ".csv"))?.watch == nil)
let identified = MotionBatch(session: batch.session, samples: samples, watchID: watch)
let roundTrip = try JSONDecoder().decode(MotionBatch.self, from: JSONEncoder().encode(identified))
precondition(roundTrip.watchID == watch && decoded.watchID == nil)

let result = Data(
  #"{"duration_s": 600, "rate_hz": 99.8, "analysed_s": 596, "tremor_s": 48, "tremor_fraction": 0.0805, "episodes": [[12, 40], [300, 324]], "model": "14f60fe0e468"}"#
    .utf8)
let analysis = try Analysis.decoder.decode(Analysis.self, from: result)
precondition(analysis.summary == "Tremor 0.8 min (8%) · 2 episodes")
precondition(analysis.episodeTimes == "12–40 s, 300–324 s")
let quiet = Analysis(
  durationS: 60, analysedS: 56, tremorS: 0, tremorFraction: 0, episodes: [], model: "")
precondition(quiet.summary == "No tremor detected")
print("Passed server analysis result decoding.")
