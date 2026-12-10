"""Replace an existing mainline falloff PNG from the current Unity renderer texture."""
import argparse
import hashlib
import io
import json
import re
import subprocess
from pathlib import Path

from PIL import Image

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource

def paths(map_id):
    if map_id not in (11, 12):
        raise ValueError("Unsupported mainline map")
    return (
        Path(f"unity/Assets/Official/World/Map/{map_id}/Resources/Map{map_id}/Fog/FalloffLookupTexture.png"),
        Path(f"assets/reference/official-map/map{map_id}-region-lights-source-manifest.json"),
        Path(f"assets/reference/official-map/current-map{map_id}-falloff-texture-source-manifest.json"),
    )


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main(map_id):
    png, history_path_relative, receipt_relative = paths(map_id)
    assert not (ROOT / receipt_relative).exists(), receipt_relative
    dirty = set(subprocess.check_output(["git", "diff", "HEAD", "--name-only", "-z"], cwd=ROOT).decode().split("\0"))
    for path in (png, Path(str(png) + ".meta"), history_path_relative, receipt_relative):
        assert path.as_posix() not in dirty, ("Concurrent change", path)

    png_path, meta_path, history_path = ROOT / png, ROOT / Path(str(png) + ".meta"), ROOT / history_path_relative
    previous_png, previous_meta, history_raw = png_path.read_bytes(), meta_path.read_bytes(), history_path.read_bytes()
    history = json.loads(history_raw)
    assert history["falloffTexture"]["path"] == png.as_posix()
    assert sha(previous_png) == history["falloffTexture"]["sha256"]
    assert re.search(rb"(?m)^guid: [a-f0-9]{32}\r?$", previous_meta)

    source = OfficialSource()
    with CurrentNativeApk(source.prepared_path / "native-conversion", source.version) as apk:
        apk.load_builtin("assets/bin/Data/data.unity3d")
        matches = [o for o in apk.env.objects if o.type.name == "Texture2D" and o.path_id == 16
                   and o.assets_file.name == "globalgamemanagers.assets"]
        obj, = matches
        texture = obj.read()
        pixels = texture.get_image_data()
        assert texture.m_Name == "FalloffLookupTexture"
        assert texture.m_TextureFormat == 4 and (texture.m_Width, texture.m_Height) == (2048, 128)
        conversion_path = source.prepared_path / "native-conversion/all-assets/windows-textures/source-manifest.json"
        conversion_raw = conversion_path.read_bytes()
        conversion = json.loads(conversion_raw)
        converted, = [r for r in conversion["textures"] if r["source"]["cab"] == obj.assets_file.name
                     and r["source"]["path_id"] == str(obj.path_id)]
        assert sha(pixels) == converted["pixels_sha256"]
        image = Image.frombytes("RGBA", (texture.m_Width, texture.m_Height), pixels)
        output = io.BytesIO()
        image.save(output, format="PNG")
        replacement = output.getvalue()

    with Image.open(io.BytesIO(replacement)) as check:
        assert check.format == "PNG" and check.mode == "RGBA" and check.size == (2048, 128)
        pixels_sha256 = sha(check.tobytes())
    assert sha(previous_meta) == sha(meta_path.read_bytes())
    assert previous_png == png_path.read_bytes() and previous_meta == meta_path.read_bytes()

    proof = {
        "format": 1,
        "manifest": source.version,
        "apk_sha256": source.apk_sha256,
        "operation": f"Replace the existing Map{map_id} FalloffLookupTexture PNG with the current global Unity renderer texture; PNG RGBA format and dimensions match, so no runtime validation is required.",
        "inputs": [
            {"path": png.as_posix(), "sha256": sha(previous_png)},
            {"path": str(png) + ".meta", "sha256": sha(previous_meta)},
            {"path": history_path_relative.as_posix(), "sha256": sha(history_raw)},
            {"path": conversion_path.relative_to(ROOT).as_posix(), "sha256": sha(conversion_raw)},
        ],
        "source": {**apk.provenance(obj), "object_sha256": sha(obj.get_raw_data()), "name": obj.read().m_Name,
                   "width": image.width, "height": image.height, "format": "RGBA32",
                   "pixels_sha256": pixels_sha256},
        "outputs": [{"path": png.as_posix(), "sha256": sha(replacement), "meta_sha256": sha(previous_meta),
                     "width": image.width, "height": image.height, "mode": image.mode,
                     "pixels_sha256": pixels_sha256}],
    }
    png_path.write_bytes(replacement)
    (ROOT / receipt_relative).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Replaced existing Map{map_id} falloff PNG from current renderer texture")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--map-id", type=int, choices=(11, 12), required=True)
    main(parser.parse_args().map_id)
