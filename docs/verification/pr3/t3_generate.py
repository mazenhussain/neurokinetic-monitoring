import csv, math, sys
import numpy as np

FS, DUR = 100.0, 60.0
FREQS = [2.0, 3.5, 4.0, 4.3, 5.0, 5.7, 6.0, 7.0, 7.5, 9.0, 10.0]
T_AMP = 5.0
AMPS = {'near': 1.2*T_AMP, 'high': 3.0*T_AMP}  # target in-band RMS on the dominant axis direction
SEEDS = [1, 2, 3]
CONDITIONS = ['noise', 'jitter', 'drift', 'mixed']
AXIS = np.array([0.80, 0.50, 0.33]); AXIS = AXIS/np.linalg.norm(AXIS)   # fixed tremor direction across the 3 axes
NOISE_RMS = np.array([0.77, 0.46, 0.33])      # deg/s per axis: median of PADS healthy rest recordings (60 subjects, both wrists). PLACEHOLDER until our own watch rest recording exists
ACC_NOISE_RMS = 0.003                         # g: median of the same PADS recordings. PLACEHOLDER
JITTER_MS = 2.0
DRIFT_PEAK = 3.0                              # deg/s
MOVE_HZ, MOVE_PEAK, MOVE_ACC = 1.2, 20.0, 0.05  # voluntary movement: deg/s on a different axis, g

def cases():
    n = 0
    for f in FREQS:
        for amp in AMPS:
            for cond in CONDITIONS:
                for seed in SEEDS:
                    n += 1
                    yield dict(case_id=f't3_{n:03d}', freq_hz=f, amp_level=amp, target_rms_dps=AMPS[amp], condition=cond, seed=seed,
                               in_band=int(3.5 <= f <= 7.5), calibration_or_evaluation='calibration' if seed == 1 else 'evaluation')

def generate(c):
    rng = np.random.default_rng(100000*c['seed'] + int(round(c['freq_hz']*100)) + (7 if c['amp_level'] == 'high' else 0) + 13*CONDITIONS.index(c['condition']))
    n = int(DUR*FS); t_nom = np.arange(n)/FS
    t = t_nom + (rng.uniform(-JITTER_MS, JITTER_MS, n)/1000.0 if c['condition'] == 'jitter' else 0.0)
    t = np.maximum.accumulate(t)                                   # timestamps never go backwards
    phase = rng.uniform(0, 2*math.pi); peak = c['target_rms_dps']*math.sqrt(2)
    g = np.outer(peak*np.sin(2*math.pi*c['freq_hz']*t + phase), AXIS) + rng.normal(0, NOISE_RMS, (n, 3))
    a = rng.normal(0, ACC_NOISE_RMS, (n, 3))
    if c['condition'] == 'drift':
        g += np.outer(DRIFT_PEAK*np.sin(2*math.pi*0.08*t + rng.uniform(0, 6.28)), [0.3, 0.9, 0.3])
    if c['condition'] == 'mixed':
        mv = np.sin(2*math.pi*MOVE_HZ*t + rng.uniform(0, 6.28))
        g += np.outer(MOVE_PEAK*mv, [0.1, 0.2, 0.97]); a += np.outer(MOVE_ACC*mv, [0.9, 0.4, 0.1])
    return t, g, a

def main():
    mode = sys.argv[1]
    if mode == 'manifest':
        rows = list(cases())
        with open(sys.argv[2], 'w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        print(len(rows), 'cases')
    elif mode == 'export':
        c = next(x for x in cases() if x['case_id'] == sys.argv[2]); t, g, a = generate(c)
        with open(sys.argv[3], 'w', newline='') as fh:
            w = csv.writer(fh); w.writerow(['timestamp_s', 'gyro_x_dps', 'gyro_y_dps', 'gyro_z_dps', 'acc_x_g', 'acc_y_g', 'acc_z_g'])
            for i in range(len(t)): w.writerow([f'{t[i]:.5f}', *[f'{v:.4f}' for v in g[i]], *[f'{v:.5f}' for v in a[i]]])
        print(c)

if __name__ == '__main__':
    main()
