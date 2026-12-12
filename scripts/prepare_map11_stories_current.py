"""Upgrade Map 11 stories, subgraphs, dialogue audio, portraits, and follower textures to the selected current source."""
from __future__ import annotations
from official_source import current_version

from io import BytesIO
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

from PIL import Image
from UnityPy.classes.PPtr import PPtr

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import official_apk
import official_unity_schema
from official_manifest import read_asset_manifest
from official_tables import Constructors
from prepare_map16_story_source import decode_localization
from prepare_unity_map11_runtime_data import build_story_node
from prepare_character_creation_opening_audio import parse_pck
from prepare_current_home_furniture_story_audio import PACKAGE as CHAPTER_02_PCK, VGMSTREAM, audio_meta
from prepare_unity_map11_dialogue_audio import event_actions
from prepare_unity_map10_dialog_assets import extract_portrait


MANIFEST_VERSION = current_version()
CODE_ROOT = ROOT / ".tools/source-packages/current/official-code"
STORIES_JSON = ROOT / "unity/Assets/Official/World/Map/11/Resources/Map11/stories.json"
VOICES_DIR = ROOT / "unity/Assets/Official/World/Map/11/Resources/Map11/Audio/Voices"
VOICES_JSON = ROOT / "unity/Assets/Official/World/Map/11/Resources/Map11/Audio/voices.json"
DIALOGUE_DIR = ROOT / "unity/Assets/Official/World/Map/11/Resources/Map11/Dialogue"
PORTRAITS_JSON = ROOT / "unity/Assets/Official/World/Map/11/Resources/Map11/dialogue-portraits.json"
FOLLOWER_TEX_DIR = ROOT / "unity/Assets/Official/World/Map/11/Resources/Map11/FollowerTextures"

SHARED_STORIES = (
    "CombatDoorActive",
    "NationShop_1",
    "PuzzleEnd",
    "PuzzleEndRabbit",
    "PuzzleSolve",
    "PuzzleSolveReset",
    "PuzzleSolveResetRabbit",
    "RankDoorActive",
    "WitchStory2",
)
SUBGRAPH_NAMES = (
    "CombatAssistance",
    "CureWorldTree",
    "FangjianbeiActive",
    "GriffonTeamUp",
    "HolyMonsterActive",
)
FOLLOWER_TEXTURE_NAMES = (
    "npc_8406",
    "npc_8408",
    "pWeapon_100_8408",
    "npc_8409",
    "npc_8411",
)
EXTRA_PLAYER_CONDITIONS = (413, 423, 433, 443, 4011)


