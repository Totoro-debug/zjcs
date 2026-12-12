"""Stage current island graphs and portrait assets with independently verified source evidence."""
from __future__ import annotations
from official_source import current_version

from io import BytesIO
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import shutil

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

DOTNET_DIR = Path(r"D:\Tool\Unity\Editor\Data\NetCoreRuntime")
if DOTNET_DIR.is_dir():
    os.environ["PATH"] = str(DOTNET_DIR) + os.pathsep + os.environ.get("PATH", "")

import official_apk
import official_unity_schema
from official_manifest import read_asset_manifest
from official_tables import Constructors
from prepare_map11_stories_current import (
    DIALOG_TYPE_NAMES,
    normalize_graph_to_legacy_dict,
    read_luban_tables,
    write_sprite_meta,
)
from prepare_map16_story_source import decode_localization
from prepare_unity_map10_dialog_assets import extract_portrait
from prepare_unity_map11_runtime_data import build_story_node


MANIFEST_VERSION = current_version()
CODE_ROOT = ROOT / ".tools/source-packages/current/official-code"
STORIES_JSON = ROOT / "unity/Assets/Official/World/Map/10/Resources/Map10/stories.json"
DIALOGUE_DIR = ROOT / "unity/Assets/Official/World/Map/10/Resources/Map10/Dialogue"
PORTRAITS_JSON = ROOT / "unity/Assets/Official/World/Map/10/Resources/Map10/dialogue-portraits.json"

PRE_ISLAND_STORIES = {
    "FirstStory",
    "RepaireFurniture2",
    "InitialWeapon",
    "FirstWearEquip",
    "FirstEquipSkill",
    "FirstEnterMap",
}
SHARED_STORIES = ("FangjianbeiActive",)


