"""Refresh installed text catalogs together with their native colors, mask and status settings."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records
from npc_travel_language import language
from official_source import ROOT, OfficialSource
from refresh_current_home_tip_graph_snapshots import formats
from refresh_current_home_tip_source_objects import encode, sha
from refresh_current_text_catalogs import current_missing_key_fallback, entries
from stage_current_npc_skeleton_data import schema_inputs
from UnityPy.classes.PPtr import PPtr

RECEIPT = 'assets/reference/current-compound-ui-text-catalogs-source-manifest.json'
ROADBLOCK = 'unity/Assets/Game/Resources/Map14/UI/roadblock-texts.json'
STATUS = 'unity/Assets/Official/Combat/StageStatusUI/Resources/Combat/StageStatusUI/texts.json'
HISTORY = {
    ROADBLOCK: 'assets/reference/npc-assistance/roadblock-source-manifest.json',
    STATUS: 'assets/reference/battle-hud/stage-status-native-source-manifest.json',
}


def object_path(obj):
    """Resolve an actual prefab object/component to its complete GameObject path."""
    go = obj if obj.type.name == 'GameObject' else obj.read(check_read=False).m_GameObject.deref()
    names = []
    while True:
        fields = go.read()
        names.append(fields.m_Name)
        transform, = [r.component.read() for r in fields.m_Component
            if r.component.deref().type.name in ('Transform', 'RectTransform')]
        if not transform.m_Father.path_id:
            return '/' + '/'.join(reversed(names))
        go = transform.m_Father.read().m_GameObject.deref()


def stage(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    source = OfficialSource()
    generator = Path(__file__).relative_to(ROOT).as_posix()
    generator_sha = sha(Path(__file__).read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent catalog input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    previous, catalogs, metadata, historical = {}, {}, {}, {}
    for path, receipt in HISTORY.items():
        previous[path] = read(path)
        metadata[path] = read(path + '.meta')
        catalogs[path] = json.loads(previous[path])
        document = json.loads(read(receipt))
        historical[path] = [dict(receipt=receipt, pointer=r[3], sha256=r[1]) for r in records(document)
            if r[0] == path and r[1] == sha(previous[path])]
        assert historical[path] and catalogs[path]['manifest'] != source.version
        entries(catalogs[path]['texts'])
    assert set(catalogs[ROADBLOCK]) == {'manifest', 'texts', 'conditionColors', 'mask'}
    assert set(catalogs[STATUS]) == {'manifest', 'texts', 'scaleStatusIds', 'popup'}
    mask_source = json.loads(read('unity/Assets/Official/Skills/skill-ui.json'))['popup_masks']['3']
    for path in ('unity/Assets/Game/Resources/Map11/UI/WorldCanvas.prefab',
                 'unity/Assets/Game/Resources/World/Mainline/ScreenBlur.mat'):
        read(path)
        read(path + '.meta')
    keys = {key for old in catalogs.values() for key, _ in entries(old['texts'])}
    texts, language_inputs = language(keys, source)
    missing = keys - texts.keys()
    if missing:
        for path, digest in current_missing_key_fallback(source).items():
            assert sha(read(path)) == digest
        for old in catalogs.values():
            assert all(value == key for key, value in entries(old['texts']) if key in missing)
        texts.update({key: key for key in missing})
    assert texts.keys() == keys and all(r['manifest'] == source.version for r in language_inputs.values())
    schemas = CurrentSchemas()
    for row in schema_inputs(source):
        assert sha(read(row['path'])) == row['sha256']
    new = deepcopy(catalogs)
    native_objects = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        def record(obj, fields):
            native_objects.append(dict(type=obj.type.name, source=apk.provenance(obj),
                object_sha256=sha(obj.get_raw_data()), projected_fields=fields))

        objects = {str(o.path_id): o for o in apk.objects(mask_source['source']['bundle'])}
        mask_go = objects[mask_source['source']['path_id']]
        assert mask_go.type.name == 'GameObject'
        full_path = '/WorldCanvas/' + mask_source['prefab_path']
        assert object_path(mask_go) == full_path
        mask, = [r.component.deref() for r in mask_go.read().m_Component
            if r.component.deref().type.name == 'MonoBehaviour'
            and r.component.deref().read(check_read=False).m_Script.read().m_ClassName == 'WindowBlurMask']
        fields = schemas.read(mask)
        assert fields['mMaskType'] == 3 and not fields['mMaskImg']['m_PathID']
        raw_image = PPtr(**fields['mImage'], assetsfile=mask.assets_file).deref()
        raw_fields = schemas.read(raw_image)
        assert raw_image.read(check_read=False).m_Script.read().m_ClassName == 'RawImage'
        assert str(raw_image.path_id) == mask_source['raw_image']['source']['path_id']
        mask_binding = dict(prefabResource=mask_source['prefab_resource'], prefabPath=mask_source['prefab_path'],
            blurMaterial=mask_source['blur_material'])
        for field, name in (('mBtn', 'buttonPath'), ('mImage', 'imagePath')):
            target = PPtr(**fields[field], assetsfile=mask.assets_file).deref()
            path = object_path(target)
            assert path == full_path or path.startswith(full_path + '/')
            assert path == mask_source['fields'][field]
            mask_binding[name] = path[len(full_path):].lstrip('/')
        mask_binding['uvRect'] = [raw_fields['m_UVRect'][axis] for axis in ('x', 'y', 'width', 'height')]
        assert mask_binding['uvRect'] == mask_source['raw_image']['m_UVRect']
        record(mask, {k: fields[k] for k in ('mMaskType', 'mBtn', 'mMaskImg', 'mImage')})
        record(raw_image, dict(m_UVRect=raw_fields['m_UVRect']))
        new[ROADBLOCK]['mask'] = deepcopy(mask_binding)
        new[STATUS]['popup']['mask'] = deepcopy(mask_binding)
        colors = apk.asset('scriptableconfig_modules_systemsetting', '/GlobalColors.asset')
        fields = schemas.read(colors)
        new[ROADBLOCK]['conditionColors'] = {name: fields[name] for name in ('EnoughColor', 'LackColor')}
        record(colors, new[ROADBLOCK]['conditionColors'])
        settings = apk.asset('scriptableconfig_modules_fight', '/FightSettings.asset')
        fields = schemas.read(settings)
        new[STATUS]['scaleStatusIds'] = [row['StatusId'] for row in fields['FightStageStatusDescTypes'] if row['Type'] == 1]
        record(settings, dict(FightStageStatusDescTypes=fields['FightStageStatusDescTypes']))
        popup, = [o for o in apk.objects('defaultpackage_assets_prefabs_ui_fight_stagestatus_fightstagestatusdialog.bundle')
            if o.type.name == 'MonoBehaviour' and o.read(check_read=False).m_Script.read().m_ClassName == 'PopupWindow']
        fields = schemas.read(popup)
        assert fields['mMaskType'] == 3
        new[STATUS]['popup'].update(maskType=fields['mMaskType'], closeByMask=bool(fields['mCloseByClickMask']))
        record(popup, {k: fields[k] for k in ('mMaskType', 'mCloseByClickMask')})
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    outputs = []
    for path, value in new.items():
        old = catalogs[path]
        value['manifest'] = source.version
        value['texts'] = [dict(row, **{'text' if 'text' in row else 'value': texts[row['key']]}) for row in old['texts']]
        assert formats({'catalog': dict(type=path, fields=old)}) == formats({'catalog': dict(type=path, fields=value)}), 'Changed catalog format requires Unity validation'
        payload = encode(value)
        if b'\r\n' in previous[path]:
            payload = payload.replace(b'\n', b'\r\n')
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        outputs.append(dict(path=path, previous_sha256=sha(previous[path]), sha256=sha(payload), meta_sha256=sha(metadata[path]),
            historical=historical[path], changed_texts=[key for key, value in entries(old['texts']) if value != texts[key]],
            format_change=False))
        inputs.pop(path)
    for helper in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                   'scripts/official_apk.py', 'scripts/official_unity_schema.py', 'scripts/npc_travel_language.py',
                   'scripts/official_bundle_reader.py', 'scripts/refresh_current_text_catalogs.py',
                   'scripts/refresh_current_home_tip_graph_snapshots.py', 'scripts/refresh_current_home_tip_source_objects.py',
                   'scripts/stage_current_npc_skeleton_data.py', 'scripts/inventory_resource_source_versions.py', generator):
        read(helper)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert inputs[generator] == generator_sha
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        native_objects=native_objects, language_inputs=language_inputs, missing_key_fallbacks=sorted(missing),
        schemas=schemas.records,
        operation='Replace only the two existing compound text catalogs. Preserve ordered existing text keys and record exact current Chinese entries or the verified current missing-key fallback. Derive condition colors, scale status IDs, popup flags and mask UV/target paths from their actual current native objects. Preserve existing local mask resource/material aliases after matching the current native hierarchy and target paths; their owning assets are separate migrations. Keep catalog field formats and Unity metadata; same-format direct replacement without runtime validation, unused conversion or old payload backups.')
    (work / 'compound-ui-text-catalogs-plan.json').write_bytes(encode(proof))
    print('Staged current compound text catalogs:', len(outputs), 'keys:', len(keys), 'changed:', sum(len(r['changed_texts']) for r in outputs), flush=True)


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    proof = json.loads((work / 'compound-ui-text-catalogs-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for row in proof['outputs']:
        path = row['path']
        assert not row['format_change'] and path not in dirty and path + '.meta' not in dirty
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((work / 'staged' / path).read_bytes()) == row['sha256']
    for row in proof['outputs']:
        (ROOT / row['path']).write_bytes((work / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current compound text catalogs:', len(proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work.resolve())
