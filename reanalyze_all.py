"""Re-analyze all recordings that are not 'done'."""
import requests, time

r = requests.get('http://localhost:8001/api/recordings?limit=200')
recs = r.json()

# Target: everything except already-done
to_fix = [rec for rec in recs if rec.get('analysis_status') != 'done']
already = [rec for rec in recs if rec.get('analysis_status') == 'done']

print(f"Total: {len(recs)} | Already done: {len(already)} | To fix: {len(to_fix)}")

for rec in to_fix:
    rid  = rec['id']
    name = rec['filename'][:45]
    status = rec.get('analysis_status', '?')
    resp = requests.post(f'http://localhost:8001/api/analyze/{rid}')
    print(f"  [{rid:3d}] {name:<45} ({status}) -> queued {resp.status_code}")
    time.sleep(0.1)

print(f"\nQueued {len(to_fix)} recordings. Watch the dashboard — they will update within 30-60 seconds.")
