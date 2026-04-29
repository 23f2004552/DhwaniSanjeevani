"""Test signal quality gate on both real and idle recordings."""
import numpy as np
from scipy.io.wavfile import write as wav_write
from backend.dsp.analysis import signal_quality_score, analyze_recording
import glob, os

FS = 2000

# 1. Simulate IDLE recording (just background noise / hum — no heartbeat)
print("=== Simulated Idle (no chest) ===")
t = np.linspace(0, 10, 10 * FS)
idle = (np.random.randn(len(t)) * 200 +          # white noise
        np.sin(2 * np.pi * 50 * t) * 500).astype(np.int16)  # + 50Hz mains hum
wav_write("samples/test_idle.wav", FS, idle)
score, label = signal_quality_score(idle.astype(np.float64), FS)
print(f"  Score: {score}/100  Label: {label}")
r = analyze_recording("samples/test_idle.wav")
print(f"  BPM: {r['bpm']}  S1: {len(r['s1_peaks'])}  signal_label: {r['signal_label']}\n")

# 2. Test on real recordings
print("=== Real Recordings ===")
wavs = sorted(glob.glob("G:/My Drive/Stethoscope_Recordings/*.wav"))[:5]
for wav in wavs:
    score, label = signal_quality_score(
        __import__("scipy.io.wavfile", fromlist=["read"]).read(wav)[1].astype(np.float64), FS
    )
    print(f"  {os.path.basename(wav)[:45]:<46}  {score:3d}/100  {label}")