def build_stories_json(
    apk: official_apk.Apk,
    schemas: official_unity_schema.ScriptSchemas,
    tables: dict[str, list[dict]],
    manifest_rows: list[dict],
) -> dict:
    existing = json.loads(STORIES_JSON.read_text(encoding="utf-8"))

    map10_story_paths = {
        r["path"]
        for r in manifest_rows
        if "Assets/ScriptableConfig/Story/Map10Story/" in r["path"]
    }
    all_map10_names = sorted(
        {p.rsplit("/", 1)[-1].removesuffix(".asset") for p in map10_story_paths}
        - PRE_ISLAND_STORIES
    )
    shared_set = set(SHARED_STORIES)

    bundles_to_load = {
        r["bundle"]
        for r in manifest_rows
        if "Assets/ScriptableConfig/Story/Map10Story/" in r["path"]
        or any(r["path"].endswith(f"/{n}.asset") for n in shared_set)
    }
    for b in sorted(bundles_to_load):
        apk.load(b)
    by_fp = {
        (o.assets_file, o.path_id): o
        for o in apk.env.objects
        if o.type.name == "MonoBehaviour"
    }

    tb_story_by_name = {r["StoryName"]: r for r in tables["TbStoryInfo"]}
    tb_dlg_by_story_group: dict[str, dict[int, list[dict]]] = {}
    for row in tables["TbDialogInfo"]:
        tb_dlg_by_story_group.setdefault(row["StoryName"], {}).setdefault(
            int(row["Id"]), []
        ).append(row)
    for groups in tb_dlg_by_story_group.values():
        for rows in groups.values():
            rows.sort(key=lambda r: int(r["Order"]))
    tb_role_by_id = {int(r["RoleId"]): r for r in tables["TbDialogRoleInfo"]}
    tb_fixed_by_id = {int(r["Id"]): r for r in tables["TbFixedRewardInfo"]}
    tb_cond_by_id = {int(r["ClassId"]): r for r in tables["TbConditionInfo"]}

    story_graphs_raw = {}
    for obj in apk.env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            d = schemas.read(obj)
        except Exception:
            continue
        if not isinstance(d, dict) or "m_Name" not in d or "nodes" not in d:
            continue
        name = d["m_Name"]
        prov = apk.provenance(obj).get("bundle", "").lower()
        if (name in all_map10_names and "map10story" in prov) or (
            name in shared_set and "map10story" not in prov and "subgraph" not in prov
        ):
            story_graphs_raw[name] = normalize_graph_to_legacy_dict(obj, schemas, by_fp)

    assert len(story_graphs_raw) == 34, (
        f"Expected 34 Map10 stories (33 island + FangjianbeiActive), got {len(story_graphs_raw)}: "
        f"missing={sorted(set(all_map10_names) | shared_set - set(story_graphs_raw))}"
    )

    valid_story_keys = set(story_graphs_raw)
    loc_keys = set()
    req_keys = set()
    for sname in sorted(valid_story_keys):
        for gid, rows in tb_dlg_by_story_group.get(sname, {}).items():
            for r in rows:
                lk = f"dialog_{sname}_{r['Id']}_{r['Order']}"
                loc_keys.add(lk)
                req_keys.add(lk)
    opts_rows = [
        o
        for o in tables["TbStoryOptionInfo"]
        if (o.get("StoryName") or "") in valid_story_keys
    ]
    for o in opts_rows:
        ok = f"story_{o['StoryName']}_{o['Id']}_option"
        loc_keys.add(ok)
        req_keys.add(ok)
        mt = (o.get("MinorText") or "").strip()
        if mt:
            loc_keys.add(mt)
    role_ids = {int(r['RoleId']) for r in existing['dialogRoles']}
    role_ids.update(int(r['RoleId']) for name in valid_story_keys
        for rows in tb_dlg_by_story_group.get(name, {}).values() for r in rows if r['RoleId'] > 0)
    role_keys = {f'dialog_role_{rid}_name' for rid in role_ids if rid > 0}
    localized, _ = decode_localization(apk, loc_keys | role_keys, req_keys | role_keys)

    playable_scenes = {
        p["AssetGuid"]: {"duration": p["Duration"]}
        for p in existing.get("playables", [])
    }
    option_keys = set()
    roles_used = set()
    fixed_ids_used = set()

    def convert_graph(key: str, graph: dict) -> dict:
        nodes_out = []
        entry_id = 0
        dialogue_ids = []
        seen_dlgs = set()
        for nid_str, nd in sorted(
            graph["nodes"].items(), key=lambda item: int(item[0])
        ):
            t = nd["_type"]
            if t == "StartStoryNode":
                entry_id = int(nid_str)
            dgid = (
                nd.get("DialogGroupId")
                if "DialogGroupId" in nd
                else nd.get("DialogId")
            )
            if (
                dgid is not None
                and int(dgid) >= 0
                and t in ("DialogNode", "OptionDialogNode", "DialogItemNode")
            ):
                dgid_int = int(dgid)
                if dgid_int not in seen_dlgs:
                    seen_dlgs.add(dgid_int)
                    dialogue_ids.append(dgid_int)
            if nd.get("AwardId"):
                fixed_ids_used.add(int(nd["AwardId"]))
            if nd.get("FixedRewardId"):
                fixed_ids_used.add(int(nd["FixedRewardId"]))
            nodes_out.append(
                build_story_node(
                    key, int(nid_str), nd, playable_scenes, option_keys
                )
            )
        dlg_groups = []
        story_dlgs = tb_dlg_by_story_group.get(key, {})
        for gid in dialogue_ids:
            rows = story_dlgs.get(gid)
            if not rows:
                # Preserve official missing dialogue rows (e.g. ChickChat2 node 27) without inventing text.
                continue
            lines_out = []
            for idx, info in enumerate(rows):
                rid = int(info.get("RoleId") or 0)
                if rid:
                    roles_used.add(rid)
                lk = f"dialog_{key}_{info['Id']}_{info['Order']}"
                dtype_val = int(info.get("DialogType") or 0)
                lines_out.append(
                    {
                        "Order": int(info.get("Order") or idx),
                        "DialogType": DIALOG_TYPE_NAMES.get(
                            dtype_val, str(dtype_val)
                        ),
                        "Text": localized.get(lk, ""),
                        "VoiceEventKey": str(info.get("VoiceEventKey") or ""),
                        "RoleId": rid,
                        "RoleFaceType": str(info.get("RoleFaceType") or ""),
                        "PlayablePath": str(info.get("PlayablePath") or ""),
                    }
                )
            dlg_groups.append({"Id": gid, "Lines": lines_out})

        info_row = tb_story_by_name.get(key, {})
        max_count = int(info_row.get("MaxCount", -1)) if info_row else -1
        return {
            "key": key,
            "maxCount": max_count,
            "order": int(info_row.get("Order", 0)) if info_row else 0,
            "autoRunOnMeetCondition": bool(
                info_row.get("AutoRunOnMeetCondition", False)
            )
            if info_row
            else False,
            "entryNodeId": entry_id,
            "graphJson": json.dumps(
                graph, ensure_ascii=False, separators=(",", ":")
            ),
            "nodes": nodes_out,
            "dialogueGroups": dlg_groups,
        }

    source_order = {row['StoryName']: index for index, row in enumerate(tables['TbStoryInfo'])}
    stories_out = [convert_graph(key, story_graphs_raw[key])
        for key in sorted(story_graphs_raw, key=lambda key: source_order[key])]

    existing_roles = {}
    for rid in sorted(roles_used | role_ids):
        rrow = tb_role_by_id.get(rid)
        if not rrow:
            raise KeyError(f"Missing TbDialogRoleInfo for RoleId {rid}")
        existing_roles[rid] = {
            "RoleId": rid,
            "EntityClassId": int(rrow.get("EntityClassId") or 0),
            "RoleName": localized[f'dialog_role_{rid}_name'],
            "PortraitPath": str(rrow.get("PortraitPath") or ""),
        }

    opts_out_map = {}
    for opt in opts_rows:
        sname = opt["StoryName"]
        oid = int(opt["Id"])
        mt = (opt.get("MinorText") or "").strip()
        opts_out_map[(sname, oid)] = {
            "StoryName": sname,
            "Id": oid,
            "Text": localized[f"story_{sname}_{oid}_option"],
            "Icon": str(opt.get("Icon") or ""),
            "BlackIcon": str(opt.get("BlackIcon") or ""),
            "MinorText": localized.get(mt, mt) if mt else "",
            "ConditionType": str(opt.get("ConditionType") or ""),
            "ConditionParams": str(opt.get("ConditionParams") or ""),
        }
    opts_out = sorted(
        opts_out_map.values(), key=lambda x: (x["StoryName"], x["Id"])
    )

    fixed_out_map = {}
    for fid in sorted(fixed_ids_used):
        frow = tb_fixed_by_id[fid]
        items = [
            {"ItemId": int(k), "Count": int(v)}
            for k, v in (frow.get("Reward") or {}).items()
        ]
        fixed_out_map[fid] = {
            "Id": fid,
            "CanGetTimes": int(frow.get("CanGetTimes") or 1),
            "Items": items,
        }

    map_logic_tags = [
        {
            "Tag": str(trow["Tag"]),
            "MapClass": 10,
            "LogicId": int(trow["LogicId"]),
            "EntityClass": int(trow["EntityClass"]),
            "IsRecordBlackbroad": bool(trow.get("IsRecordBlackbroad", False)),
        }
        for trow in tables["TbMapLogicEntityTagInfo"]
        if int(trow.get("MapClass") or 0) == 10
    ]
    map_logic_tags.sort(key=lambda x: x["LogicId"])

    talk_tag_keys = {
        (f"entity_{row['EntityClass']}_name", row["Tag"])
        for row in map_logic_tags
    }
    talk_tag_keys.add(("entity_6001_name", ""))
    map_talk_entries = [
        row
        for row in tables["TbMapTalkInfo"]
        if (row.get("EntityId"), row.get("Tag") or "") in talk_tag_keys
    ]
    for row in map_talk_entries:
        if row.get("TalkId") is None:
            row["TalkId"] = ""
        if row.get("Tag") is None:
            row["Tag"] = ""

    talk_cond_ids = {
        int(cid)
        for row in map_talk_entries
        for cid in (row.get("Condition") or {}).get("Ids") or []
    }
    map_talk_conditions = [
        tb_cond_by_id[cid] for cid in sorted(talk_cond_ids) if cid in tb_cond_by_id
    ]

    existing["manifest"] = MANIFEST_VERSION
    existing["sourceSha256"] = hashlib.sha256((ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json').read_bytes()).hexdigest()
    existing["stories"] = stories_out
    existing["subgraphs"] = []
    existing["dialogRoles"] = sorted(
        existing_roles.values(), key=lambda x: x["RoleId"]
    )
    existing["mapLogicTags"] = map_logic_tags
    existing["mapTalkEntries"] = map_talk_entries
    existing["mapTalkConditions"] = map_talk_conditions
    existing["storyOptions"] = opts_out
    existing["fixedRewards"] = [
        fixed_out_map[k] for k in sorted(fixed_out_map)
    ]
    existing["playerConditions"] = []
    STORIES_JSON.write_bytes(
        (json.dumps(existing, ensure_ascii=False, indent=2) + "\n").encode(
            "utf-8"
        )
    )
    print(
        f"Wrote Map10 stories.json: {len(stories_out)} stories, "
        f"{len(existing['fixedRewards'])} fixedRewards, "
        f"{len(map_talk_entries)} mapTalkEntries"
    )
    return existing


def append_missing_portraits(
    apk: official_apk.Apk,
    schemas: official_unity_schema.ScriptSchemas,
    manifest_rows: list[dict],
) -> None:
    portraits_data = json.loads(PORTRAITS_JSON.read_text(encoding="utf-8"))
    by_guid = {r["guid"].lower(): r for r in manifest_rows if r.get("guid")}

    proofs = {}
    def resolve_new_sprite(asset_guid: str, output_name: str):
        route = by_guid[asset_guid.lower()]
        bundle_name = route["bundle"]
        apk.load(bundle_name)
        (obj,) = [
            pointer.deref()
            for p, pointer in apk.container(bundle_name)
            if p.lower() == route["path"].lower()
            and pointer.type.name == "Sprite"
        ]
        val = obj.read()
        atlas = val.m_SpriteAtlas.deref() if val.m_SpriteAtlas.path_id else None
        packed = (
            dict(atlas.read().m_RenderDataMap)[val.m_RenderDataKey]
            if atlas
            else val.m_RD
        )
        img = val.image.convert("RGBA")
        w, h = int(val.m_Rect.width), int(val.m_Rect.height)
        ox, oy = round(packed.textureRectOffset.x), round(
            packed.textureRectOffset.y
        )
        if img.size != (w, h):
            padded = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            padded.alpha_composite(img, (ox, oy))
            img = padded
        png_path = DIALOGUE_DIR / f"{output_name}.png"
        identical = False
        if png_path.exists():
            with Image.open(png_path) as previous:
                identical = previous.mode == 'RGBA' and previous.size == img.size and previous.tobytes() == img.tobytes()
        if not identical:
            buf = BytesIO(); img.save(buf, format="PNG", optimize=False, compress_level=9)
            png_path.write_bytes(buf.getvalue())
        if not Path(str(png_path) + '.meta').exists():
            write_sprite_meta(
                png_path,
                [float(val.m_Pivot.x), float(val.m_Pivot.y)],
                float(val.m_PixelsToUnits),
            )
        sprite_meta = Path(str(png_path) + '.meta')
        sprite_meta.write_bytes(sprite_meta.read_bytes().replace(b'\r\n', b'\n'))
        info = {
            "resource": "Map10/Dialogue/" + output_name,
            "width": w,
            "height": h,
        }
        proof = {"assetGuid": asset_guid, "source": apk.provenance(obj),
            "raw_sha256": hashlib.sha256(obj.get_raw_data()).hexdigest(),
            "pixels_sha256": hashlib.sha256(img.tobytes()).hexdigest()}
        proofs[output_name] = proof
        return info, proof

    needed_8402 = {
        "adorkable",
        "angry",
        "doubt",
        "expectation",
        "happy",
        "pout",
        "shock",
        "worry",
    }
    portrait_proofs = {}
    for portrait in portraits_data['portraits']:
        class_id = int(portrait['portraitPath'].rsplit('_', 1)[1])
        expressions = {row['type'] for row in portrait['face']['expressions']}
        if class_id == 8402: expressions |= needed_8402
        layout, proof, _ = extract_portrait(apk, schemas, class_id, expressions, {}, resolve_new_sprite)
        portrait.clear(); portrait.update(layout)
        portrait_proofs[str(class_id)] = proof

    portraits_data["manifest"] = MANIFEST_VERSION
    portraits_data["portraits"].sort(key=lambda x: x["portraitPath"])
    PORTRAITS_JSON.write_text(
        json.dumps(portraits_data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return dict(portraits=portrait_proofs, sprites=proofs)


def main(work: Path) -> None:
    global STORIES_JSON, DIALOGUE_DIR, PORTRAITS_JSON
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    stage = work / 'map10-story-catalog'
    stage.mkdir(exist_ok=True)
    base = ROOT / 'unity/Assets/Official/World/Map/10/Resources/Map10'
    before = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [base / 'stories.json', base / 'dialogue-portraits.json', *(base / 'Dialogue').glob('*')] if p.is_file()}
    shutil.copytree(base / 'Dialogue', stage / 'Dialogue', dirs_exist_ok=True)
    for name in ('stories.json', 'dialogue-portraits.json'): shutil.copy2(base / name, stage / name)
    STORIES_JSON, PORTRAITS_JSON, DIALOGUE_DIR = stage / 'stories.json', stage / 'dialogue-portraits.json', stage / 'Dialogue'
    with official_apk.Apk(MANIFEST_VERSION) as apk:
        schemas = official_unity_schema.ScriptSchemas(code_root=CODE_ROOT)
        ctor = Constructors(CODE_ROOT)
        manifest_rows = read_asset_manifest(
            apk.source.manifest_bytes("DefaultPackage", apk.archive)
        )
        tables = read_luban_tables(apk, ctor)

        stories_payload = build_stories_json(apk, schemas, tables, manifest_rows)
        native_sound = ROOT / 'unity/Assets/Official/World/Map/10/Resources/Map10/Audio/native-sound.json'
        sound = json.loads(native_sound.read_bytes())
        voices = {line['VoiceEventKey'] for story in stories_payload['stories']
            for group in story['dialogueGroups'] for line in group['Lines'] if line['VoiceEventKey']}
        if sound['manifest'] != apk.version or any(key not in json.dumps(sound) for key in voices):
            raise ValueError('Stage the complete original native Wwise voice catalog before updating stories')
        portraits = append_missing_portraits(apk, schemas, manifest_rows)
        source = ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json'
        source_proof = ROOT / 'assets/reference/official-map/current-map10-story-source-manifest.json'
        proof = json.loads(source_proof.read_bytes())
        if proof['manifest'] != apk.version or hashlib.sha256(source.read_bytes()).hexdigest() != proof['output']['sha256']:
            raise ValueError('The independently extracted complete island source differs')
        original = json.loads(source.read_bytes())
        for story in stories_payload['stories']:
            if story['key'] == 'FangjianbeiActive': continue
            editor = {'position', 'Mono', 'IsMonoShow'}
            projected = {key: {k: v for k, v in row.items() if k not in editor}
                for key, row in json.loads(story['graphJson'])['nodes'].items()}
            if projected != original['graphs'][story['key']]['nodes']:
                raise ValueError('Current runtime graph differs from independently recovered source: ' + story['key'])
        digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        inputs = [source, source_proof, native_sound, Path(__file__),
            ROOT / 'scripts/prepare_unity_map10_dialog_assets.py', ROOT / 'scripts/prepare_map11_stories_current.py',
            ROOT / 'scripts/prepare_unity_map11_runtime_data.py']
        outputs = {base.relative_to(ROOT).joinpath(p.relative_to(stage)).as_posix(): digest(p)
            for p in stage.rglob('*') if p.is_file() and p.name != 'source-manifest.json'}
        receipt = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, inputs={p.relative_to(ROOT).as_posix(): digest(p) for p in inputs},
            outputs=outputs, previous=before, portrait_sources=portraits,
            operation='Current Map10 graph, dialogue, role, option and reward projection; complete selected current portrait layouts and sprites. '
                'Original native Wwise catalog supplies all referenced voices. Other auxiliary fields retain their independent historical provenance.')
        (stage / 'source-manifest.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


def install(work):
    stage = work / 'map10-story-catalog'
    receipt = json.loads((stage / 'source-manifest.json').read_bytes())
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    for path, sha in receipt['inputs'].items():
        if digest(ROOT / path) != sha: raise ValueError('Source changed after staging: ' + path)
    for path, sha in receipt['outputs'].items():
        relative = Path(path).relative_to('unity/Assets/Official/World/Map/10/Resources/Map10')
        if digest(stage / relative) != sha: raise ValueError('Staged output changed: ' + path)
        target = ROOT / path
        if target.exists() and digest(target) not in (sha, receipt['previous'].get(path)):
            raise ValueError('Preserve concurrently modified Map10 output: ' + path)
    for path in receipt['outputs']:
        target = ROOT / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(stage / Path(path).relative_to('unity/Assets/Official/World/Map/10/Resources/Map10'), target)
    (ROOT / 'assets/reference/official-map/current-map10-story-catalog-source-manifest.json').write_bytes((stage / 'source-manifest.json').read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else main)(args.workspace.resolve())
