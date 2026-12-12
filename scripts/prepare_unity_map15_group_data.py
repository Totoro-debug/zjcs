"""Package the current official Map15 tower map group as per-map Unity Resources."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_map_codec import entities, ground, unpack
from prepare_mainline_map_definition import MainlineMapSource

SCRIPT = Path(__file__).resolve()
OUT = ROOT / "unity/Assets/Game/Resources/Map15/Group"
RECEIPT = ROOT / "assets/reference/official-map/map15-group-data-source-manifest.json"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def write_json(path, value, previous_outputs):
    raw = encode(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        existing = path.read_bytes()
        if existing == raw:
            return digest(raw)
        try:
            relative = path.relative_to(ROOT).as_posix()
        except ValueError:
            relative = ""
        expected = previous_outputs.get(relative)
        if expected not in (digest(existing), digest(existing.replace(b"\r\n", b"\n"))):
            raise ValueError("Refusing to replace an unrecognized Map15 resource: " + str(path))
    path.write_bytes(raw)
    return digest(raw)


def components_as_array(values):
    return [{"name": name, "json": json.dumps(value, ensure_ascii=False, sort_keys=True,
                                               separators=(",", ":"))}
            for name, value in sorted(values.items())]


def write_meta(path, identity):
    guid = hashlib.md5(("zjcs-map15-group:" + identity).encode()).hexdigest()
    raw = (f"fileFormatVersion: 2\nguid: {guid}\nTextScriptImporter:\n"
           "  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n").encode()
    target = Path(str(path) + ".meta")
    if target.exists():
        existing = target.read_bytes()
        if existing not in (raw, raw.replace(b"\n", b"\r\n")):
            raise ValueError("Refusing to replace unrelated Unity metadata: " + str(target))
    else:
        target.write_bytes(raw)


def write_folder_meta(path, identity):
    guid = hashlib.md5(("zjcs-map15-group:" + identity).encode()).hexdigest()
    raw = (f"fileFormatVersion: 2\nguid: {guid}\nfolderAsset: yes\nDefaultImporter:\n"
           "  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n").encode()
    target = Path(str(path) + ".meta")
    if target.exists():
        existing = target.read_text(encoding="utf-8")
        if "guid: " not in existing or "folderAsset: yes" not in existing or "DefaultImporter:" not in existing:
            raise ValueError("Existing Unity metadata is not a folder asset: " + str(target))
        existing_guid = next(line[6:].strip() for line in existing.splitlines() if line.startswith("guid: "))
        if len(existing_guid) != 32:
            raise ValueError("Existing Unity folder metadata has an invalid GUID: " + str(target))
        normalized = (f"fileFormatVersion: 2\nguid: {existing_guid}\nfolderAsset: yes\nDefaultImporter:\n"
                      "  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n").encode()
        if target.read_bytes() != normalized:
            target.write_bytes(normalized)
    else:
        target.write_bytes(raw)


def build(output=OUT, receipt=RECEIPT):
    previous_receipt_raw = receipt.read_bytes() if receipt.is_file() else b""
    previous_receipt = json.loads(previous_receipt_raw) if previous_receipt_raw else {}
    previous_outputs = {row["path"]: row["sha256"] for row in previous_receipt.get("outputs", [])}
    if output.resolve() == OUT.resolve():
        for path, expected in previous_outputs.items():
            target = ROOT / path
            if not target.is_file() or expected not in (digest(target.read_bytes()),
                    digest(target.read_bytes().replace(b"\r\n", b"\n"))):
                raise ValueError("Preserve changed Map15 group resource: " + path)

    source = MainlineMapSource(15)
    apk = source.apk
    maps, _ = source.table("config_luban_map", "map", "TbMapInfo")
    all_map_ids = {row["ClassId"] for row in maps}
    maps = sorted((row for row in maps if row.get("MapGroupId") == 15), key=lambda row: row["ClassId"])
    ids = {row["ClassId"] for row in maps}
    regions, _ = source.table("config_luban_map", "map_region", "TbMapRegionInfo")
    regions = sorted((row for row in regions if row.get("ClassId") in ids),
                     key=lambda row: (row["ClassId"], row["Region"]))
    if not maps or len(ids) != len(maps) or 15 not in ids:
        raise ValueError("Current official Map15 group table is empty or has duplicate maps")

    decoded = {}
    required_templates = set()
    for map_row in maps:
        map_id = int(map_row["ClassId"])
        nav = ground(source.payload("config_ec_maprootentitylite", f"/{map_id}.g.bytes")[1])
        placement = entities(source.payload("config_mapinfowrap", f"/mapinfowrap_{map_id}.g.bytes")[1])
        if nav["id"] != map_id or placement["id"] != map_id:
            raise ValueError("Current Map15 navigation/placement identity differs: " + str(map_id))
        local = {}
        raw = source.payload("config_ec", f"/map_{map_id}.g.bytes")[1]
        for parent, entity_id, components in unpack(raw)[0]:
            if parent != map_id or entity_id in local:
                raise ValueError("Duplicate or foreign current Map15 EC placement: " + str(map_id))
            local[entity_id] = {kind.removeprefix("Common."): source.formats.component(kind, payload)
                                for kind, payload in components}
        placements = placement.get("entities", [])
        if len(placements) != len(local) or {row["id"] for row in placements} != set(local):
            raise ValueError("Current MapInfoWrap and full EC placements differ: " + str(map_id))
        required_templates.update(int(row["entity"]) for row in placements)
        decoded[map_id] = (map_row, nav, placement, local)

    templates = source.templates(required_templates)
    if set(templates) != required_templates:
        raise ValueError("Current official entity template closure differs")
    code_inputs = source.checked_code()
    inputs = list(source.inputs.values())
    outputs, catalog = [], []
    totals = {"maps": len(maps), "regions": len(regions), "placements": 0,
              "placementComponents": 0, "templates": 0, "templateComponents": 0}
    for row in maps:
        map_id = int(row["ClassId"])
        _, nav, placement, components = decoded[map_id]
        placements = placement["entities"]
        if {int(item["entity"]) for item in placements} - set(templates):
            raise ValueError("Missing current official entity template on Map15 map " + str(map_id))
        map_regions = sorted((r for r in regions if r["ClassId"] == map_id), key=lambda r: r["Region"])
        entity_components = [{"id": int(entity_id), "components": components_as_array(values)}
                             for entity_id, values in sorted(components.items(), key=lambda item: int(item[0]))]
        payload = {"manifest": apk.version, "map": row, "regions": map_regions,
                   "regionData": {"id": map_id, "placement": placement}, "entityComponents": entity_components}
        rel = f"maps/{map_id}.json"
        target = output / rel
        output_hash = write_json(target, payload, previous_outputs)
        write_meta(target, "Map15/Group/" + rel)
        try:
            output_name = target.relative_to(ROOT).as_posix()
        except ValueError:
            output_name = target.as_posix()
        outputs.append({"path": output_name, "bytes": target.stat().st_size, "sha256": output_hash})
        totals["placements"] += len(placements)
        totals["placementComponents"] += sum(map(len, components.values()))
        catalog.append({"ClassId": map_id, "NextMapClassId": row["NextMapClassId"],
                        "MapGroundPath": row["MapGroundPath"], "MapBgmId": row["MapBgmId"],
                        "RegionCount": len(map_regions), "PlacementCount": len(placements),
                        "Resource": "Map15/Group/maps/" + str(map_id)})

    template_catalog = [{"entityClassId": int(key), "components": components_as_array(templates[key])}
                        for key in sorted(required_templates)]
    totals["templates"] = len(template_catalog)
    totals["templateComponents"] = sum(len(value["components"]) for value in template_catalog)
    totals["components"] = totals["placementComponents"] + totals["templateComponents"]
    if any(r["NextMapClassId"] not in all_map_ids and r["NextMapClassId"] != 0 for r in catalog):
        raise ValueError("Map15 transition points to an unknown official map")
    templates_path = output / "entity-templates.json"
    templates_hash = write_json(templates_path, {"manifest": apk.version, "templates": template_catalog}, previous_outputs)
    write_meta(templates_path, "Map15/Group/entity-templates.json")
    try:
        templates_name = templates_path.relative_to(ROOT).as_posix()
    except ValueError:
        templates_name = templates_path.as_posix()
    outputs.append({"path": templates_name, "bytes": templates_path.stat().st_size, "sha256": templates_hash})
    catalog_path = output / "group-catalog.json"
    catalog_hash = write_json(catalog_path, {"manifest": apk.version, "mapGroupId": 15,
        "maps": catalog, "counts": totals, "entityTemplatesResource": "Map15/Group/entity-templates"},
        previous_outputs)
    write_meta(catalog_path, "Map15/Group/group-catalog.json")
    try:
        catalog_name = catalog_path.relative_to(ROOT).as_posix()
    except ValueError:
        catalog_name = catalog_path.as_posix()
    outputs.append({"path": catalog_name, "bytes": catalog_path.stat().st_size, "sha256": catalog_hash})
    write_folder_meta(output.parent, "Map15")
    write_folder_meta(output, "Map15/Group")
    write_folder_meta(output / "maps", "Map15/Group/maps")
    result = {"format": 1, "manifest": apk.version, "apk_sha256": apk.source.apk_sha256,
              "mapGroupId": 15, "counts": totals,
              "operation": "Project current official Map15 tables, navigation, placements, EC components and recursively linked entity templates into the existing Unity Resources paths.",
              "inputs": inputs, "template_sources": source.template_sources,
              "official_code": code_inputs, "outputs": outputs,
              "tools": {path.relative_to(ROOT).as_posix(): digest(path.read_bytes()) for path in (
                  SCRIPT, ROOT / "scripts/prepare_mainline_map_definition.py",
                  ROOT / "scripts/official_apk.py", ROOT / "scripts/official_source.py",
                  ROOT / "scripts/official_bundle_reader.py", ROOT / "scripts/official_manifest.py",
                  ROOT / "scripts/official_map_codec.py",
                  ROOT / "scripts/official_ec_codec.py", ROOT / "scripts/official_tables.py")}}
    if receipt.exists():
        if previous_receipt_raw and digest(receipt.read_bytes()) != digest(previous_receipt_raw):
            raise ValueError("Map15 group receipt changed during generation")
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_bytes(encode(result))
    source.apk.archive.close()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=OUT)
    parser.add_argument("--receipt", type=Path, default=RECEIPT)
    args = parser.parse_args()
    result = build(args.output_root.resolve(), args.receipt.resolve())
    print("Packaged Map15:", result["counts"])
