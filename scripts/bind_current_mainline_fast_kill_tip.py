"""Bind existing mainline fast-kill tips and monster slots to current sources."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from UnityPy.classes import PPtr
from bind_current_map14_environment_prefabs import hierarchy
from current_battle_entity_views import current_battle_schemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_native_yaml_verification import documents
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/official-map/mainline-fast-kill-tip-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-mainline-fast-kill-tip-source-manifest.json'
CATALOG = 'unity/Assets/Game/Resources/World/Mainline/fast-kill-tip.asset'
RADAR = 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.FastKillRadar.cs'
EDITOR = 'unity/Assets/Game/Editor/MainlineMapModuleValidation.cs'
SLOT_BUNDLE = 'defaultpackage_assets_prefabs_map_common_entitydisplaysworldmonster.bundle'
UI_BUNDLE = 'defaultpackage_assets_prefabs_map_common_entityui.bundle'


def paths(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    return work / 'current-mainline-fast-kill-tip-stage'


def stage(work):
    folder = paths(work)
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(name, *, shared=False):
        name = Path(name).as_posix()
        assert shared or name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    for row in history['outputs'] + history['dependencies']:
        assert sha(read(row['path'])) == row['sha256'], row['path']
    old = read(CATALOG)
    raw_radar = read(RADAR)
    raw_editor = read(EDITOR, shared=True)
    assert old.count(b"Manifest: '884_156692'") == 1
    assert raw_radar.count(b'catalog.Manifest != "884_156692"') == 1
    assert raw_editor.count(b'catalog.Manifest != "884_156692"') == 1
    doc, = documents(old.decode('utf8').replace('\r\n', '\n')).values()
    existing = {str(row['ModelName']): row for row in doc[1]['Slots']}
    assert len(existing) == len(doc[1]['Slots']) == 19
    source = OfficialSource()
    assert source.version == '911_156995'
    schemas, schema_inputs, schema_tools = current_battle_schemas()
    animation_module = Path('D:/Tool/Unity/Editor/Data/Managed/UnityEngine/UnityEngine.AnimationModule.dll')
    animation_hash = sha(animation_module.read_bytes())
    schemas.generator.load_dll(animation_module.read_bytes())
    objects, slots = [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        for bundle in sorted({row['bundle'] for row in history['inputs']}):
            rows = [row for row in history['inputs'] if row['bundle'] == bundle]
            current = {str(obj.path_id): obj for obj in apk.objects(bundle)}
            for row in rows:
                obj = current[str(row['path_id'])]
                digest = sha(obj.get_raw_data())
                if digest != row['payload_sha256']:
                    assert bundle == SLOT_BUNDLE and obj.type.name == 'MonoBehaviour'
                objects.append(dict(old=row, current=apk.provenance(obj), type=obj.type.name,
                                    sha256=digest, identical=digest == row['payload_sha256']))
        expected_ui = {row['path_id'] for row in history['inputs'] if row['bundle'] == UI_BUNDLE}
        actual_ui = {}
        for name in ('StageFastKillTip', 'StageCombinate'):
            root = apk.asset(UI_BUNDLE, '/' + name + '.prefab')
            actual_ui.update(hierarchy(root))
        assert set(actual_ui) == expected_ui
        for asset_path, pointer in apk.container(SLOT_BUNDLE):
            model = Path(asset_path).stem.removesuffix('_view')
            if not asset_path.endswith('_view.prefab') or model not in existing:
                continue
            display = pointer.deref()
            if display.type.name != 'GameObject':
                continue
            for component in display.read().m_Component:
                driver = component.component.deref()
                if driver.type.name != 'MonoBehaviour':
                    continue
                data = schemas.read(driver)
                for ref in data.get('references', {}).get('RefIds', []):
                    if ref['type']['class'] != 'ECMapControllerEntityRadarSupportView':
                        continue
                    radar = ref['data']
                    if radar['mRadarTipPrefab']['m_PathID'] != -8295975784239242397:
                        continue
                    chain, chain_sources = [], []
                    transform = PPtr(**radar['mRadarEffectSlot'], assetsfile=driver.assets_file).deref() if radar['mRadarEffectSlot']['m_PathID'] else None
                    while transform is not None:
                        tree = transform.read_typetree()
                        chain.insert(0, dict(Position=tree['m_LocalPosition'], Rotation=tree['m_LocalRotation'], Scale=tree['m_LocalScale']))
                        chain_sources.insert(0, dict(source=apk.provenance(transform), sha256=sha(transform.get_raw_data())))
                        transform = PPtr(**tree['m_Father'], assetsfile=transform.assets_file).deref() if tree['m_Father']['m_PathID'] else None
                    assert model not in slots
                    value = dict(ModelName=model, Transforms=chain)
                    assert value == existing[model], model
                    slots[model] = dict(value=value, driver=apk.provenance(driver),
                                        driver_sha256=sha(driver.get_raw_data()), references=radar,
                                        transforms=chain_sources)
        assert slots.keys() == existing.keys()
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'scripts/current_component_schemas.py', 'scripts/current_battle_entity_views.py',
                 'scripts/prepare_mainline_fast_kill_tip.py', Path(__file__).relative_to(ROOT)):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    replacements = {
        CATALOG: old.replace(b"Manifest: '884_156692'", b"Manifest: '911_156995'"),
        RADAR: raw_radar.replace(b'catalog.Manifest != "884_156692"', b'catalog.Manifest != "911_156995"'),
        EDITOR: raw_editor.replace(b'catalog.Manifest != "884_156692"', b'catalog.Manifest != "911_156995"'),
    }
    outputs = []
    for index, (path, data) in enumerate(replacements.items()):
        (folder / str(index)).write_bytes(data)
        row = dict(path=path, stage=str(index), before=inputs[path], sha256=sha(data))
        if path == EDITOR:
            base = subprocess.check_output(['git', 'show', 'HEAD:' + EDITOR], cwd=ROOT)
            token = b'catalog.Manifest != "884_156692"'
            assert base.count(token) == 1
            row['committed_before'] = sha(base)
            row['committed_sha256'] = sha(base.replace(token, b'catalog.Manifest != "911_156995"'))
            row['scope'] = 'Only the fast-kill catalog guard; preserve unrelated working-tree edits.'
        outputs.append(row)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
                objects=objects, slots=slots, schema_inputs=schema_inputs, schema_tools=schema_tools,
                animation_module=dict(path=animation_module.as_posix(), sha256=animation_hash), schemas=schemas.records,
                operation='Keep existing native prefabs, clips, sprite and imported slot format. Compare complete current tip hierarchies and every existing selected radar slot against the installed projection; update only the source marker and its consumer guards. Other dependencies keep their own provenance.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged current source binding for 19 existing fast-kill slots.')


def install(work):
    folder = paths(work)
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert source.version == plan['manifest'] and source.apk_sha256 == plan['apk_sha256']
    assert not (ROOT / RECEIPT).exists()
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs']:
        data = (folder / row['stage']).read_bytes()
        assert sha(data) == row['sha256'] and sha((ROOT / row['path']).read_bytes()) == row['before']
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((folder / row['stage']).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Bound current mainline fast-kill tip source.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
