"""Decode Map 11 Lucky Wheel (6019) and Personality Stele (6560/6563/6564) UI prefabs and current configs."""
from official_source import current_version
import hashlib
import json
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
PREFAB_BUNDLES = {
    "WheelGachaPanel": "defaultpackage_assets_prefabs_ui_award.bundle",
    "StageEndTipUI": "defaultpackage_assets_prefabs_ui_worldmap.bundle",
    "6560_11_DialogIcon": "defaultpackage_assets_prefabs_ui_worldmap.bundle",
    "6563_11_DialogIcon": "defaultpackage_assets_prefabs_ui_worldmap.bundle",
    "6564_11_DialogIcon": "defaultpackage_assets_prefabs_ui_worldmap.bundle",
    "OptionStoryDialog": "defaultpackage_assets_prefabs_ui_storybook.bundle",
    "OptionStoryAwardHorizontalPreview": "defaultpackage_assets_prefabs_ui_storybook.bundle",
    "OptionStoryDialogItem": "defaultpackage_assets_prefabs_ui_storybook.bundle",
    "OptionStoryDialogHightLightItem": "defaultpackage_assets_prefabs_ui_storybook.bundle",
    "OptionStoryDialogRecordItem": "defaultpackage_assets_prefabs_ui_storybook.bundle",
    "OptionStoryDialogRecordNormalItem": "defaultpackage_assets_prefabs_ui_storybook.bundle",
}
KEYS = tuple(PREFAB_BUNDLES.keys())
WHEEL_IDS = (11, 12)
WHEEL_PLACEMENTS = {801: 11, 5901: 12}
STELE_PLACEMENTS = (
    {"placementId": 3802, "entityClassId": 6560, "storyKey": 221, "rewardRuleIds": [1840, 1841]},
    {"placementId": 6602, "entityClassId": 6560, "storyKey": 276, "rewardRuleIds": [1840, 1841]},
    {"placementId": 4003, "entityClassId": 6563, "storyKey": 201, "rewardRuleIds": [1840, 1844]},
    {"placementId": 5104, "entityClassId": 6564, "storyKey": 211, "rewardRuleIds": [1840, 1845]},
)
STELE_SPRITES = ("ImgStele1", "ImgStele4", "ImgStele5")
NEEDED_ITEM_IDS = (1, 2, 4, 57, 100, 101, 102, 110, 112, 115, 301, 302, 303, 304, 311, 320, 742, 41400)
MONEY_SPRITE_NAMES = {1: "Money_1", 2: "Money_2", 4: "Money_4", 57: "Money_57_Tili"}
QUALITY_SPRITE_NAMES = (
    "ImgQuality_White",
    "ImgQuality_Bule",
    "ImgQuality_Purple",
    "ImgQuality_Orange",
    "ImgQuality_Gold",
    "ImgQuality_Red",
    "ImgQuality_Multicolour",
)
OUTPUT = ROOT / "unity/Assets/Official/World/Map/11/UI/Mechanisms"
RECEIPT = ROOT / "assets/reference/official-map/map11-wheel-stele-ui-source-manifest.json"


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def encoded(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def find_luban_table(apk: Apk, constructors: Constructors, suffix: str, table_name: str):
    for b in sorted(apk.index):
        if not b.startswith("defaultpackage_assets_config_luban"):
            continue
        for p, o in apk.container(b):
            if p.endswith(suffix):
                obj = o.deref()
                raw = obj.read().m_Script.encode("utf-8", "surrogateescape")
                return constructors.table(raw, table_name), apk.provenance(obj)
    raise FileNotFoundError(f"Luban table {table_name} ({suffix}) not found in {VERSION}")


def find_item_sprite_reader(apk: Apk, item_id: int):
    target = MONEY_SPRITE_NAMES.get(item_id, f"item_{item_id}").lower()
    if item_id in MONEY_SPRITE_NAMES:
        bundles = ("defaultpackage_assets_image_itemicon_money.bundle",)
    else:
        bundles = sorted(k for k in apk.index if k.startswith("defaultpackage_assets_image_itemicon_"))
    for b in bundles:
        for p, o in apk.container(b):
            base = p.rsplit("/", 1)[-1].rsplit(".", 1)[0].lower()
            if base == target and o.type.name == "Sprite":
                return o.deref()
    raise FileNotFoundError(f"Item sprite for itemId={item_id} ({target}) not found")


def find_sprite_in_bundle(apk: Apk, bundle: str, sprite_name: str):
    for _, o in apk.container(bundle):
        if o.type.name == "Sprite":
            d = o.deref()
            if d.read().m_Name == sprite_name:
                return d
    raise FileNotFoundError(f"Sprite {sprite_name} not found in {bundle}")


def build() -> None:
    if OfficialSource().version != VERSION:
        raise ValueError("Wheel/Stele UI extraction requires the selected current source")
    code_root = ROOT / ".tools/source-packages/current/official-code"
    schemas = ScriptSchemas(code_root=code_root)
    constructors = Constructors(code_root=code_root)

    with Apk(VERSION) as apk:
        exporter = Map11SupportUi(apk, schemas, OUTPUT / "Sprites", code_root=code_root)
        trees, source_manifest = {}, {"prefabs": {}, "resources": exporter.resources}
        for key in KEYS:
            bundle = PREFAB_BUNDLES[key]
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

        # Extract extra component bindings safely (without failing on generic [Inject] types).
        from UnityPy.classes import PPtr
        EXTRA_SCRIPTS = {
            "WheelGachaPanel",
            "SpinWheel",
            "ItemIconGacha",
            "ItemIcon",
            "PlayerCostMoneyContent",
            "UIToggle",
            "OptionStoryDialog",
            "OptionSlot",
            "OptionStoryDialogItem",
            "OptionStoryDialogItemRecordStyle",
            "OptionStoryDialogItemRecordNormalStyle",
            "OptionStoryDialogItemHightLightStyle",
            "OptionStoryAwardLoopPreview",
            "PanelTitle",
            "TMPEffect",
            "SlicedFilledImage",
            "Slider",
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
                        suffix = "" if counts[name] == 1 else f" ({counts[name] - 1})"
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
                    try:
                        fields = resolve_pptr(schemas.read(co), co)
                    except Exception:
                        fields = {}
                    components.append({
                        "panel": key,
                        "path": path,
                        "type": cls,
                        "fields": fields,
                        "source": apk.provenance(co),
                    })
                    existing_comp_keys.add((key, path, cls))

        # Extra sprites: item icons, wheel quality frames, stele story artwork
        item_sprite_map = {}
        for iid in NEEDED_ITEM_IDS:
            sp_obj = find_item_sprite_reader(apk, iid)
            rec = exporter.add_sprite(sp_obj)
            sprites[rec["file"]] = rec
            item_sprite_map[str(iid)] = Path(rec["file"]).name

        quality_sprite_files = []
        for qname in QUALITY_SPRITE_NAMES:
            sp_obj = find_sprite_in_bundle(apk, "defaultpackage_assets_image_ui_wheel.bundle", qname)
            rec = exporter.add_sprite(sp_obj)
            sprites[rec["file"]] = rec
            quality_sprite_files.append(Path(rec["file"]).name)

        stele_artwork_map = {}
        for sname in STELE_SPRITES:
            sp_obj = find_sprite_in_bundle(apk, "defaultpackage_assets_image_ui_storybook.bundle", sname)
            rec = exporter.add_sprite(sp_obj)
            sprites[rec["file"]] = rec
            stele_artwork_map[f"UI/StoryBook/{sname}"] = Path(rec["file"]).name

        # Config data: wheels, reward_rules, level_numbers, items, story_book, story_option_dialog
        wr_rows, wr_prov = find_luban_table(apk, constructors, "/wheel_reward.g.bytes", "TbWheelRewardInfo")
        rr_rows, rr_prov = find_luban_table(apk, constructors, "/reward_rule.g.bytes", "TbRewardRuleInfo")
        ln_rows, ln_prov = find_luban_table(apk, constructors, "/level_number.g.bytes", "TbLevelNumber")
        it_rows, it_prov = find_luban_table(apk, constructors, "/item.g.bytes", "TbItemInfo")
        sb_rows, sb_prov = find_luban_table(apk, constructors, "/story_book.g.bytes", "TbStoryBookInfo")
        so_rows, so_prov = find_luban_table(apk, constructors, "/story_option_dialog.g.bytes", "TbStoryOptionInfo")

        wr_by_id = {int(r["WheelId"]): r for r in wr_rows}
        rr_by_id = {int(r["Id"]): r for r in rr_rows}
        ln_by_id = {int(r["Id"]): r for r in ln_rows}
        it_by_id = {int(r["ClassId"]): r for r in it_rows}
        sb_by_id = {int(r["Id"]): r for r in sb_rows}
        so_by_id = {int(r["Id"]): r for r in so_rows}

        wheels_doc = []
        for pid, wid in sorted(WHEEL_PLACEMENTS.items()):
            w = wr_by_id[wid]
            consume_items = w.get("ConsumeItems") or {}
            consume_id, consume_cnt = next(iter(consume_items.items())) if consume_items else (0, 0)
            slots = []
            for idx, rrid in enumerate(w["RewardRuleIds"]):
                rr = rr_by_id[int(rrid)]
                iid = int(rr["IdList"][0])
                cnt = int(rr["CountList"][0])
                weight = int((rr.get("WeightList") or [1000])[0])
                quality = int(it_by_id[iid].get("Quality", 1))
                slots.append({
                    "index": idx,
                    "rewardRuleId": int(rrid),
                    "itemId": iid,
                    "count": cnt,
                    "quality": quality,
                    "weight": weight,
                })
            wheels_doc.append({
                "placementId": pid,
                "wheelId": wid,
                "firstRewardIndexs": [int(x) for x in (w.get("FirstRewardIndexs") or [])],
                "consumeItemId": int(consume_id),
                "consumeCount": int(consume_cnt),
                "slots": slots,
            })

        # Traverse StoryBook trees
        wanted = set()
        for c in components:
            if c["type"] in ("MultiLanguageText", "PanelTitle"):
                k = c["fields"].get("myKey")
                if isinstance(k, str) and k and k != "{0}":
                    wanted.add(k)
        wanted.update({
            "ui_no_consume_gacha",
            "ui_wheel_gacha",
            "ui_award_use_out",
            "ui_wheel_skip_animation",
            "ui_running_gacha",
            "ui_running_gacha_rule",
            "ui_big_spin_wheel",
            "ui_skill_gacha_once",
            "option_stroy_record_title",
            "common_format_args1",
            "entity_6019_end_tip",
            "WORLD_WHEEL_GACHA_CONSUME_ITEM_NO_ENOUGH",
        })
        for cid in (6019, 6560, 6563, 6564):
            for suf in ("group", "name", "desc", "funcdesc", "end_tip"):
                wanted.add(f"entity_{cid}_{suf}")
        for iid in NEEDED_ITEM_IDS:
            wanted.add(f"item_{iid}_name")

        story_nodes = []
        visited_story = set()
        queue = [s["storyKey"] for s in STELE_PLACEMENTS]
        while queue:
            sid = queue.pop(0)
            if sid in visited_story:
                continue
            visited_story.add(sid)
            sb = sb_by_id[sid]
            title_key = f"story_book_{sid}_title"
            content_key = f"story_book_{sid}_content"
            option_title_key = f"story_book_{sid}_option_title"
            wanted.update([title_key, content_key, option_title_key])

            opts = []
            for oid, ot, op in zip(sb.get("OptionIds") or [], sb.get("OptionResultTypes") or [], sb.get("OptionParams") or []):
                oid = int(oid)
                ot = int(ot)
                op = int(op)
                so = so_by_id[oid]
                sname = so["StoryName"]
                text_key = f"story_{sname}_{oid}_option"
                wanted.add(text_key)
                opts.append({
                    "optionId": oid,
                    "storyName": sname,
                    "textKey": text_key,
                    "resultType": ot,
                    "param": op,
                })
                if ot == 0 and op > 0 and op not in visited_story:
                    queue.append(op)

            img_path = sb.get("ImagePath") or ""
            story_nodes.append({
                "id": sid,
                "nodeType": int(sb["StoryNodeType"]),
                "nodeParam": int(sb["StoryNodeParam"]),
                "imagePath": img_path,
                "imageSprite": stele_artwork_map.get(img_path, ""),
                "titleKey": title_key,
                "contentKey": content_key,
                "optionTitleKey": option_title_key,
                "options": opts,
            })
        story_nodes.sort(key=lambda r: r["id"])

        steles_doc = []
        for s in STELE_PLACEMENTS:
            rewards = []
            for rrid in s["rewardRuleIds"]:
                rr = rr_by_id[rrid]
                iid = int(rr["IdList"][0])
                cnt = float(rr["CountList"][0])
                sr_ids = rr.get("SubRankCountId") or []
                sr_id = int(sr_ids[0]) if sr_ids else 0
                rewards.append({
                    "rewardRuleId": rrid,
                    "itemId": iid,
                    "baseCount": cnt,
                    "subRankCountId": sr_id,
                    "quality": int(it_by_id[iid].get("Quality", 1)),
                })
            steles_doc.append({
                "placementId": s["placementId"],
                "entityClassId": s["entityClassId"],
                "storyKey": s["storyKey"],
                "rewards": rewards,
            })

        subrank_scales = [float(x) for x in ln_by_id[6]["Nums"]]

        texts, language_inputs = decode_localization(apk, wanted, set())
        for k in wanted:
            texts.setdefault(k, k)

        # Write PNG .meta ONLY if not already existing (preserves gate sprite GUIDs!)
        template = ROOT / "unity/Assets/Official/World/Map/14/UI/HandIn/Sprites/ImgBg_PopUps-20ee64ac9f.png.meta"
        if template.is_file():
            tmpl_raw = template.read_text(encoding="utf-8")
            for uri, sprite in sorted(sprites.items()):
                meta_path = ROOT / (uri[len("res://"):] + ".meta")
                if meta_path.exists():
                    continue
                guid = hashlib.md5(("zjcs-map11-wheel-steles:" + uri).encode()).hexdigest()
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
                raise ValueError("Map11 wheel/stele UI sprite differs from its source manifest: " + uri)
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
            "itemSprites": [{"itemId": int(k), "file": v} for k, v in sorted(item_sprite_map.items(), key=lambda kv: int(kv[0]))],
            "qualitySprites": quality_sprite_files,
            "steleSprites": [{"imagePath": k, "file": v} for k, v in sorted(stele_artwork_map.items())],
            "shaderPrograms": shaders,
            "texts": [{"key": k, "value": v} for k, v in sorted(texts.items())],
            "wheels": wheels_doc,
            "storyNodes": story_nodes,
            "steles": steles_doc,
            "subRankScales": subrank_scales,
        }
        doc_bytes = encoded(doc)
        known = {}
        target_json = OUTPUT / "map11-wheel-stele-ui.json"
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
            "tables": {
                "wheelReward": wr_prov,
                "rewardRule": rr_prov,
                "levelNumber": ln_prov,
                "item": it_prov,
                "storyBook": sb_prov,
                "storyOption": so_prov,
            },
            "resources": source_manifest["resources"],
            "language": language_inputs,
        }
        write_generated(RECEIPT, encoded(receipt_doc), known)
        print(
            f"Map11 wheel/stele UI extracted: {len(panels)} panels, {len(components)} components, "
            f"{len(sprites)} sprites, {len(texts)} texts, {len(wheels_doc)} wheels, "
            f"{len(story_nodes)} story nodes, {len(steles_doc)} steles."
        )


if __name__ == "__main__":
    build()
