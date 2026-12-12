"""Record map-region levels, access conditions, contents and gathering products."""
from __future__ import annotations
from official_source import current_version

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct

import xxhash

from official_apk import Apk, ROOT
from official_ec_codec import Formats
from official_map_codec import entities, unpack
from official_source import OfficialSource
from official_tables import Constructors


MAPS = tuple(range(10, 27))
RECEIPT = ROOT / "assets/reference/official-map/region-content-source-manifest.json"
FIELDS = ("区域雕像", "区域机关", "区域矿石", "区域采集物")
DETAIL_FIELDS = ("区域等级", "解锁条件")
TABLES = ("Map/map_region", "conditions", "EC/ecentity_file_index", "reward_rule", "item")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def payload(obj):
    raw = obj.read().m_Script
    return raw if isinstance(raw, bytes) else raw.encode("utf8", "surrogateescape")


def selected_sections(page):
    lines = re.findall(r"^- (?:" + "|".join(DETAIL_FIELDS + FIELDS) + r")：.*$", page, re.M)
    section = re.search(r"^## 地图专属采集物\n.*?(?=^## |\Z)", page, re.M | re.S)
    if not section:
        raise ValueError("Missing gathering section")
    return "\n".join(lines) + "\n" + section[0]


def render(page, map_id, regions, contents, products, access):
    # Replace only these maintained fields; preserve all other sessions' prose.
    page = re.sub(r"^- (?:" + "|".join(DETAIL_FIELDS + FIELDS) + r")：.*\n", "", page, flags=re.M)
    found = []

    def region_fields(match):
        region = int(match[1])
        found.append(region)
        lines = [f"- {field}：{value}。" for field, value in zip(DETAIL_FIELDS, access[region])]
        for field, values in zip(FIELDS, contents[region]):
            lines.append(f"- {field}：" + ("、".join(sorted(values)) or "无") + "。")
        return match[0] + "\n".join(lines) + "\n"

    page = re.sub(r"^- 区域 ID：`" + str(map_id) + r":(\d+)`。\n", region_fields, page, flags=re.M)
    if set(found) != set(regions) or len(found) != len(regions):
        raise ValueError(f"Map {map_id} documentation/official region identities differ")
    # Move existing level and access details out of implementation notes so each
    # fact has one maintained location. Leave story implementation notes intact.
    before, region_section = page.split("## 区域详情\n", 1)
    region_section, after = region_section.split("## 主线剧情详情\n", 1)
    region_section = re.sub(
        r"(^- 实现要点：所属地块 Areas=\[[^\]]*\])；区域等级 \d+，SubRank=\d+；"
        r"(?:无额外 AccessibleConditionId|进入条件 `[^`]*`)。 "
        r"(?:限制参数 `[^`]*`；离线时间差异沿本页／公共约定。 )?",
        r"\1。 ", region_section, flags=re.M)
    if len(re.findall(r"^- 实现要点：所属地块 Areas=\[[^\]]*\]。 ", region_section, re.M)) != len(regions):
        raise ValueError(f"Map {map_id} has unreviewed region implementation notes")
    page = before + "## 区域详情\n" + region_section + "## 主线剧情详情\n" + after
    section = ["## 地图专属采集物", "",
               "按本地图实际采集产物记录；分类及区域记录范围见[字段口径](mainline.md#字段口径)。", "",
               "| 类别 | 采集物 |", "| --- | --- |"]
    for kind in ("粮食", "突破材料"):
        names = "、".join(f"{name}（{identity}）" if identity else name
                         for identity, name in sorted(products[kind].items()))
        section.append(f"| {kind} | {names or '无（本图未配置对应采集点）'} |")
    if any(0 in values for values in products.values()):
        section += ["", "青禾按官方实体名称记录；当前官方采集奖励条件未匹配初始岛。已确认的单机特例：初始岛青禾使用森之国青禾奖励规则，产出青禾（8101），复用[地图公共采集模块](common-modules.md#采集物)。"]
    section = "\n".join(section) + "\n\n"
    if "## 地图专属采集物\n" in page:
        page = re.sub(r"^## 地图专属采集物\n.*?(?=^## |\Z)", lambda _: section, page, flags=re.M | re.S)
    else:
        page = page.replace("## 区域详情\n", section + "## 区域详情\n", 1)
    return page


