"""Replace only the installed home scene guider and its required current meshes."""
import argparse
from collections import Counter, deque
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

import yaml
from UnityPy.enums import ClassIDType
from official_source import ROOT, OfficialSource
from inventory_resource_source_versions import records, sha
from prepare_current_partner_native import documents
from prepare_home_scene_ui_native import HomeSceneUiBinding
from prepare_partner_card_native import PartnerCardBinding, Dumper

HISTORY = 'assets/reference/home-scene-ui-native-source-manifest.json'
TARGET = 'unity/Assets/Official/Home/UI/SceneGuider/HomeSceneUiGuider.prefab'
RECEIPT = 'assets/reference/current-home-scene-guider-source-manifest.json'
BASE = 'unity/Assets/Official/Home/UI/SceneGuider/'
NATIVE_ROOT = 'cab-d7435d57fb7db8da4142a826a5c4727c:3595367932987542574'


class CurrentSceneBinding(HomeSceneUiBinding):
    def __init__(self, work):
        # The active checkpoint is partial globally; the common constructor
        # verifies its exact source/code receipts and every selected asset.
        PartnerCardBinding.__init__(self, work, allow_checkpoint=True)
        self.original_pointers, self.prefab_object_pointers = {}, {}
        self.prefab_references, self.original_objects_by_guid = {}, {}

    def friendship_templates(self):
        self.recovery.recover('MainCanvas', self.work / 'scene-ui-native',
            bundle='defaultpackage_assets_prefabs_ui_main.bundle', native_relative='Prefabs/UI/Main/MainCanvas.prefab')
        self.recovery.finalize()
        native, _, original, _ = self.recovery.outputs[0]
        panel = copy.deepcopy(original)
        docs, selected = panel['documents'], set()
        root = panel['objectMap'][NATIVE_ROOT]
        assert docs[root]['GameObject']['m_Name'] == 'Guider'
        def visit(go):
            selected.add(go)
            obj = docs[go]['GameObject']
            selected.update(row['component']['fileID'] for row in obj['m_Component'])
            transform = next(iter(docs[obj['m_Component'][0]['component']['fileID']].values()))
            for child in transform['m_Children']:
                visit(next(iter(docs[child['fileID']].values()))['m_GameObject']['fileID'])
        visit(root)
        panel['root'] = root
        panel['documents'] = {key: value for key, value in docs.items() if key in selected}
        panel['scripts'] = [row for row in panel['scripts'] if row['nativeFileID'] in selected]
        panel['objectMap'] = {key: value for key, value in panel['objectMap'].items() if value in selected}
        transform = next(iter(docs[docs[root]['GameObject']['m_Component'][0]['component']['fileID']].values()))
        previous = transform['m_Father']
        transform['m_Father'] = dict(fileID=0)
        self.template_selection = dict(source_root=NATIVE_ROOT, original_parent=previous,
            detached_parent=dict(fileID=0), mapped_objects=len(selected))
        for path in (native, Path(str(native) + '.meta')):
            self.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        cache = self.recovery.proof['component_cache']
        self.inputs[cache['path']] = cache['sha256']
        return [('HomeSceneUiGuider', panel)]