def read_luban_tables(apk: official_apk.Apk, ctor: Constructors) -> dict[str, list[dict]]:
    tables_src = (CODE_ROOT / "common-source/Common/Tables.cs").read_text(encoding="utf-8-sig")
    tb_to_file = {m[1]: m[2] for m in re.finditer(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', tables_src)}
    wanted = {
        "TbStoryInfo",
        "TbDialogInfo",
        "TbDialogRoleInfo",
        "TbStoryOptionInfo",
        "TbFixedRewardInfo",
        "TbQuickBuyInfo",
        "TbConditionInfo",
        "TbMapLogicEntityTagInfo",
        "TbMapTalkInfo",
    }
    wanted_files = {tb_to_file[t].lower() + ".g.bytes": t for t in wanted}
    manifest_rows = read_asset_manifest(apk.source.manifest_bytes("DefaultPackage", apk.archive))
    bundles_to_load = {
        r["bundle"]
        for r in manifest_rows
        if any(r["path"].lower().endswith("/" + fn) or r["path"].lower() == fn for fn in wanted_files)
    }
    for b in sorted(bundles_to_load):
        apk.load(b)
    # Also check TextAssets in config bundles using path matching
    result = {}
    for obj in apk.env.objects:
        if obj.type.name != "TextAsset":
            continue
        ta = obj.read(check_read=False)
        name = ta.m_Name.lower()
        for fn, tb in wanted_files.items():
            stem = fn.removesuffix(".bytes").lower()
            if name == stem or name.endswith("/" + stem):
                if tb not in result:
                    raw = ta.m_Script.encode("utf-8", "surrogateescape")
                    result[tb] = ctor.table(apk.decode(raw), tb)
    missing = wanted - result.keys()
    if missing:
        data_root = ROOT / ".tools/source-packages/current/official-data"
        for tb in sorted(missing):
            path = data_root / (tb_to_file[tb] + ".g.bytes")
            result[tb] = ctor.table(path.read_bytes(), tb)
    return result


def read_zh_cn_language(apk: official_apk.Apk) -> dict[int, str]:
    result = {}
    for name in (
        "wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile",
        "wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile",
    ):
        try:
            raw = apk.reader.read("WwiseBnk", name).data
        except FileNotFoundError:
            continue
        count = struct.unpack_from("<i", raw)[0]
        start = 4 + count * 12
        for i in range(count):
            identity, offset = struct.unpack_from("<Qi", raw, 4 + 12 * i)
            pos = start + offset
            size = struct.unpack_from("<H", raw, pos)[0]
            result[identity] = raw[pos + 2 : pos + 2 + size].decode("utf8")
    if not result:
        raise FileNotFoundError("Could not locate zh_cn language rawfile in the selected WwiseBnk source")
    return result


def translate(lang: dict[int, str], value) -> str:
    if value is None:
        return ""
    if isinstance(value, int):
        if value == 0:
            return ""
        return lang.get(value, "")
    if isinstance(value, str):
        if value.isdigit():
            v = int(value)
            return "" if v == 0 else lang.get(v, value)
        return value
    return str(value)


def normalize_graph_to_legacy_dict(graph_obj, schemas: official_unity_schema.ScriptSchemas,
                                   by_fp: dict) -> dict:
    d = schemas.read(graph_obj)
    node_entries = {}
    pid_to_nid = {}
    raw_nodes = []
    for pptr in d.get("nodes") or []:
        nobj = by_fp.get((graph_obj.assets_file, pptr.get("m_PathID")))
        if nobj is None:
            continue
        nd = schemas.read(nobj)
        cls = nobj.read(check_read=False).m_Script.read().m_ClassName
        nid = int(nd["NodeId"])
        pid_to_nid[int(pptr.get("m_PathID"))] = nid
        raw_nodes.append((nobj, nd, cls, nid))

    for nobj, nd, cls, nid in raw_nodes:
        out = {}
        for k, v in nd.items():
            if k in ("m_GameObject", "m_Enabled", "m_Script", "graph"):
                continue
            out[k] = v
        out["_type"] = cls
        if cls == "SubgraphRunNode":
            sub_ptr = nd.get("Subgraph") or {}
            if sub_ptr.get("m_PathID"):
                sub_obj = PPtr(**sub_ptr, assetsfile=nobj.assets_file).deref()
                out["subgraph_name"] = sub_obj.peek_name()
        ports_raw = nd.get("ports") or {}
        keys = ports_raw.get("keys") or []
        vals = ports_raw.get("values") or []
        ports_dict = {}
        for pk, pv in zip(keys, vals):
            conns = []
            for c in pv.get("connections") or []:
                target_pid = int((c.get("node") or {}).get("m_PathID") or 0)
                target_nid = pid_to_nid.get(target_pid, 0)
                if target_nid:
                    conns.append({"node": str(target_nid), "port": c.get("fieldName", "")})
            ports_dict[pk] = {
                "direction": pv.get("_direction", 0),
                "flow": pv.get("_flowConnectionType", 0),
                "connections": conns,
            }
        # Also include dynamicPorts if present
        dyn = nd.get("dynamicPorts")
        if isinstance(dyn, dict):
            for pk, pv in zip(dyn.get("keys") or [], dyn.get("values") or []):
                conns = []
                for c in pv.get("connections") or []:
                    target_pid = int((c.get("node") or {}).get("m_PathID") or 0)
                    target_nid = pid_to_nid.get(target_pid, 0)
                    if target_nid:
                        conns.append({"node": str(target_nid), "port": c.get("fieldName", "")})
                ports_dict[pk] = {
                    "direction": pv.get("_direction", 0),
                    "flow": pv.get("_flowConnectionType", 0),
                    "connections": conns,
                }
        out["ports"] = ports_dict
        node_entries[str(nid)] = out

    return {"m_Name": d["m_Name"], "nodes": node_entries}


DIALOG_TYPE_NAMES = {0: "None", 1: "Voice", 2: "Text"}


def build_stories_json(apk: official_apk.Apk, schemas: official_unity_schema.ScriptSchemas,
                       tables: dict[str, list[dict]], manifest_rows: list[dict]) -> dict:
    existing = json.loads(STORIES_JSON.read_text(encoding="utf-8"))

    map11_story_paths = {
        r["path"] for r in manifest_rows if "Assets/ScriptableConfig/Story/Map11Story/" in r["path"]
    }
    all_map11_names = sorted({p.rsplit("/", 1)[-1].removesuffix(".asset") for p in map11_story_paths})
    shared_set = set(SHARED_STORIES)
    sub_set = set(SUBGRAPH_NAMES)

    target_assets = {r["path"]: r["bundle"] for r in manifest_rows if "Assets/ScriptableConfig/Story/" in r["path"]}
    bundles_to_load = {
        r["bundle"]
        for r in manifest_rows
        if "Assets/ScriptableConfig/Story/Map11Story/" in r["path"]
        or any(r["path"].endswith(f"/{n}.asset") for n in (shared_set | sub_set))
    }
    for b in sorted(bundles_to_load):
        apk.load(b)
    by_fp = {(o.assets_file, o.path_id): o for o in apk.env.objects if o.type.name == "MonoBehaviour"}

    tb_story_by_name = {r["StoryName"]: r for r in tables["TbStoryInfo"]}
    tb_dlg_by_story_group = {}
    for row in tables["TbDialogInfo"]:
        tb_dlg_by_story_group.setdefault(row["StoryName"], {}).setdefault(int(row["Id"]), []).append(row)
    for groups in tb_dlg_by_story_group.values():
        for rows in groups.values():
            rows.sort(key=lambda r: int(r["Order"]))
    tb_role_by_id = {int(r["RoleId"]): r for r in tables["TbDialogRoleInfo"]}
    tb_fixed_by_id = {int(r["Id"]): r for r in tables["TbFixedRewardInfo"]}
    tb_cond_by_id = {int(r["ClassId"]): r for r in tables["TbConditionInfo"]}

    story_graphs_raw = {}
    subgraph_raw = {}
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
        if (name in all_map11_names and "map11story" in prov) or (
            name in shared_set and "map11story" not in prov and "subgraph" not in prov
        ):
            story_graphs_raw[name] = normalize_graph_to_legacy_dict(obj, schemas, by_fp)
        if name in sub_set and (
            "story_map.bundle" in prov
            or (name in {"CombatAssistance", "CureWorldTree", "GriffonTeamUp"} and "map11story" in prov)
        ):
            subgraph_raw[name] = normalize_graph_to_legacy_dict(obj, schemas, by_fp)

    assert len(story_graphs_raw) == 67, f"Expected 67 Map11 stories, got {len(story_graphs_raw)}"
    assert len(subgraph_raw) == 5, f"Expected 5 Map11 subgraphs, got {len(subgraph_raw)}"

    subgraph_map = {name: name for name in SUBGRAPH_NAMES}
    valid_story_keys = set(story_graphs_raw) | set(subgraph_raw)

    # Collect all localization keys needed by dialogues and options in Map11 closure
    loc_keys = set()
    req_keys = set()
    for sname in sorted(valid_story_keys):
        for gid, rows in tb_dlg_by_story_group.get(sname, {}).items():
            for r in rows:
                lk = f"dialog_{sname}_{r['Id']}_{r['Order']}"
                loc_keys.add(lk)
                req_keys.add(lk)
    opts_rows = [o for o in tables["TbStoryOptionInfo"] if (o.get("StoryName") or "") in valid_story_keys]
    for o in opts_rows:
        ok = f"story_{o['StoryName']}_{o['Id']}_option"
        loc_keys.add(ok)
        req_keys.add(ok)
        mt = (o.get("MinorText") or "").strip()
        if mt:
            loc_keys.add(mt)
    localized, _ = decode_localization(apk, loc_keys, req_keys)

    playable_scenes = {p["AssetGuid"]: {"duration": p["Duration"]} for p in existing.get("playables", [])}
    option_keys = set()
    roles_used = set()
    fixed_ids_used = set()
    player_cond_roots = set(EXTRA_PLAYER_CONDITIONS)

    def convert_graph(key: str, graph: dict, is_subgraph: bool) -> dict:
        nodes_out = []
        entry_id = 0
        dialogue_ids = []
        seen_dlgs = set()
        for nid_str, nd in sorted(graph["nodes"].items(), key=lambda item: int(item[0])):
            t = nd["_type"]
            if t == "StartStoryNode":
                entry_id = int(nid_str)
            dgid = nd.get("DialogGroupId") if "DialogGroupId" in nd else nd.get("DialogId")
            if dgid is not None and int(dgid) >= 0 and t in ("DialogNode", "OptionDialogNode", "DialogItemNode"):
                dgid_int = int(dgid)
                if dgid_int not in seen_dlgs:
                    seen_dlgs.add(dgid_int)
                    dialogue_ids.append(dgid_int)
            if nd.get("AwardId"):
                fixed_ids_used.add(int(nd["AwardId"]))
            if nd.get("FixedRewardId"):
                fixed_ids_used.add(int(nd["FixedRewardId"]))
            nodes_out.append(build_story_node(key, int(nid_str), nd, playable_scenes, option_keys))
        dlg_groups = []
        story_dlgs = tb_dlg_by_story_group.get(key, {})
        for gid in dialogue_ids:
            rows = story_dlgs.get(gid)
            if not rows:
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
                        "DialogType": DIALOG_TYPE_NAMES.get(dtype_val, str(dtype_val)),
                        "Text": localized.get(lk, ""),
                        "VoiceEventKey": str(info.get("VoiceEventKey") or ""),
                        "RoleId": rid,
                        "RoleFaceType": str(info.get("RoleFaceType") or ""),
                        "PlayablePath": str(info.get("PlayablePath") or ""),
                    }
                )
            dlg_groups.append({"Id": gid, "Lines": lines_out})

        info_row = {} if is_subgraph else tb_story_by_name.get(key, {})
        max_count = int(info_row.get("MaxCount", -1)) if info_row else -1
        return {
            "key": key,
            "maxCount": max_count,
            "order": int(info_row.get("Order", 0)) if info_row else 0,
            "autoRunOnMeetCondition": bool(info_row.get("AutoRunOnMeetCondition", False)) if info_row else False,
            "entryNodeId": entry_id,
            "graphJson": json.dumps(graph, ensure_ascii=False, separators=(",", ":")),
            "nodes": nodes_out,
            "dialogueGroups": dlg_groups,
        }

    stories_out = [convert_graph(k, story_graphs_raw[k], False) for k in sorted(story_graphs_raw)]
    subgraphs_out = [convert_graph(k, subgraph_raw[k], True) for k in sorted(subgraph_raw)]

    # Roles (preserve existing schema + include any newly referenced roles e.g. 841600)
    existing_roles = {r["RoleId"]: r for r in existing.get("dialogRoles", [])}
    for rid in sorted(roles_used | set(existing_roles)):
        if rid in existing_roles:
            continue
        rrow = tb_role_by_id.get(rid)
        if not rrow:
            raise KeyError(f"Missing TbDialogRoleInfo for RoleId {rid}")
        existing_roles[rid] = {
            "RoleId": rid,
            "EntityClassId": int(rrow.get("EntityClassId") or 0),
            "RoleName": str(rrow.get("RoleName") or rid),
            "PortraitPath": str(rrow.get("PortraitPath") or ""),
        }

    # Story options for all 67 stories + 5 subgraphs
    existing_opts = {(o["StoryName"], o["Id"]): o for o in existing.get("storyOptions", [])}
    opts_out_map = dict(existing_opts)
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
    opts_out = sorted(opts_out_map.values(), key=lambda x: (x["StoryName"], x["Id"]))

    # Fixed rewards (merge existing + newly referenced)
    existing_fixed = {r["Id"]: r for r in existing.get("fixedRewards", [])}
    for fid in sorted(fixed_ids_used):
        if fid in existing_fixed:
            continue
        frow = tb_fixed_by_id[fid]
        items = [
            {"ItemId": int(k), "Count": int(v)}
            for k, v in (frow.get("Reward") or {}).items()
        ]
        existing_fixed[fid] = {
            "Id": fid,
            "CanGetTimes": int(frow.get("CanGetTimes") or 1),
            "Items": items,
        }

    # PlayerConditions closure ([413, 423, 433, 443, 4011])
    pending_conds = list(player_cond_roots)
    conds_found = {}
    while pending_conds:
        cid = pending_conds.pop()
        if cid in conds_found or cid not in tb_cond_by_id:
            continue
        crow = tb_cond_by_id[cid]
        conds_found[cid] = crow
        for sub_id in (crow.get("Condition") or {}).get("Ids") or []:
            pending_conds.append(int(sub_id))
    player_conditions_out = [conds_found[k] for k in sorted(conds_found)]

    # Map logic tags (preserve existing + any new Map 11 tags)
    tags_by_logic = {t["LogicId"]: t for t in existing.get("mapLogicTags", [])}
    for trow in tables["TbMapLogicEntityTagInfo"]:
        if int(trow.get("MapClass") or 0) == 11 and int(trow["LogicId"]) not in tags_by_logic:
            tags_by_logic[int(trow["LogicId"])] = {
                "Tag": str(trow["Tag"]),
                "MapClass": 11,
                "LogicId": int(trow["LogicId"]),
                "EntityClass": int(trow["EntityClass"]),
                "IsRecordBlackbroad": bool(trow.get("IsRecordBlackbroad", False)),
            }

    existing["manifest"] = MANIFEST_VERSION
    existing["stories"] = stories_out
    existing["subgraphs"] = subgraphs_out
    existing["dialogRoles"] = sorted(existing_roles.values(), key=lambda x: x["RoleId"])
    existing["storyOptions"] = opts_out
    existing["fixedRewards"] = [existing_fixed[k] for k in sorted(existing_fixed)]
    existing["playerConditions"] = player_conditions_out
    existing["mapLogicTags"] = [tags_by_logic[k] for k in sorted(tags_by_logic)]
    encoded = (json.dumps(existing, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    STORIES_JSON.write_bytes(encoded)
    print(f"Wrote stories.json: {len(stories_out)} stories, {len(subgraphs_out)} subgraphs, {len(player_conditions_out)} playerConditions")
    return existing


def append_new_voices(apk: official_apk.Apk, stories_payload: dict) -> None:
    voices_data = json.loads(VOICES_JSON.read_text(encoding="utf-8"))
    existing_by_key = {row["eventKey"]: row for row in voices_data.get("events", [])}

    needed_keys = set()
    for bucket in (stories_payload["stories"], stories_payload["subgraphs"]):
        for st in bucket:
            for dg in st.get("dialogueGroups") or []:
                for line in dg.get("Lines") or []:
                    vk = (line.get("VoiceEventKey") or "").strip()
                    if vk:
                        needed_keys.add(vk)

    missing_keys = sorted(needed_keys - existing_by_key.keys())
    print(f"Voices: {len(existing_by_key)} existing, {len(missing_keys)} new needed ({len(needed_keys)} total)")
    if not missing_keys:
        voices_data["manifest"] = MANIFEST_VERSION
        VOICES_JSON.write_text(json.dumps(voices_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return

    w_manifest = apk.source.manifest("WwiseBnk", apk.archive)["bundles"]
    pck_names = [CHAPTER_02_PCK] + [
        b["name"]
        for b in w_manifest
        if "zh_cn" in b["name"].lower() and b["name"] != CHAPTER_02_PCK
    ]
    events_resolved = {}
    media_resolved = {}
    import tempfile
    remaining = list(missing_keys)
    with tempfile.TemporaryDirectory(prefix="zjcs-map11-audio-") as tmpdir:
        tmp = Path(tmpdir)
        for pck_name in pck_names:
            if not remaining:
                break
            try:
                raw_pck = apk.reader.read("WwiseBnk", pck_name).data
            except Exception:
                continue
            if raw_pck[:4] != b"AKPK":
                continue
            _, files = parse_pck(raw_pck)
            by_id = {row[0]: row for row in files}
            sys.path.insert(0, str(ROOT / ".tools/wwiser"))
            from wwiser import wfnv
            from wwiser.parser import wparser
            banks, _ = parse_pck(raw_pck)
            bank_files = []
            for bid, _, bsize, boff, _ in banks:
                bp = tmp / f"{pck_name}_{bid}.bnk"
                bp.write_bytes(raw_pck[boff:boff + bsize])
                bank_files.append(str(bp))
            parser = wparser.Parser()
            parser.parse_banks(bank_files)
            from prepare_character_creation_opening_audio import read_field
            objs = {}
            for pb in parser.get_banks():
                hirc = next((c for c in pb.get_children() if c.get_name() == "HircChunk"), None)
                if hirc is None:
                    continue
                for g in hirc.get_children() or []:
                    if g.get_name() == "listLoadedItem":
                        for item in g.get_children() or []:
                            objs[read_field(item, "ulID")] = item
            still_missing = []
            for key in remaining:
                eid = wfnv.Fnv().get_hash(key)
                eobj = objs.get(eid)
                if eobj is None:
                    still_missing.append(key)
                    continue
                acts = next((c for c in eobj.get_children() or [] if c.get_name() == "EventInitialValues"), None)
                acts = next((c for c in acts.get_children() or [] if c.get_name() == "actions"), None) if acts else None
                aids = [read_field(a, "ulActionID") for a in (acts.get_children() or [])] if acts else []
                mid = None
                for aid in aids:
                    act = objs.get(aid)
                    if act is None:
                        continue
                    sid = read_field(act, "idExt")
                    snd = objs.get(sid)
                    if snd is not None:
                        mid = read_field(snd, "sourceID")
                        if mid in by_id:
                            break
                if mid is None or mid not in by_id:
                    still_missing.append(key)
                    continue
                _, _, msize, moff, _ = by_id[mid]
                events_resolved[key] = mid
                media_resolved[mid] = raw_pck[moff:moff + msize]
            remaining = still_missing

        if remaining:
            raise KeyError(f"Could not resolve {len(remaining)} voice keys in WwiseBnk: {remaining[:10]}")

        import subprocess
        added = 0
        for key in missing_keys:
            sid = events_resolved[key]
            clip_rel = f"Map11/Audio/Voices/{sid}"
            wav_path = VOICES_DIR / f"{sid}.wav"
            ogg_path = VOICES_DIR / f"{sid}.ogg"
            target_path = ogg_path if ogg_path.exists() else wav_path
            if not target_path.exists():
                wem_path = tmp / f"{sid}.wem"
                wem_path.write_bytes(media_resolved[sid])
                subprocess.run(
                    [str(VGMSTREAM), "-o", str(wav_path), str(wem_path)],
                    check=True,
                    capture_output=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                audio_meta(wav_path)
                target_path = wav_path
                added += 1
            existing_by_key[key] = {
                "clip": clip_rel,
                "eventKey": key,
                "sha256": hashlib.sha256(target_path.read_bytes()).hexdigest(),
            }

    voices_data["manifest"] = MANIFEST_VERSION
    voices_data["events"] = [existing_by_key[k] for k in sorted(existing_by_key)]
    VOICES_JSON.write_text(json.dumps(voices_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Appended {added} new voice clips; total events = {len(voices_data['events'])}")


def write_sprite_meta(png_path: Path, pivot: list[float], ppu: float) -> None:
    meta_path = Path(str(png_path) + ".meta")
    if meta_path.exists():
        return
        guid = hashlib.sha256(f"zjcs-map11-portrait-{current_version()}:{png_path.name}".encode()).hexdigest()[:32]
    meta = f"""fileFormatVersion: 2
guid: {guid}
TextureImporter:
  internalIDToNameTable: []
  externalObjects: {{}}
  serializedVersion: 13
  mipmaps:
    mipMapMode: 0
    enableMipMap: 0
    sRGBTexture: 1
    linearTexture: 0
    fadeOut: 0
    borderMipMap: 0
    mipMapsPreserveCoverage: 0
    alphaTestReferenceValue: 0.5
    mipMapFadeDistanceStart: 1
    mipMapFadeDistanceEnd: 3
  bumpmap:
    convertToNormalMap: 0
    externalNormalMap: 0
    heightScale: 0.25
    normalMapFilter: 0
    flipGreenChannel: 0
  isReadable: 0
  streamingMipmaps: 0
  streamingMipmapsPriority: 0
  vTOnly: 0
  ignoreMipmapLimit: 0
  grayScaleToAlpha: 0
  generateCubemap: 6
  cubemapConvolution: 0
  seamlessCubemap: 0
  textureFormat: 1
  maxTextureSize: 2048
  textureSettings:
    serializedVersion: 2
    filterMode: 1
    aniso: 1
    mipBias: 0
    wrapU: 1
    wrapV: 1
    wrapW: 1
  nPOTScale: 0
  lightmap: 0
  compressionQuality: 50
  spriteMode: 1
  spriteExtrude: 1
  spriteMeshType: 1
  alignment: 9
  spritePivot: {{x: {pivot[0]}, y: {pivot[1]}}}
  spritePixelsToUnits: {ppu}
  spriteBorder: {{x: 0, y: 0, z: 0, w: 0}}
  spriteGenerateFallbackPhysicsShape: 1
  alphaUsage: 1
  alphaIsTransparency: 1
  spriteTessellationDetail: -1
  textureType: 8
  textureShape: 1
  singleChannelComponent: 0
  flipbookRows: 1
  flipbookColumns: 1
  maxTextureSizeSet: 0
  compressionQualitySet: 0
  textureFormatSet: 0
  ignorePngGamma: 0
  applyGammaDecoding: 0
  swizzle: 50462976
  cookieLightType: 0
  platformSettings:
  - serializedVersion: 3
    buildTarget: DefaultTexturePlatform
    maxTextureSize: 2048
    resizeAlgorithm: 0
    textureFormat: -1
    textureCompression: 0
    compressionQuality: 50
    crunchedCompression: 0
    allowsAlphaSplitting: 0
    overridden: 0
    ignorePlatformSettings: 0
    androidETC2FallbackOverride: 0
    forceMaximumCompressionQuality_BC6H_BC7: 0
  spriteSheet:
    serializedVersion: 2
    sprites: []
    outline: []
    physicsShape: []
    bones: []
    spriteID:
    internalID: 0
    vertices: []
    indices:
    edges: []
    weights: []
    secondaryTextures: []
    nameFileIdTable: []
  mipmapLimitGroupName:
  pSDRemoveMatte: 0
  userData:
  assetBundleName:
  assetBundleVariant:
"""
    meta_path.write_text(meta, encoding="utf-8", newline="\n")


def append_missing_portraits(apk: official_apk.Apk, schemas: official_unity_schema.ScriptSchemas,
                             manifest_rows: list[dict]) -> None:
    portraits_data = json.loads(PORTRAITS_JSON.read_text(encoding="utf-8"))
    by_guid = {r["guid"].lower(): r for r in manifest_rows if r.get("guid")}

    def resolve_new_sprite(asset_guid: str, output_name: str):
        route = by_guid[asset_guid.lower()]
        bundle_name = route["bundle"]
        apk.load(bundle_name)
        obj, = [
            pointer.deref()
            for p, pointer in apk.container(bundle_name)
            if p.lower() == route["path"].lower() and pointer.type.name == "Sprite"
        ]
        val = obj.read()
        atlas = val.m_SpriteAtlas.deref() if val.m_SpriteAtlas.path_id else None
        packed = dict(atlas.read().m_RenderDataMap)[val.m_RenderDataKey] if atlas else val.m_RD
        img = val.image.convert("RGBA")
        w, h = int(val.m_Rect.width), int(val.m_Rect.height)
        ox, oy = round(packed.textureRectOffset.x), round(packed.textureRectOffset.y)
        if img.size != (w, h):
            padded = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            padded.alpha_composite(img, (ox, oy))
            img = padded
        png_path = DIALOGUE_DIR / f"{output_name}.png"
        if not png_path.exists():
            buf = BytesIO()
            img.save(buf, format="PNG", optimize=False, compress_level=9)
            png_path.write_bytes(buf.getvalue())
            write_sprite_meta(png_path, [float(val.m_Pivot.x), float(val.m_Pivot.y)], float(val.m_PixelsToUnits))
        info = {
            "resource": "Map11/Dialogue/" + output_name,
            "width": w,
            "height": h,
        }
        return info, {"assetGuid": asset_guid}

    # Add missing 8416 portrait
    existing_paths = {p["portraitPath"]: p for p in portraits_data["portraits"]}
    if "UI/Portrait/Npc_Portrait_8416" not in existing_paths:
        layout_8416, _, _ = extract_portrait(apk, schemas, 8416, set(), {}, resolve_new_sprite)
        portraits_data["portraits"].append(layout_8416)
        print("Added Npc_Portrait_8416")

    # Add missing 8402 expressions: doubt, expectation, happy
    p8402 = existing_paths["UI/Portrait/Npc_Portrait_8402"]
    existing_8402_types = {e["type"] for e in p8402["face"]["expressions"]}
    missing_8402 = {"doubt", "expectation", "happy"} - existing_8402_types
    if missing_8402:
        layout_8402, _, _ = extract_portrait(apk, schemas, 8402, missing_8402, {}, resolve_new_sprite)
        for expr in layout_8402["face"]["expressions"]:
            if expr["type"] not in existing_8402_types:
                p8402["face"]["expressions"].append(expr)
        p8402["face"]["expressions"].sort(key=lambda x: x["type"])
        print("Added 8402 expressions:", sorted(missing_8402))

    portraits_data["manifest"] = MANIFEST_VERSION
    portraits_data["portraits"].sort(key=lambda x: x["portraitPath"])
    PORTRAITS_JSON.write_text(json.dumps(portraits_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def extract_follower_textures(apk: official_apk.Apk) -> None:
    FOLLOWER_TEX_DIR.mkdir(parents=True, exist_ok=True)
    apk.load("defaultpackage_assets_appearanceassets_npc_npc_middle_model_atlas_map_11.bundle")
    found = {}
    for obj in apk.env.objects:
        if obj.type.name != "Texture2D":
            continue
        name = obj.peek_name()
        if name in FOLLOWER_TEXTURE_NAMES:
            found[name] = obj.read()
    for name in FOLLOWER_TEXTURE_NAMES:
        tex = found[name]
        img = tex.image.convert("RGBA")
        out_png = FOLLOWER_TEX_DIR / f"{name}.png"
        buf = BytesIO()
        img.save(buf, format="PNG", optimize=False, compress_level=9)
        out_png.write_bytes(buf.getvalue())
        guid = hashlib.sha256(f"zjcs-map11-follower-tex-{current_version()}:{name}".encode()).hexdigest()[:32]
        meta_path = Path(str(out_png) + ".meta")
        if not meta_path.exists():
            meta = f"""fileFormatVersion: 2
guid: {guid}
TextureImporter:
  internalIDToNameTable: []
  externalObjects: {{}}
  serializedVersion: 13
  mipmaps:
    mipMapMode: 0
    enableMipMap: 0
    sRGBTexture: 1
    linearTexture: 0
    fadeOut: 0
    borderMipMap: 0
    mipMapsPreserveCoverage: 0
    alphaTestReferenceValue: 0.5
    mipMapFadeDistanceStart: 1
    mipMapFadeDistanceEnd: 3
  isReadable: 0
  textureFormat: 1
  maxTextureSize: 2048
  textureSettings:
    serializedVersion: 2
    filterMode: 1
    aniso: 1
    mipBias: 0
    wrapU: 1
    wrapV: 1
    wrapW: 1
  nPOTScale: 0
  spriteMode: 0
  alphaUsage: 1
  alphaIsTransparency: 1
  textureType: 0
  textureShape: 1
  platformSettings:
  - serializedVersion: 3
    buildTarget: DefaultTexturePlatform
    maxTextureSize: 2048
    resizeAlgorithm: 0
    textureFormat: -1
    textureCompression: 0
    compressionQuality: 50
    overridden: 0
  userData:
  assetBundleName:
  assetBundleVariant:
"""
            meta_path.write_text(meta, encoding="utf-8", newline="\n")
    print(f"Extracted {len(FOLLOWER_TEXTURE_NAMES)} follower textures to {FOLLOWER_TEX_DIR.relative_to(ROOT)}")


def main() -> None:
    apk = official_apk.Apk(MANIFEST_VERSION)
    schemas = official_unity_schema.ScriptSchemas(code_root=CODE_ROOT)
    ctor = Constructors(CODE_ROOT)
    manifest_rows = read_asset_manifest(apk.source.manifest_bytes("DefaultPackage", apk.archive))
    tables = read_luban_tables(apk, ctor)

    stories_payload = build_stories_json(apk, schemas, tables, manifest_rows)
    append_new_voices(apk, stories_payload)
    append_missing_portraits(apk, schemas, manifest_rows)
    extract_follower_textures(apk)


if __name__ == "__main__":
    main()
