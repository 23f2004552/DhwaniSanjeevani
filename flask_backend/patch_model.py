import zipfile, json, shutil, os
from pathlib import Path

MODEL_PATH = Path(r"F:\dhwani-sanjeevani\dhwani-sanjeevani\models\dhwani_v7.keras")
PATCHED_PATH = MODEL_PATH.with_name("dhwani_v7_patched.keras")

# .keras files are zip archives
shutil.copy(MODEL_PATH, PATCHED_PATH)

with zipfile.ZipFile(PATCHED_PATH, "r") as z:
    names = z.namelist()
    files = {name: z.read(name) for name in names}

# Find and patch the config file
CONFIG_FILE = "config.json"
config = json.loads(files[CONFIG_FILE])

def strip_quantization(obj):
    if isinstance(obj, dict):
        obj.pop("quantization_config", None)
        for v in obj.values():
            strip_quantization(v)
    elif isinstance(obj, list):
        for item in obj:
            strip_quantization(item)
    return obj

config = strip_quantization(config)
files[CONFIG_FILE] = json.dumps(config).encode("utf-8")

# Rewrite the zip
with zipfile.ZipFile(PATCHED_PATH, "w", zipfile.ZIP_DEFLATED) as z:
    for name, data in files.items():
        z.writestr(name, data)

print("Patched model saved to:", PATCHED_PATH)