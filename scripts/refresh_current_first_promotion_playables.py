"""Refresh only existing first-promotion graphs from the current native conversion."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import uuid

from bind_current_map14_environment_prefabs import hierarchy
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import sha, encode
from refresh_current_weapon_meshes import same_format

HISTORY = 'assets/reference/battle-animation/first-promotion-status-assets-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-first-promotion-existing-playables-source-manifest.json'
PREFIX = 'unity/Assets/Official/Combat/FirstPromotionStatuses/Resources/Combat/FirstPromotionStatuses/'
GUID = re.compile(r'guid: ([a-f0-9]{32})')
SCRIPT = re.compile(r'm_Script: \{fileID: (-?\d+), guid: [a-f0-9]{32}, type: \d+\}')
BUILTINS = {'0000000000000000e000000000000000', '0000000000000000f000000000000000'}


def same_unity_format(before, after, location=''):
    # A null/non-null PPtr and variable array lengths are values in the same
    # Unity field format. GUID keys inside Sprite RenderDataKey are map data.
    if isinstance(before, dict) and isinstance(after, dict):
        if 'fileID' in before and 'fileID' in after:
            assert set(before) <= {'fileID','guid','type'} and set(after) <= {'fileID','guid','type'}, location
            return
        if any(location.endswith('/m_SavedProperties/'+name) for name in ('m_Colors','m_Floats','m_Ints','m_TexEnvs')):
            if before and after:
                for value in after.values():
                    same_unity_format(next(iter(before.values())), value, location+'/*')
            return
        if location.endswith('/m_RenderDataKey'):
            assert len(before) == len(after) == 1, location
            assert all(re.fullmatch('[a-f0-9]{32}', key) for key in (*before, *after)), location
            return
        assert before.keys() == after.keys(), ('field schema', location)
        for key in before:
            if key == 'serializedVersion':
                assert before[key] == after[key], ('serialization version', location)
            same_unity_format(before[key], after[key], location+'/'+str(key))
    elif isinstance(before, list) and isinstance(after, list):
        if before and after:
            for value in after:
                same_unity_format(before[0], value, location+'/*')
    else:
        if (before is None or after is None) and not isinstance(before,(dict,list)) and not isinstance(after,(dict,list)):
            # Empty engine text/blob values have a null YAML scalar; the engine
            # field type and serialization version still define their format.
            if any('/'+kind+'/' in location for kind in ('AnimationClip','Shader','Sprite','Mesh','Material')):
                return
        if location.endswith(('/m_IndexBuffer','/_typelessdata')):
            assert all(re.fullmatch('[a-fA-F0-9]*',str(v)) for v in (before,after)), location
            return
        assert (isinstance(before,(int,float)) and isinstance(after,(int,float))) or type(before)==type(after) or (before in (None,'') and after in (None,'')), ('scalar format',location,type(before).__name__,type(after).__name__)


def refresh(work, install=False, receipt=RECEIPT, sprites=False):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert receipt.startswith('assets/reference/battle-animation/') and receipt.endswith('-source-manifest.json')
    assert not (ROOT / receipt).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = {}
    dirty.discard('scripts/refresh_current_first_promotion_playables.py')
    dirty.discard('scripts/current_first_promotion_dependency_closure.py')

    def read(path):
        path = Path(path).relative_to(ROOT).as_posix() if Path(path).is_absolute() else Path(path).as_posix()
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    old_outputs = {r['path']: r['sha256'] for r in history['outputs']}
    current_prefabs = set()
    prior_dependencies = []
    status_receipt = None
    for name in ('current-first-promotion-status-view-hierarchies', 'current-first-promotion-shield-status-views', 'current-first-promotion-rebound-status-view'):
        proof = json.loads(read('assets/reference/battle-animation/' + name + '-source-manifest.json'))
        assert proof['manifest'] == source.version and proof['validation']['completed']
        for row in proof['outputs']:
            assert sha(read(row['path'])) == row['sha256']
            current_prefabs.add(row['path'])
    selected = [p for p in old_outputs if p.endswith('.prefab') and p not in current_prefabs]
    assert len(selected) == 45
    if receipt != RECEIPT:
        prior = json.loads(read(RECEIPT))
        assert prior['manifest'] == source.version
        for row in prior['outputs']:
            assert sha(read(row['path'])) == row['sha256']
            current_prefabs.add(row['path'])
        selected = [p for p in selected if p not in current_prefabs]
        assert len(selected) == 12
        sprite_receipt = 'assets/reference/battle-animation/current-first-promotion-sprite-playables-source-manifest.json'
        if receipt != sprite_receipt and (ROOT/sprite_receipt).exists():
            prior_sprite = json.loads(read(sprite_receipt))
            assert prior_sprite['manifest'] == source.version
            for row in prior_sprite['outputs']:
                assert sha(read(row['path'])) == row['sha256']
                current_prefabs.add(row['path'])
            prior_dependencies = prior_sprite['required_dependencies']
            selected = [p for p in selected if p not in current_prefabs]
            assert len(selected) == 5
    cache = source.prepared_path / 'native-conversion'
    export = cache / 'native-export'
    assets = export / 'ExportedProject/Assets'
    export_receipt = cache / 'native-export-source-manifest.json'
    conversion = json.loads(read(export_receipt))
    assert conversion['manifest'] == source.version
    code = json.loads(read(source.prepared_path / 'code-manifest.json'))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    assert conversion['input_manifest_sha256'] == sha(read(cache / 'source-manifest.json'))
    # Source-package flattening rewrites manifest paths. Authenticate the exact
    # exporter type descriptors themselves instead of accepting a stale path hash.
    for dependency in conversion['type_dependencies']:
        assert sha(read(cache / dependency['output'])) == dependency['sha256'], dependency['output']
    verified = {r['path']: r['sha256'] for r in conversion['outputs']}

    def converted(path):
        raw = read(path)
        assert sha(raw) == verified[path.relative_to(export).as_posix()], path
        return raw

    # Match historical source paths to current converted paths, then retain the
    # existing destination GUIDs. The official exporter adapts sprite meshes,
    # particle coordinates and UV animation; raw APK fields must not undo that.
    replacements, paths, targets = {}, {}, {}
    required_meshes = {}
    for row in history['native_inputs']:
        relative = row['path'].split('/ExportedProject/Assets/')[1]
        if not relative.endswith('.meta'):
            continue
        src = assets / relative[:-5]
        target = Path(PREFIX + relative[:-5])
        if target.suffix == '.png':
            target = target.with_name(target.stem + '.texture.asset')
        elif '/Shaders/' in '/' + relative:
            target = Path('unity/Assets/Game/Runtime/Presentation/Combat/Shaders/FirstPromotionStatus_' + target.stem + '.shader')
        if not (ROOT / target).exists():
            continue
        meta = Path(str(src) + '.meta')
        if not meta.exists():
            continue
        original = GUID.search(converted(meta).decode('utf-8-sig'))[1]
        local = GUID.search(read(str(target) + '.meta').decode('utf-8-sig'))[1]
        replacements[original] = local
        paths[original] = target.as_posix()
        targets[src] = target.as_posix()
    for row in prior_dependencies:
        assert sha(read(row['path'])) == row['sha256'] and sha(read(row['path']+'.meta')) == row['meta_sha256']
        src = ROOT/row['converted']['path']
        assert sha(converted(src)) == row['converted']['sha256']
        original = GUID.search(converted(Path(str(src)+'.meta')).decode('utf-8-sig'))[1]
        replacements[original] = GUID.search(read(row['path']+'.meta').decode('utf-8-sig'))[1]
        paths[original] = row['path']; targets[src] = row['path']
    scripts = {}
    for row in history['application']:
        target = row['migrated']['path']
        read(target)
        scripts[row['file_id']] = GUID.search(read(row['migrated_meta']['path']).decode('utf-8-sig'))[1]
    # Current generated meshes can have new GUIDs even at an unchanged source
    # path. Resolve only GUIDs actually referenced by these installed graphs.
    needed = set()
    texts = {}
    for path in selected:
        src = assets / path.removeprefix(PREFIX)
        text = converted(src).decode('utf-8-sig')
        texts[path] = text
        needed.update(GUID.findall(SCRIPT.sub('', text)))
    mesh_aliases = {}
    for src, target in targets.items():
        if not target.endswith('.asset') or '/models/' not in target and '/textures_gen_meshes/' not in target:
            continue
        raw = read(target)
        if not re.search(rb'(?m)^--- !u!43 ', raw):
            continue
        parsed = documents(raw.decode('utf-8-sig'))
        if len(parsed) == 1:
            mesh = next(iter(parsed.values()))
            mesh_aliases.setdefault(sha(encode(mesh)), []).append(target)
    unresolved = needed - replacements.keys() - BUILTINS
    if unresolved:
        scan = subprocess.run(['rg', '--hidden', '--no-ignore', '--with-filename', '--no-heading', '--color', 'never', '--glob', '*.meta',
            '^guid: (' + '|'.join(sorted(unresolved)) + ')\r?$', *[str(assets / name) for name in ('Effect', 'Mesh', 'Meshes') if (assets / name).is_dir()]], capture_output=True, text=True, check=False)
        assert scan.returncode in (0, 1), scan.stderr
        print('Resolved export metadata rows:', len(scan.stdout.splitlines()), flush=True)
        for line in scan.stdout.splitlines():
            filename, guid = line.rsplit(':guid: ', 1)
            src = Path(filename[:-5])
            target = targets.get(src)
            if target is None and src.suffix == '.asset':
                raw = converted(src)
                if re.search(rb'(?m)^--- !u!43 ', raw):
                    parsed = documents(raw.decode('utf-8-sig'))
                    if len(parsed) == 1:
                        candidates = mesh_aliases.get(sha(encode(next(iter(parsed.values())))), [])
                        if candidates:
                            target = sorted(candidates)[0]
                        else:
                            target = PREFIX + src.relative_to(assets).as_posix()
                            if (ROOT/target).exists():
                                target = None
                            else:
                                template = next(iter(mesh_aliases.values()))[0]
                                template_mesh = next(iter(documents(read(template).decode('utf-8-sig')).values()))
                                try:
                                    same_format(template_mesh, next(iter(parsed.values())))
                                except AssertionError as error:
                                    print('Mesh format needs validation:', src.name, str(error), flush=True)
                                    target = None
                                if target:
                                    local_guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs/profession/character-resource/' + target).hex
                                    required_meshes[guid.strip()] = dict(path=target, sha256=sha(raw), payload=raw,
                                        meta_sha256=sha(('fileFormatVersion: 2\nguid: ' + local_guid + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 4300000\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()),
                                        meta=('fileFormatVersion: 2\nguid: ' + local_guid + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 4300000\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode(),
                                        guid=local_guid, converted=dict(path=src.relative_to(ROOT).as_posix(), sha256=sha(raw)),
                                        format_template=dict(path=template, sha256=sha(read(template))))
                                    replacements[guid.strip()] = local_guid
                                    paths[guid.strip()] = target
                                    continue
            if target:
                converted(Path(filename))
                replacements[guid.strip()] = GUID.search(read(target + '.meta').decode('utf-8-sig'))[1]
                paths[guid.strip()] = target
    if sprites:
        sprite_template = 'unity/Assets/Official/Combat/HeavenlyRainGraphs/Resources/Combat/HeavenlyRainGraphs/Effect/textures/Fx_WuTi_279_F 1.asset'
        template_raw = read(sprite_template)
        assert re.search(rb'(?m)^--- !u!213 ', template_raw)
        template = next(iter(documents(template_raw.decode('utf-8-sig')).values()))
        for line in scan.stdout.splitlines():
            filename, guid = line.rsplit(':guid: ', 1)
            guid = guid.strip()
            if guid in replacements:
                continue
            src = Path(filename[:-5]); raw = converted(src)
            if not re.search(rb'(?m)^--- !u!213 ', raw):
                continue
            converted(Path(filename))
            text = raw.decode('utf-8-sig')
            sprite_guids = set(GUID.findall(text))
            if not sprite_guids <= replacements.keys() | BUILTINS:
                print('Sprite needs a current texture binding:', src.name, sorted(sprite_guids-replacements.keys()-BUILTINS), flush=True)
                continue
            text = GUID.sub(lambda m:'guid: '+replacements.get(m[1],m[1]), text)
            texture_guids = {v for k,v in replacements.items() if paths[k].endswith('.texture.asset')}
            text = re.sub(r'\{fileID: 2800000, guid: ([a-f0-9]{32}), type: 3\}', lambda m:m[0].replace('type: 3','type: 2') if m[1] in texture_guids else m[0], text)
            parsed = documents(text)
            assert len(parsed) == 1
            same_unity_format(template, next(iter(parsed.values())))
            target = PREFIX + src.relative_to(assets).as_posix()
            assert not (ROOT/target).exists(), target
            local_guid = uuid.uuid5(uuid.NAMESPACE_URL,'zjcs/profession/character-resource/'+target).hex
            payload = text.replace('\r\n','\n').encode()
            meta = ('fileFormatVersion: 2\nguid: '+local_guid+'\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 21300000\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
            required_meshes[guid] = dict(path=target,sha256=sha(payload),payload=payload,meta=meta,meta_sha256=sha(meta),guid=local_guid,
                converted=dict(path=src.relative_to(ROOT).as_posix(),sha256=sha(raw)),format_template=dict(path=sprite_template,sha256=sha(template_raw)),
                dependencies=[dict(path=paths[g],sha256=sha(read(paths[g])),meta_sha256=sha(read(paths[g]+'.meta'))) for g in sorted(sprite_guids-BUILTINS)])
            replacements[guid] = local_guid; paths[guid] = target
    if sprites and len(selected) == 5:
        from current_first_promotion_dependency_closure import bind as bind_remainder
        bind_remainder(assets,texts,replacements,paths,required_meshes,read,converted,PREFIX,same_unity_format)
        read('scripts/current_first_promotion_dependency_closure.py')
    print('Mesh bindings:', len(required_meshes), 'new required,', len(replacements), 'total', flush=True)
    def dependency(guid):
        if guid in required_meshes:
            return {k:v for k,v in required_meshes[guid].items() if k not in ('payload','meta')}
        return dict(export_guid=guid, path=paths[guid], guid=replacements[guid], sha256=sha(read(paths[guid])), meta_sha256=sha(read(paths[guid]+'.meta')))

    outputs, pending = [], []
    with CurrentNativeApk(cache, source.version) as apk:
        for ordinal, path in enumerate(selected, 1):
            text = texts[path]
            unknown = set(GUID.findall(SCRIPT.sub('', text))) - replacements.keys() - BUILTINS
            if unknown:
                pending.append(dict(path=path, unresolved_guids=sorted(unknown)))
                continue
            raw = read(path)
            assert sha(raw) == old_outputs[path] or sha(raw.replace(b'\r\n', b'\n')) == old_outputs[path], path
            src = assets / path.removeprefix(PREFIX)
            native_meta = converted(Path(str(src) + '.meta')).decode('utf-8-sig')
            bundle_match = re.search(r'(?m)^  assetBundleName: ([^\r\n]+)', native_meta)
            source_reference = None
            if bundle_match is None:
                assert src.stem == 'playable_AirCombo', src
                from current_component_schemas import CurrentSchemas
                from UnityPy.classes.PPtr import PPtr
                owner_proof = 'assets/reference/battle-animation/current-first-promotion-status-view-hierarchies-source-manifest.json'
                row = next(r for r in json.loads(read(owner_proof))['outputs'] if r['id']==24269)
                assert sha(read(row['path'])) == row['sha256']
                owner = next(o for o in apk.objects(row['source']['bundle']) if str(o.path_id)=='3601914122074454369')
                fields = CurrentSchemas().read(owner)
                root = PPtr(**fields['myPlayablePrefab'],assetsfile=owner.assets_file).deref()
                assert root.type.name=='GameObject' and root.read().m_Name==src.stem
                local_guid = GUID.search(read(path+'.meta').decode('utf-8-sig'))[1]
                local_documents = documents(read(row['path']).decode('utf-8-sig'))
                assert any(body.get('MonoBehaviour',{}).get('myPlayablePrefab',{}).get('guid')==local_guid for body in local_documents.values())
                source_reference = dict(receipt=owner_proof,owner=apk.provenance(owner),owner_sha256=sha(owner.get_raw_data()),field='myPlayablePrefab',local_guid=local_guid)
            else:
                bundle = bundle_match[1].strip() + '.bundle'
                roots = [o for o in apk.objects(bundle) if o.type.name == 'GameObject' and o.read().m_Name == src.stem]
                assert len(roots) == 1, (path, len(roots))
                root = roots[0]
            script_ids = sorted(set(int(v) for v in SCRIPT.findall(text)))
            assert set(script_ids) <= scripts.keys(), (path, script_ids)
            text = SCRIPT.sub(lambda m: 'm_Script: {fileID: 11500000, guid: ' + scripts[int(m[1])] + ', type: 3}', text)
            text = re.sub(r'\{fileID: 0, guid: [0-9a-f]{32}, type: \d+\}', '{fileID: 0}', text)
            text = GUID.sub(lambda m: 'guid: ' + replacements.get(m[1], m[1]), text)
            # Texture assets and shaders retain their established importer type.
            textures = {v for k,v in replacements.items() if paths[k].endswith('.texture.asset')}
            text = re.sub(r'\{fileID: 2800000, guid: ([a-f0-9]{32}), type: 3\}', lambda m: m[0].replace('type: 3', 'type: 2') if m[1] in textures else m[0], text)
            before, after = documents(raw.decode('utf-8-sig')), documents(text)
            native_objects = hierarchy(root)
            ids = {}
            local_root, = [key for key,body in after.items() if 'GameObject' in body and body['GameObject']['m_Name'] == src.stem]
            def bind(go, local_id):
                ids[str(go.path_id)] = local_id
                native_components = [r.component.deref() for r in go.read().m_Component]
                local_components = after[local_id]['GameObject']['m_Component']
                assert len(native_components) == len(local_components), path
                for component, entry in zip(native_components, local_components):
                    dest = entry['component']['fileID']
                    assert list(after[dest]) == [component.type.name], (path, dest)
                    ids[str(component.path_id)] = dest
                    if component.type.name in ('Transform','RectTransform'):
                        native_children = component.read().m_Children
                        local_children = after[dest][component.type.name]['m_Children']
                        assert len(native_children) == len(local_children), path
                        for child, local_child in zip(native_children, local_children):
                            native_child = child.read().m_GameObject.deref()
                            local_child_id = after[local_child['fileID']][component.type.name]['m_GameObject']['fileID']
                            bind(native_child, local_child_id)
            bind(root, local_root)
            assert set(ids) == set(native_objects) and set(ids.values()) == set(after), (path, 'complete hierarchy')
            for pid, obj in native_objects.items():
                assert list(after[ids[pid]]) == [obj.type.name], (path, pid, obj.type.name)
                if obj.type.name == 'MonoBehaviour':
                    native_script = obj.read(check_read=False).m_Script.read()
                    local_guid = after[ids[pid]]['MonoBehaviour']['m_Script']['guid']
                    aliases = [r for r in history['application'] if scripts[r['file_id']] == local_guid]
                    assert any(Path(r['migrated']['path']).stem == native_script.m_ClassName for r in aliases), (path, pid, native_script.m_ClassName)
            assert before.keys() == after.keys(), path
            try:
                same_unity_format(before, after)
            except AssertionError as error:
                pending.append(dict(path=path, format_change=str(error)))
                continue
            # Preserve the exact old bytes for an identical converted result.
            payload = raw if before == after else text.replace('\r\n', '\n').encode()
            if b'\r\n' in raw and payload is not raw:
                payload = payload.replace(b'\n', b'\r\n')
            dest = work / 'staged' / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(payload)
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(read(path + '.meta')),
                converted=dict(path=src.relative_to(ROOT).as_posix(), sha256=sha(converted(src))),
                source=apk.provenance(root), object_sha256=sha(root.get_raw_data()),
                source_meta=dict(path=Path(str(src) + '.meta').relative_to(ROOT).as_posix(), sha256=sha(converted(Path(str(src) + '.meta')))),
                source_reference=source_reference, local_ids=ids, script_ids=script_ids, dependencies=[dependency(g) for g in sorted(needed & paths.keys()) if g in GUID.findall(SCRIPT.sub('', texts[path]))],
                format='Same complete Unity object IDs, class/field schemas and serialization versions; current converted particle/sprite adaptation retained. Variable curve-key counts retain the same curve format.', staged=dest.relative_to(ROOT).as_posix()))
            inputs.pop(path)
            print('Staged', ordinal, '/', len(selected), src.stem, flush=True)
        read(apk.native_union_identity['path'])
    used_paths = {r['path'] for row in outputs for r in row['dependencies']}
    while True:
        expanded = used_paths | {d['path'] for row in required_meshes.values() if row['path'] in used_paths for d in row.get('dependencies',[])}
        if expanded == used_paths: break
        used_paths = expanded
    required = []
    for mesh in required_meshes.values():
        if mesh['path'] not in used_paths:
            continue
        dest = work/'staged'/mesh['path']
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(mesh['payload'])
        Path(str(dest)+'.meta').write_bytes(mesh['meta'])
        required.append({k:v for k,v in mesh.items() if k not in ('payload','meta')})
    read('scripts/refresh_current_first_promotion_playables.py')
    for path,digest in inputs.items():
        assert sha((ROOT/path).read_bytes()) == digest, path
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs, required_dependencies=required, pending=pending,
        validation_required=False, operation='Only historically installed playable prefabs. Current individually hash-verified native-export outputs, source bundle/root identity and existing script/asset aliases; no unused resource converted. Same format: no runtime verification per user instruction.')
    (work/'current-first-promotion-playables-plan.json').write_bytes(encode(plan))
    if install:
        assert outputs
        for row in outputs:
            assert sha((ROOT/row['path']).read_bytes()) == row['previous_sha256']
        for row in outputs:
            (ROOT/row['path']).write_bytes((ROOT/row.pop('staged')).read_bytes())
        for row in required:
            target = ROOT/row['path']
            assert not target.exists() and not Path(str(target)+'.meta').exists()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((work/'staged'/row['path']).read_bytes())
            Path(str(target)+'.meta').write_bytes((work/'staged'/(row['path']+'.meta')).read_bytes())
        (ROOT/receipt).write_bytes(encode(plan))
    print('Complete:', len(outputs), 'pending:', len(pending), 'installed:', install, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--receipt', default=RECEIPT)
    parser.add_argument('--required-sprites', action='store_true')
    args = parser.parse_args()
    refresh(args.work.resolve(), args.install, args.receipt, args.required_sprites)
