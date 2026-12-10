"""Extract current official alone-world preparation rules used by Map 14."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from official_apk import Apk
from official_tables import Constructors

OUTPUT = ROOT / "unity/Assets/Game/Resources/Map14/world-alone-preparation.json"
OUTPUT_META = Path(str(OUTPUT) + ".meta")
RECEIPT = ROOT / "assets/reference/official-map/map14-world-alone-preparation-source-manifest.json"
TASK_IDS = (7101, 7102, 7103, 7104)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_owned(path, data, prior_sha=None):
    if path.exists():
        current = path.read_bytes()
        unchanged = prior_sha is not None and prior_sha in (
            sha(current), sha(current.replace(b"\r\n", b"\n")))
        if current != data and not unchanged:
            raise ValueError("Refusing to overwrite changed Map 14 preparation output: " + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def text_payload(obj):
    value = obj.read().m_Script
    return value.encode("utf-8", "surrogateescape") if isinstance(value, str) else bytes(value)


def prepare():
    apk = Apk.current()
    code_root = apk.source.prepared_path / "official-code"
    constructors = Constructors(code_root)
    input_records = []

    def record(obj, name):
        raw = text_payload(obj)
        input_records.append(dict(name=name, source=apk.provenance(obj),
                                  payload_sha256=sha(raw), object_sha256=sha(obj.get_raw_data())))
        return raw

    map_obj, = [obj for obj in apk.objects("config_luban_map")
                if obj.type.name == "TextAsset" and obj.read().m_Name == "map_world_alone.g"]
    map_rows = constructors.table(record(map_obj, "MapWorldAloneInfo"), "TbMapWorldAloneInfo")
    alone, = [row for row in map_rows if row.get("AloneMapEntryId") == 15]
    if alone.get("TakGroupIdForPreparing") != 7101 \
            or alone.get("PrepareEndConditionId") != 115 \
            or alone.get("PreparingType") != 1 \
            or alone.get("PreparingDataParam") != "{Rank:'Gold',DayOffset:14,MinDurationS:0}":
        raise ValueError("Current Map 15 alone-world configuration differs from the confirmed rule")

    tables = {}
    for name, address, constructor in (
            ("task", "Assets/Config/Luban/task.g.bytes", "TbTaskInfo"),
            ("conditions", "Assets/Config/Luban/conditions.g.bytes", "TbConditionInfo")):
        obj = apk.asset("config_luban", address)
        tables[name] = constructors.table(record(obj, address), constructor)

    tasks = [row for row in tables["task"] if row.get("ClassId") in TASK_IDS]
    if [row.get("ClassId") for row in tasks] != list(TASK_IDS) \
            or any(row.get("GroupId") != 7101 or row.get("TaskType") != 23
                   or row.get("RepeatAccept") is not True or row.get("CompletedTimes") != 1
                   for row in tasks):
        raise ValueError("Current Map 15 preparation task rows differ from the confirmed rules")
    condition_row, = [row for row in tables["conditions"] if row.get("ClassId") == 115]
    condition = condition_row.get("Condition")
    if not condition or condition.get("_type") != "MapWorldActivedCondition" \
            or condition.get("MapClassId") != 15:
        raise ValueError("Current Map 15 preparation condition differs from the confirmed rule")

    output = {
        "mapClassId": 15,
        "aloneWorld": alone,
        "preparationRule": {"rank": 5, "dayOffset": 14, "minDurationS": 0},
        "prepareEndCondition": condition_row,
        "preparationTasks": tasks,
    }
    output_bytes = (json.dumps(output, ensure_ascii=False, sort_keys=True,
                               separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    meta = ("fileFormatVersion: 2\n"
            "guid: " + hashlib.sha256(b"zjcs-map14-world-alone-preparation").hexdigest()[:32] + "\n"
            "TextScriptImporter:\n  externalObjects: {}\n  userData:\n"
            "  assetBundleName:\n  assetBundleVariant:\n").encode("ascii")

    previous = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else None
    prior_outputs = {item["path"]: item["sha256"] for item in (previous or {}).get("outputs", [])}
    write_owned(OUTPUT, output_bytes, prior_outputs.get(OUTPUT.relative_to(ROOT).as_posix()))
    write_owned(OUTPUT_META, meta, prior_outputs.get(OUTPUT_META.relative_to(ROOT).as_posix()))

    code_manifest = apk.source.prepared_path / "code-manifest.json"
    receipt = dict(
        manifest=apk.version,
        operation="Decode the current MapWorldAloneInfo, daily task rows and active-map condition with their current official constructors.",
        code_manifest=dict(path=code_manifest.relative_to(ROOT).as_posix(), sha256=sha(code_manifest.read_bytes())),
        inputs=input_records,
        tools=[dict(path="scripts/prepare_unity_map14_world_alone_config.py",
                    sha256=sha(Path(__file__).read_bytes()))],
        outputs=[dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path.read_bytes()))
                 for path in (OUTPUT, OUTPUT_META)])
    receipt_bytes = (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    write_owned(RECEIPT, receipt_bytes,
                sha(RECEIPT.read_bytes()) if RECEIPT.exists() else None)
    print("Restored current Map 15 preparation config, condition 115 and", len(tasks), "daily task rows")


if __name__ == "__main__":
    prepare()
