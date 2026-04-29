from backend.dsp.analysis import analyze_recording
import glob, os

wavs = sorted(glob.glob('G:/My Drive/Stethoscope_Recordings/*.wav'))
if not wavs:
    wavs = sorted(glob.glob('samples/*.wav'))

print(f"{'File':<45} {'BPM':>6}  {'Systole':>9}  {'Diastole':>10}  S1  S2")
print("-" * 90)
bpms = []
for wav in wavs:
    try:
        r = analyze_recording(wav)
        name = os.path.basename(wav)[:44]
        bpms.append(r['bpm'])
        flag = " << HIGH" if r['bpm'] > 120 else ""
        print(f"{name:<45} {r['bpm']:>6.1f}  {r['systole_ms']:>7.1f}ms  {r['diastole_ms']:>8.1f}ms  {len(r['s1_peaks']):>2}  {len(r['s2_peaks']):>2}{flag}")
    except Exception as e:
        print(f"  ERROR: {os.path.basename(wav)} -> {e}")

if bpms:
    import numpy as np
    print(f"\nSummary: {len(bpms)} files | BPM min={min(bpms):.1f} median={float(np.median(bpms)):.1f} max={max(bpms):.1f}")
