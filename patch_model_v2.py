"""
Patches dhwani_v7.keras for compatibility with TF 2.15 / Keras 2.x.
Removes quantization_config and replaces keras.src.* module references.
Run once: python patch_model_v2.py
"""
import zipfile, json, shutil, re
from pathlib import Path

MODEL_PATH   = Path('models/dhwani_v7.keras')
PATCHED_PATH = Path('models/dhwani_v7_patched.keras')

shutil.copy(MODEL_PATH, PATCHED_PATH)

with zipfile.ZipFile(PATCHED_PATH, 'r') as z:
    files = {name: z.read(name) for name in z.namelist()}

# Patch config.json
raw = files['config.json'].decode('utf-8')

# 1. Strip quantization_config entries
data = json.loads(raw)

def patch(obj):
    if isinstance(obj, dict):
        obj.pop('quantization_config', None)
        for v in obj.values():
            patch(v)
    elif isinstance(obj, list):
        for item in obj:
            patch(item)
    return obj

data = patch(data)
raw = json.dumps(data)

# 2. Replace keras.src.* → keras.*  (version compatibility)
raw = raw.replace('keras.src.models.functional', 'keras.src.models.functional')
# Some TF versions need keras.engine.functional
raw = re.sub(r'"module":\s*"keras\.src\.', '"module": "keras.', raw)
raw = re.sub(r'"module":\s*"keras\.layers\.', '"module": "keras.layers.', raw)

files['config.json'] = raw.encode('utf-8')

# Rewrite zip
with zipfile.ZipFile(PATCHED_PATH, 'w', zipfile.ZIP_DEFLATED) as z:
    for name, data in files.items():
        z.writestr(name, data)

print('[OK] Patched model saved to:', PATCHED_PATH)