def build(write=False):
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError("Review map documentation against the explicitly selected source")
    code = source.prepared_path / "official-code"
    metadata = code / "global-metadata.dat"
    code_receipt = json.loads((source.prepared_path / "code-manifest.json").read_bytes())
    if sha(metadata.read_bytes()) != code_receipt["metadata_sha256"]:
        raise ValueError("Official metadata changed")
    constructors, formats = Constructors(code), Formats(code)
    mapping = {name: cls for cls, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source("Tables"))}
    inputs, outputs, pages = [], [], {}
    used_names, used_rules, used_conditions, name_only_sites = {}, {}, {}, []

    with Apk.current() as apk:
        def read(bundle, suffix):
            obj = apk.asset(bundle, suffix)
            raw = payload(obj)
            inputs.append(dict(asset=suffix, **apk.provenance(obj), payload_sha256=sha(raw),
                               object_sha256=sha(obj.get_raw_data())))
            return raw

        tables = {}
        for name in TABLES:
            bundle = "config_luban_" + name.split("/")[0].lower() if "/" in name else "config_luban"
            raw = read(bundle, "/" + name.rsplit("/", 1)[-1] + ".g.bytes")
            tables[name] = constructors.table(raw, mapping[name])
        items = {r["ClassId"]: r for r in tables["item"]}
        rules = defaultdict(list)
        for row in tables["reward_rule"]:
            rules[row["Id"]].append(row)

        texts = {}
        for name in ("wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile",
                     "wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile"):
            verified = apk.reader.read("WwiseBnk", name)
            raw = verified.data
            inputs.append(dict(asset=name, **verified.provenance, payload_sha256=sha(raw)))
            count, = struct.unpack_from("<i", raw)
            start = 4 + count * 12
            if count < 0 or start > len(raw):
                raise ValueError("Invalid language index")
            for index in range(count):
                identity, offset = struct.unpack_from("<Qi", raw, 4 + 12 * index)
                at = start + offset
                size, = struct.unpack_from("<H", raw, at)
                if offset < 0 or at + 2 + size > len(raw):
                    raise ValueError("Invalid language entry")
                texts[identity] = raw[at + 2:at + 2 + size].decode("utf8")

        def text(key):
            value = texts.get(xxhash.xxh64_intdigest(key.encode("utf8")))
            if value is None:
                raise ValueError("Missing official Chinese name: " + key)
            value = re.sub(r"<[^>]*>", "", value).replace("|", "&#124;")
            used_names[key] = value
            return value

        def enum_names(name):
            body = re.search(r"public enum " + name + r"\s*\{(.*?)\}", constructors.source(name), re.S)[1]
            members = [part.strip() for part in body.split(",") if part.strip()]
            if any(not re.fullmatch(r"\w+", part) for part in members):
                raise ValueError("Review explicit enum member values: " + name)
            return dict(enumerate(members))

        subranks, ranks, statuses = (enum_names(name) for name in ("SubRank", "Rank", "StoryStatus"))
        conditions = {r["ClassId"]: r["Condition"] for r in tables["conditions"]}
        region_rows = {(r["ClassId"], r["Region"]): r for r in tables["Map/map_region"]}

        def subrank_name(value):
            return text("SubRank." + subranks[value])

        def describe_condition(identity, path=()):
            if identity in path:
                raise ValueError("Cyclic region access condition")
            condition = conditions[identity]
            used_conditions[str(identity)] = condition
            typ = condition["_type"]
            if typ == "WorldMapProgressCondition":
                map_id, region = condition["MapClassId"], condition["Region"]
                if region >= 0:
                    if (map_id, region) not in region_rows:
                        raise ValueError("Foreign region progress dependency")
                    name = text(f"region_{map_id}_{region}") + f"（{map_id}:{region}）"
                else:
                    name = f"地图 {map_id}"
                return f"{name}探索度 ≥ {condition['Progress'] / 100:g}%"
            if typ == "StoryCountCondition":
                return f"剧情 `{condition['StoryKey']}` 记录次数 {condition['Op']} {condition['Count']}"
            if typ == "StoryStatusCondition":
                status = statuses[condition["Status"]]
                if status != "End":
                    raise ValueError("Review non-ending story status description")
                return f"剧情 `{condition['StoryKey']}` 状态为已结束（{status}）"
            if typ == "MapLogicEntityEndByTagCondition":
                return f"标签 `{condition['Tag']}` 的地图实体结束记录 ≥ 1"
            if typ == "LevelCondition":
                return f"个人等级 {condition['Op']} {condition['Level']} 级"
            if typ == "SubRankCondition":
                return f"个人位阶 {condition['Op']} {subrank_name(condition['SubRank'])}"
            if typ == "CompositeAndCondition":
                children = [describe_condition(child, (*path, identity)) for child in condition["Ids"] or []]
                return "同时满足（" + "；".join(children) + "）"
            raise ValueError("Unreviewed region access condition: " + typ)

        def region_access(row):
            level = f"{row['Level']} 级（{subrank_name(row['SubRank'])}；SubRank={row['SubRank']}）"
            checks = []
            if row["AccessibleConditionId"]:
                identity = row["AccessibleConditionId"]
                checks.append(f"条件 `{identity}`：" + describe_condition(identity))
            if row["LimitLevel"]:
                checks.append(f"个人等级 ≥ {row['LimitLevel']} 级")
            if not checks:
                checks.append("无额外个人区域条件")
            if row["LimitServerRank"]:
                rank = row["LimitServerRank"]
                checks.append(f"原服务器限制：{text('Rank.' + ranks[rank])}（Rank={rank}），"
                              f"解锁日偏移 {row['LimitServerRankUnlockDayOffset']} 天（单机取消）")
            if row["ReleaseTimeId"]:
                checks.append(f"原日历开放限制：ReleaseTimeId={row['ReleaseTimeId']}，"
                              f"日期偏移 {row['ReleaseTimeOffset']} 天（单机取消）")
            return level, "；".join(checks)

        placements = {m: entities(read("config_mapinfowrap", f"/mapinfowrap_{m}.g.bytes")) for m in MAPS}
        wanted = {r["entity"] for d in placements.values() for r in d["entities"] if r["type"] in (701, 702)}
        # Resolve active templates through the official index. Legacy WorldTap
        # assets retain duplicate IDs and must not override the indexed templates.
        tap_awards = {}
        for name, identities in tables["EC/ecentity_file_index"]["EntityFileIndex"].items():
            if not wanted.intersection(identities):
                continue
            rows = unpack(read("config_ec", f"/{name}.g.bytes"))[0]
            for parent, identity, components in rows:
                if parent or identity not in wanted:
                    continue
                if identity in tap_awards:
                    raise ValueError("Duplicate indexed gathering template")
                for typ, raw in components:
                    if typ == "Common.StageResultAwardComponent":
                        tap_awards[identity] = formats.component(typ, raw)["AwardInfos"]
        if set(tap_awards) != wanted:
            raise ValueError("Indexed gathering template closure is incomplete")

        def gathering(row, placement):
            kind = "粮食" if row["type"] == 701 else "突破材料"
            result = {}
            for award in tap_awards[row["entity"]]:
                for rule_id in award["RuleIds"]:
                    for rule in sorted(rules[rule_id], key=lambda r: (r["Order"] == -1, r["Order"])):
                        condition = rule["Condition"]
                        if condition and condition["_type"] != "MapGroupLocationCondition":
                            raise ValueError("Unreviewed gathering reward condition")
                        if condition and (condition["MapGroupId"] != placement["group"]
                                          or condition["TagId"] != placement["tag"]):
                            continue
                        used_rules[f"{placement['id']}:{rule_id}"] = rule
                        for item in rule["IdList"]:
                            # Other rewards (e.g. experience) do not name the plant.
                            if items[item]["ItemType"] == (324 if kind == "粮食" else 115):
                                result[item] = text(f"item_{item}_name")
                        break
            if not result:
                if placement["id"] != 10:
                    raise ValueError(f"No gathering product for {placement['id']}:{row['id']}")
                result[0] = text(f"entity_{row['entity']}_name")
                name_only_sites.append(dict(map=10, placement=row["id"], entity=row["entity"],
                                            reason="No template reward condition matches this map group/tag"))
            return kind, result

        for map_id in MAPS:
            placement = placements[map_id]
            if placement["id"] != map_id:
                raise ValueError("Foreign placement identity")
            regions = {r["Region"]: r for r in tables["Map/map_region"] if r["ClassId"] == map_id}
            access = {identity: region_access(row) for identity, row in regions.items()}
            contents = {r: [set() for _ in FIELDS] for r in regions}
            products = {"粮食": {}, "突破材料": {}}
            for row in placement["entities"]:
                fields = contents[row["region"]]
                typ, identity = row["type"], row["entity"]
                if typ in (202, 216, 217, 223):
                    name = text(f"entity_{identity}_name")
                    if typ == 223:
                        name = "勇者雕像（" + name + "）"
                    fields[0].add(name)
                elif typ in (204, 221, 222):
                    # This requested category includes these six mechanism kinds;
                    # unrelated gates and puzzle parts retain their own records.
                    if typ == 221:
                        fields[1].add("幸运转盘")
                    elif typ == 222:
                        fields[1].add("个性石碑（" + text(f"entity_{identity}_name") + "）")
                    elif identity in (8620, 8621):
                        fields[1].add("位阶之门（" + text(f"entity_{identity}_name") + "）")
                    elif identity == 8622 or identity == 8638:
                        fields[1].add(text(f"entity_{identity}_name"))
                    elif identity in (*range(8623, 8628), *range(8633, 8638)):
                        fields[1].add("元素之门（" + text(f"entity_{identity}_name") + "）")
                elif typ in (601, 602, 603):
                    fields[2].add({601: "金矿石", 602: "铁矿石", 603: "砂矿石"}[typ])
                elif typ in (701, 702):
                    kind, values = gathering(row, placement)
                    products[kind].update(values)
                    fields[3].add(kind + "（" + "、".join(sorted(set(values.values()))) + "）")
            path = ROOT / f"docs/maps/map-{map_id}.md"
            original = path.read_bytes()
            page = original.decode("utf-8-sig").replace("\r\n", "\n")
            rendered = render(page, map_id, regions, contents, products, access)
            rendered_bytes = rendered.replace("\n", "\r\n" if b"\r\n" in original else "\n").encode("utf8")
            pages[path] = (original, rendered_bytes)
            outputs.append(dict(path=path.relative_to(ROOT).as_posix(), regions=len(regions),
                                selection_sha256=sha(selected_sections(rendered).encode("utf8"))))
            print(map_id, products)

    official = set(formats.sources.values())
    official.update(constructors.source_root / (name + ".cs") for name in constructors.sources
                    if (constructors.source_root / (name + ".cs")).exists())
    for name in ("LanguageUtils", "MapEntityWorldStageType", "ItemType", "RewardRuleInfoParser",
                 "MapGroupLocationCondition", "MapInfoWrap", "MapWorldLoEntityInfoWrap",
                 "EntityPositionInfo", "SpawnEntityLiteInfo", "MapRegionInfo", "SubRank", "Rank", "StoryStatus"):
        official.add(code / "common-source/Common" / (name + ".cs"))
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                 metadata=dict(path=metadata.relative_to(ROOT).as_posix(), sha256=sha(metadata.read_bytes())),
                 code=source.verify_code_files(sorted(official)), names=used_names, gathering_rules=used_rules,
                 access_conditions=used_conditions,
                 name_only_sites=name_only_sites,
                 tools={p: sha((ROOT / p).read_bytes()) for p in
                        ("scripts/prepare_map_region_content_documentation.py", "scripts/official_map_codec.py",
                         "scripts/official_ec_codec.py", "scripts/official_tables.py")},
                 outputs=outputs,
                 scope="Initial MapInfoWrap placements in documented mainline maps; distinct requested content kinds per region, "
                       "not quantities or live refresh results. Gathering names follow indexed entity reward rules and map group/tag. "
                       "Region levels and direct access conditions follow MapRegionInfo and recursively referenced conditions. "
                       "Server-rank/calendar gates are identified as cancelled under the existing offline policy. "
                       "No runtime assets, single-player decisions or migration completion status are changed.")
    raw_proof = (json.dumps(proof, ensure_ascii=False, indent=2) + "\n").encode("utf8")
    for path, (original, raw) in pages.items():
        if path.read_bytes() != original:
            raise ValueError("Concurrent documentation edit: " + str(path))
        if write:
            if original != raw:
                path.write_bytes(raw)
        elif original != raw:
            raise ValueError("Region content differs: " + str(path))
    if write:
        RECEIPT.write_bytes(raw_proof)
    elif json.loads(RECEIPT.read_bytes()) != proof:
        raise ValueError("Region content source receipt differs")
    print(f"Verified {len(outputs)} maps, {sum(r['regions'] for r in outputs)} regions.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    build(parser.parse_args().write)
