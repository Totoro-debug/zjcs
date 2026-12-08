"""Stage the installed mainline hand-in UI from the current native hierarchy."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess

import map11_support_ui
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from map14_handin_ui_source import extract
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_map16_story_source import decode_localization
from UnityPy.classes.PPtr import PPtr

SOURCE = 'unity/Assets/Official/World/Mainline/HandIn/handin-ui.json'
CATALOG = 'unity/Assets/Game/Resources/World/Mainline/HandIn/catalog.json'
PREFAB = 'unity/Assets/Game/Resources/World/Mainline/HandIn/DialogHandInItemDialog.prefab'
ICON = 'unity/Assets/Game/Resources/World/Mainline/HandIn/ItemIconDefault.prefab'
EDITOR = 'unity/Assets/Game/Editor/OfficialMap11UiTools.Map14HandIn.cs'
ANIMATION = 'unity/Assets/Game/Editor/OfficialMap11UiTools.Map14HandInAnimation.cs'
LOADER = 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.HandIn.cs'
IMAGE_PROOF = 'assets/reference/official-map/current-mainline-handin-ui-images-source-manifest.json'
IMAGE_CATALOG_PROOF = 'assets/reference/official-map/current-handin-ui-image-catalogs-source-manifest.json'
AUDIO_PROOF = 'assets/reference/current-standalone-ui-audio-source-manifest.json'
CLIP_PROOF = 'assets/reference/current-remaining-normal-clips-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-mainline-handin-ui-source-manifest.json'
BLOOM_GUID = b'5fb27b7f468f97a461e99ee6fa0af5ba'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    return work


def without_bloom(data):
    pattern = rb'(?ms)^--- !u!114 &(-?\d+)\nMonoBehaviour:\n(?:(?!^--- !u!).)*?guid: ' + BLOOM_GUID + rb'(?:(?!^--- !u!).)*?(?=^--- !u!|\Z)'
    match, = list(re.finditer(pattern, data))
    identity = match.group(1)
    assert data.count(b'fileID: ' + identity + b'}') == 1
    result = data[:match.start()] + data[match.end():]
    line = b'  - component: {fileID: ' + identity + b'}\n'
    assert result.count(line) == 1
    return result.replace(line, b'')


def stage(work):
    work = checked(work)
    folder = work / 'current-mainline-handin-ui-stage'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        data = (ROOT / path).read_bytes()
        inputs[path] = sha(data)
        return data
    originals = {path: read(path) for path in (SOURCE, CATALOG, PREFAB, ICON, EDITOR, ANIMATION, LOADER)}
    for path in (SOURCE, CATALOG, PREFAB, ICON, EDITOR, ANIMATION, LOADER):
        read(path + '.meta')
    old = json.loads(originals[CATALOG])
    assert old == json.loads(originals[SOURCE]) and old['manifest'] == '884_156692'
    image_proof, image_catalog_proof, audio_proof, clip_proof = (json.loads(read(path)) for path in
        (IMAGE_PROOF, IMAGE_CATALOG_PROOF, AUDIO_PROOF, CLIP_PROOF))
    selected = OfficialSource()
    assert selected.version == image_proof['manifest'] == image_catalog_proof['manifest'] == audio_proof['manifest'] == clip_proof['manifest'] == '911_156995'
    assert selected.apk_sha256 == image_proof['apk_sha256'] == image_catalog_proof['apk_sha256'] == audio_proof['apk_sha256'] == clip_proof['apk_sha256']
    assert not image_proof['pending']
    assert image_proof['component_installation']['installed_sha256'] == sha(originals[SOURCE])
    catalog_binding, = [row for row in image_catalog_proof['component_installations'] if row['installed_path'] == CATALOG]
    assert catalog_binding['installed_sha256'] == sha(originals[CATALOG]) and catalog_binding['source_receipt'] == IMAGE_PROOF
    code_path = (selected.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == selected.version and code['apk_sha256'] == selected.apk_sha256
    managed = selected.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (selected.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    for path in ('official-source.json', 'scripts/prepare_current_mainline_handin_ui.py', 'scripts/map14_handin_ui_source.py',
                 'scripts/map11_support_ui.py', 'scripts/prepare_unity_map11_ui.py', 'scripts/official_animation.py',
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'scripts/prepare_map16_story_source.py', 'scripts/bind_current_unchanged_map14_prefab_graphs.py'):
        read(path)
    folder.mkdir()
    extracted = folder / 'extracted'
    extracted.mkdir()
    original_support = map11_support_ui.Map11SupportUi
    class CurrentSupport(original_support):
        def __init__(self, apk, schemas, sprite_root):
            super().__init__(apk, schemas, sprite_root, code_root=selected.prepared_path / 'official-code')
    map11_support_ui.Map11SupportUi = CurrentSupport
    try:
        with Apk.current() as apk:
            extract(extracted, apk=apk, schemas=CurrentSchemas(managed), localize=decode_localization,
                    audio_loader=lambda apk, output: {})
    finally:
        map11_support_ui.Map11SupportUi = original_support
    current = json.loads((extracted / 'handin-ui.json').read_bytes())
    assert current['manifest'] == selected.version
    before = {(p['key'], n['path']): n for p in old['panels'] for n in p['nodes']}
    after = {(p['key'], n['path']): n for p in current['panels'] for n in p['nodes']}
    assert before.keys() == after.keys()
    aliases = {}
    for key in before:
        previous, updated = before[key]['image_sprite_file'], after[key]['image_sprite_file']
        if previous or updated:
            assert previous and updated and (updated not in aliases or aliases[updated] == previous)
            aliases[updated] = previous
    assert len(aliases) == len(current['sprites']) == 19
    image_rows = {row['path']: row for row in image_proof['outputs']}
    existing_sprites = {row['uri']: row for row in old['sprites']}
    for row in current['sprites']:
        alias = aliases[row['uri']]
        previous = existing_sprites[alias]
        path = alias.removeprefix('res://')
        assert sha(read(path)) == row['sha256'] == image_rows[path]['sha256']
        assert sha(read(path + '.meta')) == image_rows[path]['meta_sha256']
        assert all(row[key] == previous[key] for key in ('width', 'height', 'border', 'pixelsPerUnit'))
    def rewrite(value):
        if isinstance(value, dict):
            return {aliases.get(key, key): rewrite(child) for key, child in value.items()}
        if isinstance(value, list):
            return [rewrite(child) for child in value]
        return aliases.get(value, value) if isinstance(value, str) else value
    updated = rewrite(current)
    for row in updated['sprites']:
        previous = existing_sprites[row['uri']]
        row.update(unityAssetPath=previous['unityAssetPath'], pivot=previous['pivot'])
    for key in before:
        prior, actual = copy.deepcopy(before[key]), copy.deepcopy(after[key])
        if key[1] == '/DialogHandInItemDialog/BgDialog1':
            prior['scripts'].remove('UIBloomGroup')
        for name in ('image_sprite_file', 'image_sprite_pivot'):
            prior.pop(name, None)
            actual.pop(name, None)
        assert prior == actual, ('Changed current node projection', key)
        node = next(n for p in updated['panels'] if p['key'] == key[0] for n in p['nodes'] if n['path'] == key[1])
        node['image_sprite_pivot'] = before[key]['image_sprite_pivot']
    old_components = {(r['panel'], r['path'], r['type']) for r in old['components']}
    new_components = {(r['panel'], r['path'], r['type']) for r in updated['components']}
    assert len(old_components) == 101 and len(new_components) == 100
    assert old_components - new_components == {('DialogHandInItemDialog', '/DialogHandInItemDialog/BgDialog1', 'UIBloomGroup')}
    assert not new_components - old_components
    for name in ('itemProgressEnoughColor', 'itemProgressLackColor', 'texts'):
        assert old[name] == updated[name]
    for name in ('shaderSha256', 'shaderName', 'floats', 'colors', 'keywords', 'variantKeywords'):
        assert old['grayMaterial'][name] == updated['grayMaterial'][name]
    updated['grayMaterial']['shaderPath'] = old['grayMaterial']['shaderPath']
    for name, row in old['audio'].items():
        path = 'unity/' + row['unityAssetPath']
        binding, = [value for value in audio_proof['outputs'] if value['path'] == path]
        assert sha(read(path)) == binding['sha256'] == row['sha256']
    clip = 'unity/Assets/Game/Resources/World/Mainline/HandIn/Normal.anim'
    binding, = [value for value in clip_proof['outputs'] if value['path'] == clip]
    assert sha(read(clip)) == binding['sha256']
    updated.update(mapClassId=0, audio=old['audio'], audioProof=old['audioProof'])
    payload = (json.dumps(updated, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    assert b'output/validation' not in payload and b'D:\\\\Desktop' not in payload
    old_gate = b'"Assets/Game/Resources/World/Mainline/HandIn", "884_156692", 0, 43, 101, 19)'
    new_gate = b'"Assets/Game/Resources/World/Mainline/HandIn", "911_156995", 0, 43, 100, 19)'
    assert originals[EDITOR].count(old_gate) == 1
    old_loader = b'localization.manifest != "884_156692"'
    new_loader = b'localization.manifest != "911_156995"'
    assert originals[LOADER].count(old_loader) == 1
    # The isolated project contains the exact tested validator patch. Require a
    # single, scoped change against the current repository before staging it.
    tested_animation = (work / 'source' / ANIMATION).read_bytes()
    old_animation = originals[ANIMATION].replace(b'\r\n', b'\n')
    before_keys = b'''                    if (curve == null || curve.length != keys.Length) throw new InvalidDataException("Original button animation keys differ.");
                    for (int k=0;k<keys.Length;k++)
                    { Near(curve.keys[k].time,keys[k]["time"]);Near(curve.keys[k].value,keys[k]["value"]);Near(curve.keys[k].inTangent,keys[k]["inTangent"]);Near(curve.keys[k].outTangent,keys[k]["outTangent"]); }'''
    after_keys = b'''                    if (curve == null) throw new InvalidDataException("Original button animation curve is missing.");
                    bool constantSpan = keys.Length == 1 && curve.length == 2
                        && Convert.ToSingle(keys[0]["time"], CultureInfo.InvariantCulture) == 0f
                        && Convert.ToSingle(keys[0]["inTangent"], CultureInfo.InvariantCulture) == 0f
                        && Convert.ToSingle(keys[0]["outTangent"], CultureInfo.InvariantCulture) == 0f;
                    if (curve.length != keys.Length && !constantSpan) throw new InvalidDataException("Original button animation keys differ.");
                    for (int k=0;k<keys.Length;k++)
                    { Near(curve.keys[k].time,keys[k]["time"]);Near(curve.keys[k].value,keys[k]["value"]);Near(curve.keys[k].inTangent,keys[k]["inTangent"]);Near(curve.keys[k].outTangent,keys[k]["outTangent"]); }
                    if (constantSpan)
                    { Near(curve.keys[1].time,clipRecord["duration"]);Near(curve.keys[1].value,keys[0]["value"]);Near(curve.keys[1].inTangent,0f);Near(curve.keys[1].outTangent,0f); }'''
    assert old_animation.count(before_keys) == 1
    assert old_animation.replace(before_keys, after_keys) == tested_animation.replace(b'\r\n', b'\n')
    with CurrentNativeApk(selected.prepared_path / 'native-conversion', selected.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        root = apk.asset('defaultpackage_assets_prefabs_ui_itemdetail.bundle', '/DialogHandInItemDialog.prefab')
        icon_config = apk.asset('scriptableconfig_modules_itemicon', '/ItemIconManagerConfig.asset')
        icon_fields = CurrentSchemas(managed).read(icon_config)
        icon = PPtr(**icon_fields['DefPrefab'], assetsfile=icon_config.assets_file).deref()
        native_graphs = {'DialogHandInItemDialog': dict(source=apk.provenance(root), objects=graph(root)),
                         'ItemIconDefault': dict(source=apk.provenance(icon), objects=graph(icon))}
    values = {SOURCE: payload, CATALOG: payload, PREFAB: without_bloom(originals[PREFAB]),
              EDITOR: originals[EDITOR].replace(old_gate, new_gate),
              ANIMATION: tested_animation.replace(b'\n', b'\r\n') if b'\r\n' in originals[ANIMATION] else tested_animation,
              LOADER: originals[LOADER].replace(old_loader, new_loader)}
    for path, data in values.items():
        tested = (work / 'source' / path).read_bytes()
        assert tested.replace(b'\r\n', b'\n') == data.replace(b'\r\n', b'\n'), ('Tested candidate differs', path)
    # The exact replay uses the retained related assets, including icon, audio,
    # material, controller and animation identities; do not install a result
    # against different dependencies.
    related = ROOT / 'unity/Assets/Game/Resources/World/Mainline/HandIn'
    for path in related.rglob('*'):
        if not path.is_file():
            continue
        name = path.relative_to(ROOT).as_posix()
        if name in (CATALOG, PREFAB):
            continue
        raw = read(name)
        assert (work / 'source' / name).read_bytes() == raw, ('Tested dependency differs', name)
    outputs = []
    for path, data in values.items():
        target = folder / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        outputs.append(dict(path=path, previous_sha256=sha(originals[path]), sha256=sha(data), meta_sha256=inputs[path + '.meta']))
    assert all(sha((ROOT / path).read_bytes()) == digest for path, digest in inputs.items())
    plan = dict(format=1, manifest=selected.version, apk_sha256=selected.apk_sha256, inputs=inputs,
        native_graphs=native_graphs, image_proof=IMAGE_PROOF, audio_proof=AUDIO_PROOF, clip_proof=CLIP_PROOF,
        outputs=outputs, format_changed=True,
        operation='Rebuild only the existing mainline hand-in projection from current original hierarchies. Preserve current image/audio aliases, remove the retired bloom component without changing other prefab object identities, and synchronize importer, animation comparison and localization gate. Runtime replay is required before installation.')
    (folder / 'plan.json').write_bytes((json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())
    print('Staged current mainline hand-in projection and native object graphs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work)
