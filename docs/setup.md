# Setup

_TODO: how to set up and run each component._

## Analysis server (laptop)

The phone sends each completed Watch recording to this server, which runs the adopted tremor detector (`data/models/candidate_c_band_run3.joblib`) and returns the result. See [ADR 0001](decisions/0001-laptop-inference-for-demo.md).

1. `pip install -r requirements.txt`, and put the model file in `data/models/`.
2. The phone only connects over HTTPS. Make a certificate for the laptop's address (for the hotspot, `192.168.137.1`), and keep both files out of the repository:

   ```sh
   openssl req -x509 -newkey rsa:2048 -nodes -days 90 -keyout key.pem -out cert.pem      -subj "/CN=192.168.137.1" -addext "subjectAltName=IP:192.168.137.1"
   ```

3. Install `cert.pem` on the iPhone (AirDrop or email it, then Settings › General › VPN & Device Management), and turn on full trust in Settings › General › About › Certificate Trust Settings.
4. Start the server: `python src/live/server.py --cert cert.pem --key key.pem` (port 8443). Recordings are saved to `data/private/recordings/`.
5. Build the phone app with `MOTION_RECEIVER_URL=https://192.168.137.1:8443`, and check `https://192.168.137.1:8443/health` in Safari on the phone.

To analyse a CSV without the phone: `python src/live/analyze.py recording.csv`.
