"""Decode Map 11 gate UI prefabs and current gate rules through the shared native UI pipeline."""
from official_source import current_version
import hashlib
import json
import msgpack
from pathlib import Path
import re

from official_apk import Apk
from official_source import OfficialSource
from official_tables import Constructors
from official_unity_schema import ScriptSchemas
from map11_support_ui import Map11SupportUi, write_generated
from prepare_map16_story_source import decode_localization
from prepare_unity_map11_ui import extract_panels

ROOT = Path(__file__).resolve().parents[1]
VERSION = current_version()
GATE_ENTITY_IDS = (8620, 8622, 8623, 8626, 8628, 8629, 8634, 8635, 8638)
KEYS = (
    "RoadblockRankStageDialog",
    "RoadblockCombatRatingDialog",
    "RoadblockSubmitDialog",
    "RoadblockTeamPropStageDialog",
    "RoadblockTeamPropStageDialogItem",
    *(f"{i}_11_DialogIcon" for i in GATE_ENTITY_IDS),
    "TipInfo1",
    "RuleDialog",
)
BUNDLE = "defaultpackage_assets_prefabs_ui_roadblock.bundle"
OUTPUT = ROOT / "unity/Assets/Official/World/Map/11/UI/Mechanisms"
RECEIPT = ROOT / "assets/reference/official-map/map11-gate-ui-source-manifest.json"


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def encoded(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def bundle_for_key(key: str) -> str:
    if key.startswith("Roadblock"):
        return BUNDLE
    if key == "TipInfo1":
        return "defaultpackage_assets_prefabs_ui_common.bundle"
    if key == "RuleDialog":
        return "defaultpackage_assets_prefabs_ui_ruledialog.bundle"
    return "defaultpackage_assets_prefabs_ui_worldmap.bundle"


def extract_gate_rules(apk: Apk, constructors: Constructors) -> tuple[list[dict], dict]:
    regions_obj = apk.asset("config_luban_map", "/map_region.g.bytes")
    regions = constructors.table(regions_obj.read().m_Script.encode("utf-8", "surrogateescape"), "TbMapRegionInfo")
    regions_by_id = {
        (int(row["ClassId"]), int(row["Region"])): row
        for row in regions
        if int(row["ClassId"]) == 11
    }

    lvl_obj = apk.asset("config_luban", "/level_number.g.bytes")
    level_numbers = {
        int(row["Id"]): row
        for row in constructors.table(lvl_obj.read().m_Script.encode("utf-8", "surrogateescape"), "TbLevelNumber")
    }

    ext_obj = apk.asset("config_luban_map", "/entity_extend_parameter.g.bytes")
    ext_by_id = {
        int(row["EntityClassId"]): row
        for row in constructors.table(
            ext_obj.read().m_Script.encode("utf-8", "surrogateescape"), "TbEntityExtendParameterInfo"
        )
    }

    ec_doors = {}
    for suffix in ("/WorldDoor_part1.g.bytes", "/WorldDoor_part2.g.bytes"):
        raw_bytes = apk.asset("config_ec", suffix).read().m_Script.encode("utf-8", "surrogateescape")
        for entity in msgpack.unpackb(raw_bytes, raw=False, strict_map_key=False)[0]:
            if entity[1] in GATE_ENTITY_IDS:
                decoded = {}
                for name, raw in entity[2]:
                    if raw is None:
                        decoded[name] = None
                    else:
                        u = msgpack.Unpacker(raw=False, strict_map_key=False)
                        u.feed(raw)
                        decoded[name] = next(u)
                ec_doors[int(entity[1])] = decoded

    m11_def = json.loads((ROOT / "unity/Assets/Official/World/Map/11/map11.json").read_bytes())
    comps_by_id = {int(c["EntityId"]): json.loads(c["Json"]) for c in m11_def.get("EntityComponents", [])}

    records = []
    for entry in m11_def.get("Entities", []):
        cid = int(entry.get("EntityId", 0))
        if cid not in GATE_ENTITY_IDS:
            continue
        pid = int(entry["Id"])
        region_id = int(entry["Region"])
        region = regions_by_id[(11, region_id)]
        region_level = int(region["Level"])
        region_subrank = int(region["SubRank"])
        ec = ec_doors[cid]
        body_raw = ec["Common.GridTransformComponent"][0]
        base_cells = [[int(cell[0][0]), int(cell[0][1]), int(cell[1])] for cell in body_raw]
        override_raw = ec["Common.StageResultOverrideBodyGroundTypeComponent"][0][0][0]
        blocked_cells = [[int(cell[0][0]), int(cell[0][1]), int(cell[1])] for cell in override_raw]
        ext = ext_by_id[cid]
        lo_comp = comps_by_id.get(pid, {})

        record = {
            "placementId": pid,
            "entityClassId": cid,
            "region": region_id,
            "regionLevel": region_level,
            "regionSubRank": region_subrank,
            "grid": [int(v) for v in entry["Grid"]],
            "baseBodyCells": base_cells,
            "blockedBodyCells": blocked_cells,
        }
        if cid == 8620:
            lvl_cfg = lo_comp["LoStageConLevelComponent"]["LevelList"][0]
            record["gateKind"] = "Rank"
            record["targetLevel"] = int(lvl_cfg["Level"])
            record["targetSubRank"] = int(lvl_cfg["SubRank"])
        elif cid == 8622:
            factor = int(ec["Common.StageConCombatRatingComponent"][0])
            nums = level_numbers[factor]["Nums"]
            record["gateKind"] = "CombatRating"
            record["levelNumberId"] = factor
            record["targetCombatRating"] = int(nums[region_level])
        elif cid in (8623, 8626, 8634, 8635):
            prop_type, factor = ec["Common.StageConPropStandardComponent"]
            nums = level_numbers[int(factor)]["Nums"]
            record["gateKind"] = "PropStandard"
            record["propType"] = int(prop_type)
            record["levelNumberId"] = int(factor)
            record["propertyStandard"] = int(nums[region_level])
        elif cid in (8628, 8629, 8638):
            cost_items = [
                {"itemId": int(item["ItemId"]), "amount": int(item["Amount"])}
                for group in (ext.get("CostItems") or [])
                for item in (group.get("CostItems") or [])
            ]
            record["gateKind"] = "SubmitItem"
            record["costItems"] = cost_items
        records.append(record)

    provenance = {
        "levelNumber": apk.provenance(lvl_obj),
        "entityExtendParameter": apk.provenance(ext_obj),
        "mapRegion": apk.provenance(regions_obj),
    }
    return sorted(records, key=lambda r: r["placementId"]), provenance


def build() -> None:
    if OfficialSource().version != VERSION:
        raise ValueError("Gate UI extraction requires the selected current source")
    code_root = ROOT / ".tools/source-packages/current/official-code"
    schemas = ScriptSchemas(code_root=code_root)
    constructors = Constructors(code_root=code_root)
    with Apk(VERSION) as apk:
        exporter = Map11SupportUi(apk, schemas, OUTPUT / "Sprites", code_root=code_root)
        trees, source_manifest = {}, {"prefabs": {}, "resources": exporter.resources}
        for key in KEYS:
            bundle = bundle_for_key(key)
            data, _ = exporter.object_tree(key, bundle)
            nodes = data["nodes"]
            for node in nodes:
                node["children"] = []
            for node in nodes[1:]:
                nodes[node["parentIndex"]]["children"].append(node)
            trees[key] = nodes[0]
            source_manifest["prefabs"][key] = dict(data["source"], path=data["source_path"], bundle=bundle)

        panels, components, sprites, shaders = extract_panels(
            apk,
            schemas,
            trees,
            source_manifest,
            KEYS,
            trees,
            exporter.ui_schemas,
            exporter,
            raw=b"{}",
            output_root=OUTPUT,
            preserve_native_transforms=True,
            restore_component_image_colors=True,
        )

        # Extract custom Roadblock/UI scripts that extract_panels's shared allowlist omits
        from UnityPy.classes import PPtr
        EXTRA_SCRIPTS = {
            "RoadblockRankStageTouchUI",
            "RoadblockCombatRatingTouchUI",
            "RoadblockSubmitStageTouchUI",
            "RoadblockTeamPropStageTouchUI",
            "RoadblockTeamPropStageTouchUIItem",
            "RuleBtn",
            "MaintainGlobalScaleUI",
            "CountRedDotImage",
            "BgDialogElement",
            "TMPEffect",
        }
        existing_comp_keys = {(c["panel"], c["path"], c["type"]) for c in components}
        for key in KEYS:
            bundle = source_manifest["prefabs"][key]["bundle"]
            root_obj = next(o.deref() for p, o in apk.container(bundle) if p.endswith("/" + key + ".prefab"))
            obj_to_path = {}
            child_pairs = []

            def collect_tree(go_reader, path):
                gd = go_reader.read()
                obj_to_path[(go_reader.assets_file.name, go_reader.path_id)] = path
                tr = None
                for cp in gd.m_Components:
                    co = getattr(cp, "component", cp).deref()
                    obj_to_path[(co.assets_file.name, co.path_id)] = path
                    child_pairs.append((path, co))
                    if co.type.name in ("Transform", "RectTransform"):
                        tr = co.read()
                if tr and hasattr(tr, "m_Children"):
                    counts = {}
                    for ch in tr.m_Children:
                        ch_go = ch.deref().read().m_GameObject.deref()
                        name = ch_go.read().m_Name
                        counts[name] = counts.get(name, 0) + 1
                        suffix = "" if counts[name] == 1 else f" [{counts[name]}]"
                        collect_tree(ch_go, f"{path}/{name}{suffix}")

            collect_tree(root_obj, f"/{key}")

            def resolve_pptr(val, owner):
                if isinstance(val, dict):
                    if "m_FileID" in val and "m_PathID" in val:
                        pid = int(val["m_PathID"])
                        if not pid:
                            return None
                        target = PPtr(**val, assetsfile=owner.assets_file).deref()
                        return obj_to_path.get((target.assets_file.name, target.path_id))
                    return {k: resolve_pptr(v, owner) for k, v in val.items()}
                if isinstance(val, list):
                    return [resolve_pptr(v, owner) for v in val]
                return val

            for path, co in child_pairs:
                if co.type.name != "MonoBehaviour":
                    continue
                raw = co.read_typetree(check_read=False)
                sp = raw.get("m_Script", {})
                if not sp.get("m_PathID"):
                    continue
                sc = PPtr(**sp, assetsfile=co.assets_file).deref().read()
                cls = sc.m_ClassName
                if cls in EXTRA_SCRIPTS and (key, path, cls) not in existing_comp_keys:
                    fields = resolve_pptr(schemas.read(co), co)
                    components.append({
                        "panel": key,
                        "path": path,
                        "type": cls,
                        "fields": fields,
                        "source": apk.provenance(co),
                    })
                    existing_comp_keys.add((key, path, cls))

        # Extra sprites: map_11_stage_bg
        bg_objs = [o for o in apk.objects("image_ui_itemnotes") if o.type.name == "Sprite" and o.read().m_Name == "map_11_stage_bg"]
        if len(bg_objs) != 1:
            raise ValueError(f"Expected 1 map_11_stage_bg sprite, got {len(bg_objs)}")
        bg_rec = exporter.add_sprite(bg_objs[0])
        sprites[bg_rec["file"]] = bg_rec

        # Extra sprites: item_320, item_321, item_322 icons
        item_sprites = []
        icon_bundles = sorted(k for k in apk.index if k.startswith("defaultpackage_assets_image_itemicon_"))
        for iid in (320, 321, 322):
            target_name = f"item_{iid}"
            matches = [
                o.deref()
                for b in icon_bundles
                for p, o in apk.container(b)
                if p.rsplit("/", 1)[-1].rsplit(".", 1)[0].lower() == target_name and o.type.name == "Sprite"
            ]
            if len(matches) != 1:
                raise ValueError(f"Expected 1 {target_name} sprite, got {len(matches)}")
            rec = exporter.add_sprite(matches[0])
            sprites[rec["file"]] = rec
            item_sprites.append({"itemId": iid, "sprite": rec["file"]})
        i_rec = {"file": item_sprites[0]["sprite"]}

        # Translations
        wanted = set()
        for c in components:
            if c["type"] == "MultiLanguageText":
                k = c["fields"].get("myKey")
                if isinstance(k, str) and k and k != "{0}":
                    wanted.add(k)
        wanted.update({
            "ui_subrank_limit",
            "ui_roadblock_combat_rating_describe",
            "ui_roadblock_combat_rating_rank_suppression_describe",
            "ui_roadblock_stage_team_prop_describe",
            "ui_unlock_item",
            "ui_unlock",
            "ui_unlock_item_limit_tip",
            "ui_unlock_condition",
            "ui_unlock_condition_limit_tip",
            "ui_award_preview_text",
            "ui_daily_dungeon_difficulty_combat_rating_limit_text",
            "entity_func_rank",
        })
        for cid in GATE_ENTITY_IDS:
            for suf in ("group", "name", "desc", "funcdesc", "end_tip"):
                wanted.add(f"entity_{cid}_{suf}")
        subrank_cs = (code_root / "common-source/Common/SubRank.cs").read_text(encoding="utf-8")
        for line in subrank_cs.splitlines():
            m = re.match(r"^\s*([A-Za-z0-9_]+)\s*(?:=|,|$)", line)
            if m and m.group(1) not in ("namespace", "public", "enum", "SubRank"):
                wanted.add("SubRank." + m.group(1))
        proptype_cs = (code_root / "common-source/Common/PropType.cs").read_text(encoding="utf-8")
        for line in proptype_cs.splitlines():
            m = re.match(r"^\s*([A-Za-z0-9_]+)\s*=", line)
            if m:
                wanted.add("PropType." + m.group(1))
        npc_keys_path = ROOT / "unity/Assets/Game/Resources/Map12/Team/npc-assistance-texts.json"
        if npc_keys_path.is_file():
            npc_keys = json.loads(npc_keys_path.read_text(encoding="utf-8"))
            wanted.update(r["key"] for r in npc_keys.get("texts", []))

        texts, language_inputs = decode_localization(apk, wanted, set())
        for k in wanted:
            texts.setdefault(k, k)

        gates, gate_prov = extract_gate_rules(apk, constructors)

        # Write PNG sprite metas
        template = ROOT / "unity/Assets/Official/World/Map/14/UI/HandIn/Sprites/ImgBg_PopUps-20ee64ac9f.png.meta"
        if template.is_file():
            tmpl_raw = template.read_text(encoding="utf-8")
            for uri, sprite in sorted(sprites.items()):
                meta_path = ROOT / (uri[len("res://"):] + ".meta")
                if meta_path.exists():
                    continue
                guid = hashlib.md5(("zjcs-map11-gates:" + uri).encode()).hexdigest()
                raw = re.sub(r"(?m)^guid: .*", f"guid: {guid}", tmpl_raw)
                raw = re.sub(r"(?m)^  spritePixelsToUnits: .*", f"  spritePixelsToUnits: {sprite['ppu']:g}", raw)
                b = sprite.get("border", [0, 0, 0, 0])
                raw = re.sub(
                    r"(?m)^    spriteBorder: .*",
                    f"    spriteBorder: {{x: {b[0]:g}, y: {b[1]:g}, z: {b[2]:g}, w: {b[3]:g}}}",
                    raw,
                )
                meta_path.write_text(raw, encoding="utf-8", newline="\n")

        sprite_records = []
        for uri, metadata in sorted(sprites.items()):
            original = ROOT / uri[len("res://"):]
            raw = original.read_bytes()
            provenance = source_manifest["resources"][uri]
            if sha256(raw) != provenance["sha256"]:
                raise ValueError("Map11 gate UI sprite differs from its source manifest: " + uri)
            sprite_records.append({
                "uri": uri,
                "file": original.name,
                "unityAssetPath": original.relative_to(ROOT / "unity").as_posix(),
                "sha256": provenance["sha256"],
                "width": metadata["width"],
                "height": metadata["height"],
                "border": metadata.get("border", [0, 0, 0, 0]),
                "pivot": metadata.get("pivot", [0, 0]),
                "pixelsPerUnit": metadata.get("ppu", 100),
            })

        doc = {
            "manifest": VERSION,
            "mapClassId": 11,
            "prefabs": source_manifest["prefabs"],
            "panels": panels,
            "components": components,
            "sprites": sprite_records,
            "mapBackgroundSprite": bg_rec["file"],
            "item320Sprite": i_rec["file"],
            "itemSprites": item_sprites,
            "shaderPrograms": shaders,
            "texts": [{"key": k, "value": v} for k, v in sorted(texts.items())],
            "gates": gates,
        }
        doc_bytes = encoded(doc)
        known = {}
        target_json = OUTPUT / "map11-gate-ui.json"
        if RECEIPT.exists() and target_json.exists():
            old_receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
            if old_receipt.get("output", {}).get("sha256") == sha256(target_json.read_bytes()):
                known[target_json.resolve()] = old_receipt["output"]["sha256"]
                known[RECEIPT.resolve()] = sha256(RECEIPT.read_bytes())
        write_generated(target_json, doc_bytes, known)
        receipt_doc = {
            "format": 1,
            "manifest": VERSION,
            "output": {"path": target_json.relative_to(ROOT).as_posix(), "sha256": sha256(doc_bytes), "size": len(doc_bytes)},
            "prefabs": source_manifest["prefabs"],
            "tables": gate_prov,
            "resources": source_manifest["resources"],
            "language": language_inputs,
        }
        write_generated(RECEIPT, encoded(receipt_doc), known)
        print(f"Map11 gate UI extracted: {len(panels)} panels, {len(components)} components, {len(sprites)} sprites, {len(texts)} texts, {len(gates)} gate placements.")


if __name__ == "__main__":
    build()