def owned(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    return work


def identify(docs):
    roots = [key for key, value in docs.items() if 'GameObject' in value and
        next(iter(docs[value['GameObject']['m_Component'][0]['component']['fileID']].values()))['m_Father']['fileID'] == 0]
    root, = roots
    labels = {}
    def visit(go, path):
        assert go not in labels
        labels[go] = path + ':GameObject'
        counts = Counter()
        obj = docs[go]['GameObject']
        for item in obj['m_Component']:
            key = item['component']['fileID']
            kind, fields = next(iter(docs[key].items()))
            label = kind + ':' + fields.get('m_Script', {}).get('guid', '')
            counts[label] += 1
            labels[key] = path + ':' + label + ':' + str(counts[label])
        transform = next(iter(docs[obj['m_Component'][0]['component']['fileID']].values()))
        for index, child in enumerate(transform['m_Children']):
            child_go = next(iter(docs[child['fileID']].values()))['m_GameObject']['fileID']
            visit(child_go, path + '/' + str(index) + ':' + docs[child_go]['GameObject']['m_Name'])
    visit(root, docs[root]['GameObject']['m_Name'])
    assert len(labels) == len(docs) == 105 and len(set(labels.values())) == len(labels)
    return labels


def same_schema(old, new):
    if isinstance(old, dict) and isinstance(new, dict):
        if 'fileID' in old and 'fileID' in new and set(old) <= {'fileID', 'guid', 'type'} and set(new) <= {'fileID', 'guid', 'type'}:
            return isinstance(old['fileID'], int) and isinstance(new['fileID'], int)
        return old.keys() == new.keys() and all(same_schema(old[key], new[key]) for key in old)
    if isinstance(old, list) and isinstance(new, list):
        return not old or not new or all(same_schema(old[0], item) for item in new)
    if isinstance(old, bool) or isinstance(new, bool):
        return type(old) is type(new)
    if isinstance(old, (int, float)) and isinstance(new, (int, float)):
        return True  # YAML integer spelling does not change a declared Unity float field.
    return type(old) is type(new) or old in (None, '') and new in (None, '')


def serialized_section(key, body):
    kind, = body
    return ('--- !u!' + str(int(ClassIDType[kind])) + ' &' + str(key) + '\n' +
        yaml.dump(body, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()


def stage(work):
    work = owned(work)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {row['path']: row['proofs'] for row in selection['covered']}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, dependencies = {}, {}
    def read(name):
        assert name not in dirty, ('Concurrent input', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692' and history['template_selection']['source_root'] == NATIVE_ROOT
    before, meta = read(TARGET), read(TARGET + '.meta')
    assert sha(before) == history['installed_output_sha256'][TARGET]
    binding = CurrentSceneBinding(work)
    templates = binding.friendship_templates()
    name, panel = templates[0]
    for key, pointer in panel['external'].items():
        binding.objects[pointer['guid']] = binding.original(key)
    for key, file_id in panel['objectMap'].items():
        owner = binding.original(key)
        binding.learn(binding.recovery.fields(owner), next(iter(panel['documents'][file_id].values())), owner)
    used_scripts = set()
    for script in panel['scripts']:
        full = '.'.join(filter(None, (script['namespace'], script['type'])))
        panel['documents'][script['nativeFileID']]['MonoBehaviour']['m_Script'] = binding.scripts[full]
        used_scripts.add(full)
    current = binding.replace(panel['documents'])
    for relative, asset_guid, data in binding.queue:
        if isinstance(data, dict):
            resolved = binding.replace(data)
            data.clear()
            data.update(resolved)
    # Resolve only the actual prefab pointer targets. Reused materials/sprites
    # already have complete current installed proofs; don't rebuild their closure.
    aliases, outputs = {}, []
    direct = set()
    def guids(value):
        if isinstance(value, dict):
            if value.get('guid') and value.get('fileID'):
                direct.add(value['guid'])
            for item in value.values():
                guids(item)
        elif isinstance(value, list):
            for item in value:
                guids(item)
    guids(current)
    for identity, record in binding.proof.items():
        if record.get('guid') not in direct:
            continue
        if identity in history['objects']:
            prior = history['objects'][identity]
            target, = lookup[prior['guid']]
            assert target in tracked
            aliases[record['guid']] = prior['guid']
            dependencies[target] = None
        else:
            assert record['type'] == 'Mesh', ('Unexpected newly required resource', identity)
            relative = Path(record['output'])
            assert relative.parts[:2] == ('Effect', 'textures_gen_meshes') and len(relative.parts) == 3 and relative.suffix == '.asset'
            assert record['guid'] not in lookup, 'Reuse an already installed required mesh instead of duplicating its GUID'
            target = BASE + relative.as_posix()
            assert not (ROOT / target).exists() and not (ROOT / (target + '.meta')).exists()
            _, asset_guid, mesh_docs = next(row for row in binding.queue if row[0] == relative)
            assert len(mesh_docs) == 1 and next(iter(mesh_docs.values())).keys() == {'Mesh'}
            old_docs = documents(before.decode('utf-8-sig'))
            old_mesh_refs = [body['ParticleSystemRenderer']['m_Mesh'] for body in old_docs.values() if 'ParticleSystemRenderer' in body]
            old_mesh_guid, = {ref['guid'] for ref in old_mesh_refs if ref.get('guid')}
            old_mesh_path, = lookup[old_mesh_guid]
            old_mesh = documents(read(old_mesh_path).decode('utf-8-sig'))
            assert len(old_mesh) == 1 and same_schema(next(iter(old_mesh.values())), next(iter(mesh_docs.values())))
            raw = b'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n' + b''.join(serialized_section(key, value) for key, value in mesh_docs.items())
            mesh_meta = ('fileFormatVersion: 2\nguid: ' + asset_guid + '\nNativeFormatImporter:\n  externalObjects: {}\n').encode()
            outputs.append(dict(path=target, sha256=sha(raw), meta_sha256=sha(mesh_meta), new_required_dependency=True,
                source=record['source'], original_sha256=record['original_sha256'], native_path=record['native_path']))
            destination = work / 'staged' / target
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
            Path(str(destination) + '.meta').write_bytes(mesh_meta)
    assert len(outputs) == 2
    old_docs = documents(before.decode('utf-8-sig'))
    old_labels, new_labels = identify(old_docs), identify(current)
    old_by_label = {label: key for key, label in old_labels.items()}
    assert set(old_labels.values()) == set(new_labels.values())
    local_ids = {key: old_by_label[label] for key, label in new_labels.items()}
    def remap(value):
        if isinstance(value, dict):
            if value.get('guid'):
                return dict(value, guid=aliases.get(value['guid'], value['guid']))
            if set(value) == {'fileID'} and value['fileID']:
                return dict(fileID=local_ids[value['fileID']])
            return {key: remap(item) for key, item in value.items()}
        if isinstance(value, list):
            return [remap(item) for item in value]
        return value
    mapped = {local_ids[key]: remap(value) for key, value in current.items()}
    assert old_docs.keys() == mapped.keys() and all(same_schema(old_docs[key], mapped[key]) for key in old_docs)
    changed = [key for key in old_docs if old_docs[key] != mapped[key]]
    assert len(changed) == 12 and {next(iter(old_docs[key])) for key in changed} == {'ParticleSystem', 'ParticleSystemRenderer'}
    replacement = before
    for key in changed:
        pattern = re.compile(rb'(?ms)^--- !u!\d+ &' + str(key).encode() + rb'\r?\n.*?(?=^--- !u!|\Z)')
        assert len(pattern.findall(replacement)) == 1
        section = serialized_section(key, mapped[key])
        if b'\r\n' in before:
            section = section.replace(b'\n', b'\r\n')
        replacement = pattern.sub(lambda _: section, replacement)
    assert documents(replacement.decode('utf-8-sig')) == mapped
    destination = work / 'staged' / TARGET
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(replacement)
    outputs.insert(0, dict(path=TARGET, previous_sha256=sha(before), sha256=sha(replacement), meta_sha256=sha(meta),
        changed_local_objects=changed, new_required_dependency=False))
    # Check the actual installed dependency closure, including canonical texture
    # aliases introduced by earlier shared-resource deduplication.
    queue = deque(dependencies)
    visited = set()
    while queue:
        target = queue.popleft()
        if target in visited:
            continue
        visited.add(target)
        raw, asset_meta = read(target), read(target + '.meta')
        if target.endswith('.cs'):
            dependencies[target] = dict(sha256=sha(raw), meta_sha256=sha(asset_meta), scope='Existing script binding; runtime code provenance is independent.')
            continue
        if target not in covered:
            actual = documents(raw.decode('utf-8-sig'))
            assert len(actual) == 1 and next(iter(actual.values())).keys() == {'Texture2D'}
            matches = []
            for identity, record in binding.proof.items():
                if record.get('type') != 'Texture2D':
                    continue
                relative = Path(record['output'])
                _, _, payload = next(item for item in binding.queue if item[0] == relative)
                assert isinstance(payload, bytes)
                candidate = documents(payload.decode('utf-8-sig'))
                if actual == candidate:
                    matches.append((identity, record))
            assert len(matches) == 1, ('Require complete current texture payload identity', target)
            identity, record = matches[0]
            fields = next(iter(actual.values()))['Texture2D']
            assert not fields.get('m_StreamData', {}).get('size') and not fields.get('m_StreamData', {}).get('path')
            conversion = binding.textures[identity]['outputs'][0]
            conversion_path = binding.resource_cache / 'all-assets/windows-textures' / conversion['path']
            assert sha(read(conversion_path.relative_to(ROOT).as_posix())) == conversion['sha256']
            outputs.append(dict(path=target, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(asset_meta),
                new_required_dependency=False, retain_identical_payload=True, source=record['source'],
                original_sha256=record['original_sha256'], current_conversion=conversion))
            destination = work / 'staged' / target
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
            dependencies[target] = dict(sha256=sha(raw), meta_sha256=sha(asset_meta),
                current_binding_output=target, scope='Every complete Texture2D field and embedded mip byte equals the authenticated current Windows conversion; retain actual installed canonical alias.')
            continue
        proof = next(row for row in covered[target] if row['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))))
        owner = json.loads(read(proof['receipt']))
        assert (target, proof['sha256'], source.version, proof['pointer'], proof.get('meta_sha256')) in set(records(owner))
        if proof.get('meta_sha256'):
            assert sha(asset_meta) == proof['meta_sha256']
        dependencies[target] = dict(sha256=sha(raw), meta_sha256=sha(asset_meta), proof=proof)
        for key in set(re.findall(rb'guid:\s*([a-f0-9]{32})', raw)):
            choices = lookup.get(key.decode(), [])
            assert len(choices) <= 1
            if choices:
                queue.append(choices[0])
    for full in used_scripts:
        row = binding.script_sources[full]
        assert sha(read(row['path'])) == row['sha256']
        assert sha(read(row['path'] + '.meta')) == row['meta_sha256']
    for path, digest in binding.inputs.items():
        assert sha(read(path)) == digest, path
    for path in ('official-source.json', 'scripts/prepare_home_scene_ui_native.py', 'scripts/prepare_home_bottom_bar_native.py',
                 'scripts/prepare_partner_card_native.py', 'scripts/prepare_partner_roster_native.py',
                 'scripts/prepare_current_partner_native.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False, inputs=inputs,
        outputs=outputs, dependencies=dependencies, native_recovery=binding.recovery.proof,
        template_selection=binding.template_selection, object_map=panel['objectMap'],
        script_bindings={name: binding.script_sources[name] for name in used_scripts},
        operation='Replace the installed 105-object Guider subtree from current MainCanvas, preserving every local node/component identity and detached parent. Only six ParticleSystem and six ParticleSystemRenderer data records change. Reuse authenticated current materials, sprites, shaders and textures; supplement canonical texture aliases by comparing every complete field and embedded mip byte with the current Windows conversion. Convert only the two newly referenced mesh payloads required by the existing effect; both retain the installed Mesh schema. Complete prefab object sets and serialized field schemas match, so no runtime validation is required for this same-format replacement. Unused MainCanvas feature subtrees are not installed.')
    (work / 'scene-guider-plan.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('Staged same-format scene guider: 12 particle records and 2 required meshes.', flush=True)


def install(work):
    work = owned(work)
    proof = json.loads((work / 'scene-guider-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert not proof['format_changed'] and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for row in proof['outputs']:
        target = row['path']
        assert target not in dirty and target + '.meta' not in dirty
        if row['new_required_dependency']:
            assert not (ROOT / target).exists() and not (ROOT / (target + '.meta')).exists()
        else:
            assert sha((ROOT / target).read_bytes()) == row['previous_sha256']
        assert sha((work / 'staged' / target).read_bytes()) == row['sha256']
        if row['new_required_dependency']:
            assert sha((work / 'staged' / (target + '.meta')).read_bytes()) == row['meta_sha256']
    folder = ROOT / (BASE + 'Effect/textures_gen_meshes')
    folder_meta = Path(str(folder) + '.meta')
    assert not folder_meta.exists()
    with zipfile.ZipFile(work / 'installed-preimages.zip', 'x', zipfile.ZIP_DEFLATED) as backup:
        backup.write(ROOT / TARGET, TARGET)
        backup.write(ROOT / (TARGET + '.meta'), TARGET + '.meta')
    with zipfile.ZipFile(work / 'installed-preimages.zip') as backup:
        assert backup.testzip() is None and sha(backup.read(TARGET)) == proof['outputs'][0]['previous_sha256']
    for row in proof['outputs']:
        if row.get('retain_identical_payload'):
            continue
        target = ROOT / row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((work / 'staged' / row['path']).read_bytes())
        if row['new_required_dependency']:
            Path(str(target) + '.meta').write_bytes((work / 'staged' / (row['path'] + '.meta')).read_bytes())
    folder_meta.write_text('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:current-home-scene-guider-mesh-folder').hexdigest() +
        '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n', 'utf-8')
    proof['folder_metadata'] = {folder_meta.relative_to(ROOT).as_posix(): sha(folder_meta.read_bytes())}
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('Installed current same-format scene guider and its two required meshes.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    globals()[args.action](args.work)
