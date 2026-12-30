"""Install the same pinned MediaPipe browser assets locally and in Docker."""
import base64
import hashlib
import io
from pathlib import Path
import shutil
import tarfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "shared/frontend/static/vendor/browser-pose"
VERSION = "0.10.35"
URL = f"https://registry.npmjs.org/@mediapipe/tasks-vision/-/tasks-vision-{VERSION}.tgz"
INTEGRITY = "HOvadwVRE6JC+45nyYhmnywnr5h/J8KZvOeUNVOG9q/0875pZgItznFB9bRTvLc264YSJqiZ1NsIpCStJw/egg=="

with urlopen(URL, timeout=60) as response:
    archive = response.read(20 * 1024 * 1024 + 1)
if base64.b64encode(hashlib.sha512(archive).digest()).decode() != INTEGRITY:
    raise RuntimeError("MediaPipe package integrity mismatch")

DEST.mkdir(parents=True, exist_ok=True)
with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
    for filename in ("vision_bundle.mjs", "package.json", *(
        f"wasm/{stem}.{suffix}"
        for stem in ("vision_wasm_internal", "vision_wasm_module_internal", "vision_wasm_nosimd_internal")
        for suffix in ("js", "wasm")
    )):
        member = package.getmember("package/" + filename)
        if not member.isfile():
            raise RuntimeError("Unexpected package entry: " + filename)
        out = DEST / filename
        out.parent.mkdir(parents=True, exist_ok=True)
        with package.extractfile(member) as source, out.open("wb") as target:
            shutil.copyfileobj(source, target)
    for member in package.getmembers():
        if member.isfile() and member.name in {"package/LICENSE", "package/LICENSE.txt", "package/NOTICE", "package/NOTICE.txt"}:
            with package.extractfile(member) as source, (DEST / Path(member.name).name).open("wb") as target:
                shutil.copyfileobj(source, target)

shutil.copyfile(ROOT / "shared/frontend/assets/models/pose_landmarker_lite.task", DEST / "model.task")
print(f"MediaPipe {VERSION}: browser assets installed and verified")
