# Wrist capture

Open WristMonitor.xcodeproj in Xcode. The checked-in project includes WristMonitor (iOS 17+) and its embedded WristCapture companion (watchOS 10+). XcodeGen is needed only to regenerate the project after changing project.yml.

For a device run, select your development team for both targets and use a paired development iPhone and Watch. If a bundle ID must change, update both identifiers and the companion identifier together. Run the phone and Watch schemes on their respective devices. Keep both apps open for this foreground prototype.

Tap Start recording on the Watch. Rotate the Watch and check that both traces respond. The Watch requests 100 Hz and displays the delivered average sampling rate. Colours represent signed rotation rate on X, Y and Z, with a common adaptive vertical scale. Stop and save queues the completed CSV for background transfer. Tap the recording on the phone to share it. During a connection interruption the live phone trace pauses; the Watch continues writing locally while capture is active. Retry saved transfers on the Watch if needed.

Each CSV row contains time_s (seconds from the first sample), gyro_x_deg_s, gyro_y_deg_s, and gyro_z_deg_s (degrees per second). Use actual timestamps when analysing a recording. Capture does not label tremor. Check wrist-down continuity, delivered rate, CSV arrival and phone trace latency on real devices before the demo. The simulator can launch the UI but does not supply physical Watch motion.

From the repository root, run the synthetic interchange check on macOS:

```sh
xcrun swiftc src/apple/src/shared/MotionSample.swift tests/apple/main.swift -o /tmp/team19-motion-check
/tmp/team19-motion-check
```

Keep participant recordings outside the repository.

Set the iPhone build setting `MOTION_RECEIVER_URL` to the HTTPS address of the laptop analysis server (see [setup](../../docs/setup.md)). The phone forwards batches while it draws the trace and sends the completed CSV for analysis after Stop. Forwarding defaults to on and remembers an opt-out. Capture and file sharing remain available without an endpoint.

Each saved recording has an Analyze button (Re-analyze once a result exists). The server runs the adopted tremor detector and returns tremor time, the share of the recording with tremor and the episode times, which appear under the recording. Results are saved beside the CSV as `<recording>.json` and survive relaunches.

For internal TestFlight, choose your team locally for both targets, archive the iPhone scheme, and check that the archive contains its watch companion with the same marketing version and build number. Supply the receiver setting when archiving.
