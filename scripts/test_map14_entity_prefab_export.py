"""Verify selected Map14 prefabs against historical exports or explicit current replacements."""
import argparse
import json
import hashlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "assets/reference/official-map/map14-native-entity-input-source-manifest.json"
EXPORT_RECEIPT = ROOT / "assets/reference/official-map/map14-native-entity-export-source-manifest.json"
EXPORT_ROOT = ROOT / ".tools/map14-entity-native-cache-871_156598/restored"
PACKAGED_ROOT = ROOT / "unity/Assets/Official/World/Map/14/NativeEntityPrefabs"
CURRENT_FIELDS = ROOT / "assets/reference/official-map/current-map14-entity-component-fields-source-manifest.json"
CURRENT_LOCK_FIELDS = ROOT / "assets/reference/official-map/current-map14-lock-component-fields-source-manifest.json"
CURRENT_REINDEXED_VIEWS = ROOT / "assets/reference/official-map/current-map14-reindexed-view-fields-source-manifest.json"


def main(require_cache=False):
    source = json.loads(MANIFEST.read_bytes())
    receipt = json.loads(EXPORT_RECEIPT.read_bytes())
    assert source["manifest"] == receipt["manifest"] == "871_156598"
    prefabs = source["selection"]["prefabs"]
    assert len(prefabs) == 416
    exported = {
        Path(row["input"]).as_posix(): row
        for row in receipt["outputs"]
        if row["input"].endswith(".prefab")
    }
    assert len(exported) >= len(prefabs)
    current = {}
    for current_receipt in (CURRENT_FIELDS, CURRENT_LOCK_FIELDS, CURRENT_REINDEXED_VIEWS):
        if not current_receipt.exists():
            continue
        from official_source import OfficialSource
        active = OfficialSource()
        replacement = json.loads(current_receipt.read_bytes())
        assert replacement['manifest'] == active.version and replacement['apk_sha256'] == active.apk_sha256
        selected = {row['path']: row for row in replacement['outputs']}
        assert len(selected) == len(replacement['outputs']) and not current.keys() & selected.keys()
        if replacement.get('validation_required'):
            validation = replacement['validation']['result']
            assert validation['completed'] and validation['map_entry_passed'] and validation['map_restore_passed']
            assert validation['outputs'] == {path: row['sha256'] for path, row in selected.items()}
        current.update(selected)
    for entry in prefabs:
        relative = Path(entry["path"].replace("Assets/Prefabs/", "", 1))
        export_input = Path(".tools/map14-entity-native-cache-871_156598/export/ExportedProject") / entry["path"]
        output = exported.get(export_input.as_posix())
        assert output is not None, entry["path"]
        restored = EXPORT_ROOT / "Prefabs" / relative
        packaged = PACKAGED_ROOT / "Prefabs" / relative
        assert packaged.is_file(), entry["path"]
        # Git can check text assets out with CRLF. The recorded native YAML is
        # LF; compare that exact text without changing fields or expected hashes.
        replacement = current.get(packaged.relative_to(ROOT).as_posix())
        if replacement:
            historical = replacement['historical']['record']
            assert historical['originalPath'] == entry['path']
            assert historical['prefab']['sha256'] == output['sha256']
            assert replacement['source']['bundle'] == entry['source']['bundle']
            assert hashlib.sha256(packaged.read_bytes()).hexdigest() == replacement['sha256'], entry['path']
            assert hashlib.sha256(Path(str(packaged) + '.meta').read_bytes()).hexdigest() == replacement['meta_sha256']
        else:
            assert hashlib.sha256(packaged.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == output["sha256"], entry["path"]
        if require_cache or restored.exists():
            assert restored.is_file(), entry["path"]
            assert hashlib.sha256(restored.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == output["sha256"], entry["path"]
    print(f"Map14 native entity prefab source binding passed: {len(prefabs)} roots, {len(current)} explicit current replacements; historical cache required={require_cache}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-cache", action="store_true")
    main(parser.parse_args().require_cache)
