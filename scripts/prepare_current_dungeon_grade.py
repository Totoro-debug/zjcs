"""Stage the current native grade prefab and its generic runtime binding."""
import argparse
import copy
import json
from pathlib import Path
import re
import yaml

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from prepare_current_partner_native import documents
from prepare_partner_card_native import PartnerCardBinding, Dumper, guid


def stage(work):
    work = work_directory(work)
    folder = work / 'current-dungeon-route'
    source = OfficialSource()
    recovery_path = work / 'current-dungeon-native/source-manifest.json'
    recovery = json.loads(recovery_path.read_bytes())
    if recovery['manifest'] != source.version or recovery['apk_sha256'] != source.apk_sha256:
        raise ValueError('Recover current native dungeon hierarchies first')
    selected, = [r for r in recovery['prefabs'] if r['name'] == 'DailyDungeonGradeItem']
    recovered = recovery_path.parent / selected['output']
    if identity(recovered)['sha256'] != selected['output_sha256']:
        raise ValueError('Current native grade hierarchy changed')
    data = json.loads(recovered.read_bytes())
    scripts = object.__new__(PartnerCardBinding)
    scripts.scripts = {}; scripts.class_ids = {}; scripts.script_sources = {}
    scripts.register_scripts()
    port = ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/WorldDailyDungeonGradeItem.cs'
    scripts.scripts['DailyDungeonGradeItem'] = dict(fileID=11500000, guid=guid(Path(str(port)+'.meta')), type=3)
    native = copy.deepcopy(data['documents'])
    for row in data['scripts']:
        name = '.'.join(filter(None, (row['namespace'], row['type'])))
        native[str(row['nativeFileID'])]['MonoBehaviour']['m_Script'] = scripts.scripts[name]
    image_path = ROOT / 'assets/reference/dungeon-ui/current-images-source-manifest.json'
    images = json.loads(image_path.read_bytes())
    if images['manifest'] != source.version:
        raise ValueError('Install the current native dungeon image catalog first')
    sprite_rows = {r['identity'].lower(): r for r in images['sprites']}
    font = ROOT / 'unity/Assets/Game/Resources/Combat/FZY4K-Dynamic.asset'
    font_guid = guid(Path(str(font)+'.meta'))
    font_docs = documents(font.read_text('utf-8-sig'))
    font_data, = [r['MonoBehaviour'] for r in font_docs.values() if 'MonoBehaviour' in r]
    font_material = dict(font_data['material'], guid=font_guid, type=2)
    pointers = {}; used_images = []
    for original, pointer in data['external'].items():
        if original.lower() in sprite_rows:
            row = sprite_rows[original.lower()]
            payload = ROOT / row['path']
            if identity(payload)['sha256'] != row['sha256']:
                raise ValueError('Current grade image changed')
            pointers[pointer['guid']] = dict(fileID=21300000, guid=row['guid'], type=2)
            used_images.append(dict(original=original, payload=identity(payload), guid=row['guid']))
        elif pointer['fileID'] == 11400000:
            pointers[pointer['guid']] = dict(fileID=11400000, guid=font_guid, type=2)
        elif pointer['fileID'] == 2100000:
            pointers[pointer['guid']] = font_material
        else:
            raise ValueError('Bind the additional current grade resource: ' + original)
    def replace(value):
        if isinstance(value, dict):
            if value.get('fileID') and value.get('guid') in pointers:
                return pointers[value['guid']]
            return {key: '' if item is None and key in ('m_Name', 'm_EditorClassIdentifier') else replace(item) for key, item in value.items()}
        if isinstance(value, list):
            return [replace(item) for item in value]
        return value
    native = replace(native)
    outputs = []
    def write(relative, raw):
        target = ROOT / relative; staged = folder / 'grade-staged' / relative
        staged.parent.mkdir(parents=True, exist_ok=True); staged.write_bytes(raw)
        outputs.append(dict(path=relative, previous=identity(target), staged=identity(staged)))
    prefab = 'unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonGradeItem.prefab'
    text = '%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
    from UnityPy.enums import ClassIDType
    for file_id, doc in native.items():
        text += '--- !u!' + str(int(getattr(ClassIDType, next(iter(doc))))) + ' &' + file_id + '\n'
        text += yaml.dump(doc, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=10000)
    write(prefab, text.replace('\r\n', '\n').replace('\n', '\r\n').encode())
    write(prefab + '.meta', (ROOT / (prefab + '.meta')).read_bytes())
    route_path = folder / 'bindings.json'
    route = json.loads(route_path.read_bytes())
    grade, = [r for r in route['prefabs'] if r['name'] == 'DailyDungeonGradeItem']
    if grade['manifest'] != source.version:
        raise ValueError('Stage current grade presentation fields first')
    binding_path = ROOT / 'unity/Assets/StreamingAssets/Dungeons/UI/official-bindings.json'
    binding = json.loads(binding_path.read_bytes())
    matches = [i for i, row in enumerate(binding['prefabs']) if row['name'] == grade['name']]
    index, = matches; binding['prefabs'][index] = grade
    write(binding_path.relative_to(ROOT).as_posix(), (json.dumps(binding, ensure_ascii=False, sort_keys=True, indent=2)+'\n').replace('\n','\r\n').encode())
    runtime = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonUiBindingRuntime.cs'
    text = runtime.read_text('utf-8-sig')
    changes = {
        'public string name; public PopupBinding popup;': 'public string name, manifest; public PopupBinding popup;',
        'Resources.Load<GameObject>("Dungeons/UI/884_156692/" + window.GradePrefab)': 'Resources.Load<GameObject>("Dungeons/UI/" + window.GradePrefab)',
        'var view = item.AddComponent<WorldDailyDungeonGradeItem>();': 'var view = item.GetComponent<WorldDailyDungeonGradeItem>() ?? item.AddComponent<WorldDailyDungeonGradeItem>();',
    }
    for before, after in changes.items():
        if text.count(before) != 1:
            raise ValueError('Review the current grade runtime binding: ' + before)
        text = text.replace(before, after)
    anchor = '            TMP_FontAsset dungeonFont = null;'
    if text.count(anchor) != 1:
        raise ValueError('Review the grade source guard insertion')
    text = text.replace(anchor, '            if (prefabName == "DailyDungeonGradeItem" && binding.manifest != "911_156995")\n'
        '                throw new InvalidDataException("Current native dungeon grade bindings are missing.");\n\n' + anchor)
    write(runtime.relative_to(ROOT).as_posix(), text.replace('\r\n','\n').replace('\n','\r\n').encode())
    original_code = source.prepared_path / 'official-code/client-source/DailyDungeonGradeItem.cs'
    source.verify_code_files([original_code])
    retired = [ROOT / ('unity/Assets/Game/Resources/Dungeons/UI/884_156692/DailyDungeonGradeItem.prefab'+suffix) for suffix in ('','.meta')]
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, recovery=identity(recovery_path), selection=selected,
        recovered=identity(recovered), images=used_images, current_fields=identity(route_path), original_code=identity(original_code),
        runtime_port=identity(port), shared_language_font_meta=identity(Path(str(font)+'.meta')),
        scripts={name: scripts.script_sources[name] for name in ('UnityEngine.UI.Image','TMPro.TextMeshProUGUI','MultiLanguageText')},
        generator=identity(Path(__file__).resolve()), outputs=outputs, retire=[identity(p) for p in retired],
        scope='Current native grade hierarchy and serialized component/image references staged. The shared language font is bound to its existing local asset. Actual route flow and installation remain pending.')
    (folder / 'grade-source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('Staged current native grade prefab, generic resource path and current source guard.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work.resolve())
