"""Record current-source proof for the existing Map12 terrain catalog bindings."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from official_source import OfficialSource, ROOT


CATALOG = ROOT / "unity/Assets/Game/Resources/Map12/Native/native-terrain-catalog.asset"
TERRAIN_RECEIPT = ROOT / "assets/reference/official-map/map12-native-terrain-source-manifest.json"
RECEIPT = ROOT / "assets/reference/official-map/current-map12-native-terrain-catalog-source-manifest.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def guid_for(meta: Path) -> str:
    match = re.search(r"(?m)^guid: ([a-f0-9]{32})$", meta.read_text(encoding="utf-8-sig"))
    if not match:
        raise ValueError("Unity metadata has no GUID: " + path.as_posix())
    return match.group(1)


def build() -> dict:
    source = OfficialSource()
    terrain = json.loads(TERRAIN_RECEIPT.read_bytes())
    if terrain.get("manifest") != source.version or terrain.get("apk_sha256") != source.apk_sha256:
        raise ValueError("Map12 terrain receipt is not from the configured current source")
    outputs = {row["path"]: row for row in terrain["outputs"]}
    catalog_text = CATALOG.read_text(encoding="utf-8-sig")
    catalog_guids = set(re.findall(r"guid: ([a-f0-9]{32})", catalog_text))
    guid_paths = {}
    for meta in (ROOT / "unity/Assets").rglob("*.meta"):
        asset = meta.with_suffix("")
        if not asset.is_file():
            continue
        try:
            guid_paths[guid_for(meta)] = asset
        except (FileNotFoundError, UnicodeDecodeError, ValueError):
            continue
    dependencies = []
    for guid in sorted(catalog_guids):
        path = guid_paths.get(guid)
        if path is None:
            raise ValueError("Catalog dependency GUID is unresolved: " + guid)
        relative = path.relative_to(ROOT).as_posix()
        if relative.endswith("NativeMap13AssetCatalog.cs"):
            continue
        record = outputs.get(relative)
        if record is None or record["sha256"] != sha(path):
            raise ValueError("Catalog dependency lacks current terrain proof: " + relative)
        meta = Path(str(path) + ".meta")
        dependencies.append(dict(guid=guid, path=relative, sha256=sha(path),
                                 meta_sha256=sha(meta), terrain_receipt=TERRAIN_RECEIPT.relative_to(ROOT).as_posix()))
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
                  catalog=dict(path=CATALOG.relative_to(ROOT).as_posix(), sha256=sha(CATALOG),
                               meta_sha256=sha(Path(str(CATALOG) + ".meta"))),
                  dependencies=dependencies,
                  terrain_receipt=dict(path=TERRAIN_RECEIPT.relative_to(ROOT).as_posix(), sha256=sha(TERRAIN_RECEIPT)),
                  format_changed=False,
                  operation="Authenticate the existing Map12 terrain catalog without changing its serialized fields, GUIDs or loading paths. Every referenced terrain payload is already an installed output of the configured current source; no unused resource is converted.",
                  generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__))))
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Authenticated Map12 terrain catalog dependencies:", len(dependencies), flush=True)
    return result


if __name__ == "__main__":
    build()
