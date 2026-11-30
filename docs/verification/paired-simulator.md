# Build 2 simulator performance

November 29, 2026. The release-configuration phone and watch apps ran on a paired iPhone 18 Pro Max and Apple watch Series 12 simulator on the M5. For this measurement, a temporary fixture supplied 25 synthetic samples every 250 ms in place of Core Motion. The phone used its ordinary URLSession upload path with the automatic-forwarding default. A private loopback test receiver accepted the data. This avoids exercising production upload permissions from a Mac.

| App | Idle median CPU | Streaming median CPU | Highest sampled streaming CPU | Streaming median RSS | Highest sampled streaming RSS |
|---|---:|---:|---:|---:|---:|
| watch | 0.0% | 1.2% | 2.4% | 171.3 MiB | 171.3 MiB |
| Phone | 0.0% | 1.5% | 8.4% | 226.6 MiB | 226.6 MiB |

Process samples were taken approximately every two seconds with macOS ps. CPU percentages refer to the host process. RSS includes resident shared pages. The separate macOS footprint measurement during streaming showed 15 MB for the watch and 21 MB for the phone, with peaks of 15 MB and 22 MB respectively at that observation. These values describe different memory metrics.

The watch wrote 9,000 rows (543,217 bytes) in 90 seconds. The test receiver received 9,000 unique rows and assigned watch 1. Similar CSV values at this sampling rate would occupy about 20.7 MiB/hour per retained copy. The watch retains its transferred file and the phone saves the CSV it receives. A complete-file transfer needs hardware verification. The apps keep up to 500 recent graph samples and the phone caps simultaneous live uploads at four. The CSV archive has no automatic retention limit.

This is a short synthetic test. It bypasses the sensor callback and uses a local receiver. It does not measure wrist-down operation, battery drain, Tailscale radio energy, physical-device UI latency or long-run memory growth. No physical pair was exposed to Xcode. The physical-device checks are tracked in #20 and #21.
