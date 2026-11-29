"""Recover and bind the original initial-story transition to shared native UI."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid
import yaml

from current_native_ui_recovery import recover_roots
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import CurrentBattleHudSources, identity, work_directory
from prepare_current_partner_native import PartnerNativeRecovery, identity as object_id, pointer
from prepare_unity_profession_reward_sprites import Dumper


BUNDLE = 'defaultpackage_assets_prefabs_ui_story.bundle'
RELATIVE = 'Prefabs/UI/Story/EnterGameStoryTransitionPanel.prefab'
RECOVERY_FOLDER = 'initial-mainline-transition-recovery'
DEST = ROOT / 'unity/Assets/Official/StoryUI/Transitions'
TARGET = DEST / 'Resources/StoryUI/Transitions/EnterGameStoryTransitionPanel.prefab'
RUNTIME = ROOT / 'unity/Assets/Game/Runtime/Official/StoryTransitions'
RECEIPT = ROOT / 'assets/reference/character-creation/initial-mainline-transition-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind_transition(recovery, panel, outputs, scripts):
    # This root has exactly one Sprite and one Image alpha clip. Keep those
    # dependencies explicit; new component/asset types require source recovery.
    layout = object.__new__(CurrentBattleHudSources)
    layout.apk, layout.recovery = recovery.apk, recovery
    hud_path = ROOT / 'assets/reference/battle-hud/current-images-source-manifest.json'
    hud = json.loads(hud_path.read_bytes())
    if hud['manifest'] != recovery.apk.version:
        raise ValueError('The shared transition image must use the selected original source')
    shared, inputs, bindings, external = {}, [identity(hud_path)], [], {}

    def runtime_guid(path):
        meta = Path(str(path) + '.meta')
        if meta in outputs:
            raw = outputs[meta]
        else:
            for item in (path, meta):
                shared[item.relative_to(ROOT).as_posix()] = sha(item.read_bytes())
            raw = meta.read_bytes()
        return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()

    script_pointers = {name: dict(fileID=11500000, guid=runtime_guid(path), type=3) for name, path in scripts.items()}
    for key, native in panel['external'].items():
        obj = layout.original(key)
        if obj.type.name == 'Sprite':
            sprite, = [row for row in hud['sprites'] if row['identity'].lower() == key.lower()]
            if sprite['object_sha256'] != sha(obj.get_raw_data()):
                raise ValueError('Original transition Sprite identity differs')
            texture, = [row for row in hud['textures'] if row['identity'].lower() == sprite['texture'].lower()]
            for row in (sprite, texture):
                path = ROOT / row['path']
                if sha(path.read_bytes()) != row['sha256']:
                    raise ValueError('Shared original transition image changed')
                for item in (path, Path(str(path) + '.meta')):
                    shared[item.relative_to(ROOT).as_posix()] = sha(item.read_bytes())
            external[key] = dict(fileID=21300000, guid=sprite['guid'], type=2)
        elif obj.type.name == 'AnimationClip' and obj.read().m_Name == 'StoryTransitionPanel_Show':
            path = recovery.native / 'AnimationClip/StoryTransitionPanel_Show.anim'
            meta = Path(str(path) + '.meta')
            export = json.loads((recovery.cache / 'native-export-source-manifest.json').read_bytes())
            checked = {row['path']: row['sha256'] for row in export['outputs']}
            for item in (path, meta):
                if sha(item.read_bytes()) != checked[item.relative_to(recovery.cache / 'native-export').as_posix()]:
                    raise ValueError('Original converted transition clip changed')
                inputs.append(identity(item))
            raw = path.read_text('utf-8-sig')
            image_guid = script_pointers['UnityEngine.UI.Image']['guid']
            raw, count = re.subn(r'script: \{fileID: -765806418, guid: d3e719b59ab71ba3f6b398058c866280, type: 3\}',
                'script: {fileID: 11500000, guid: ' + image_guid + ', type: 3}', raw)
            if count != 2 or set(re.findall(r'guid: ([a-f0-9]{32})', raw)) != {image_guid}:
                raise ValueError('Recover additional original transition animation bindings')
            target = DEST / 'Dependencies/StoryTransitionPanel_Show.anim'
            value = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:initial-story-transition:' + target.relative_to(ROOT).as_posix()).hex
            old = re.search(r'(?m)^guid: ([a-f0-9]{32})', meta.read_text('utf8'))[1]
            outputs[target] = raw.encode('utf8')
            outputs[Path(str(target) + '.meta')] = meta.read_bytes().replace(old.encode(), value.encode())
            external[key] = dict(fileID=7400000, guid=value, type=2)
        else:
            raise ValueError('Recover original transition dependency: ' + key + '/' + obj.type.name)
        bindings.append(dict(original=key, type=obj.type.name, object_sha256=sha(obj.get_raw_data()),
            source=recovery.apk.provenance(obj), pointer=external[key]))

    def convert(value, owner):
        if isinstance(value, dict) and 'm_FileID' in value and 'm_PathID' in value:
            if not value['m_PathID']:
                return dict(fileID=0)
            key = object_id(pointer(value, owner))
            if key in panel['objectMap']:
                return dict(fileID=panel['objectMap'][key])
            if key in external:
                return external[key]
            raise ValueError('Unbound original transition field: ' + key)
        if isinstance(value, dict):
            return {key: convert(item, owner) for key, item in value.items()}
        if isinstance(value, list):
            return [convert(item, owner) for item in value]
        return int(value) if isinstance(value, bool) else value

    documents = panel['documents']
    originals = []
    for key, file_id in panel['objectMap'].items():
        obj = layout.original(key)
        fields = next(iter(documents[str(file_id)].values()))
        for name, value in recovery.fields(obj).items():
            if name != 'm_Script':
                fields[name] = convert(value, obj)
        originals.append(dict(original=key, type=obj.type.name, sha256=sha(obj.get_raw_data()),
            source=recovery.apk.provenance(obj)))
    for row in panel['scripts']:
        name = '.'.join(filter(None, (row['namespace'], row['type'])))
        documents[str(row['nativeFileID'])]['MonoBehaviour']['m_Script'] = script_pointers[name]
    class_ids = dict(GameObject=1, RectTransform=224, Canvas=223, CanvasGroup=225, CanvasRenderer=222, Animator=95, MonoBehaviour=114)
    text = '%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
    for key, doc in documents.items():
        kind, = doc
        text += '--- !u!' + str(class_ids[kind]) + ' &' + key + '\n' + yaml.dump(doc, Dumper=Dumper, sort_keys=False, allow_unicode=True)
    value = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:initial-story-transition:' + TARGET.relative_to(ROOT).as_posix()).hex
    outputs[TARGET] = text.encode('utf8')
    outputs[Path(str(TARGET) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + value + '\nPrefabImporter:\n  externalObjects: {}\n').encode('utf8')
    return dict(inputs=inputs, shared_resources=shared, objects=originals, bindings=bindings, dependency_closure=external)


def stage(work):
    work = work_directory(work)
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    original_code = [code / 'client-source' / (name + '.cs') for name in (
        'EnterGameStoryTransitionPanel', 'PlayEnterGameTransitionNode', 'ShowBlackMaskNode', 'CloseBlackMaskNode')]
    original_code.append(code / 'framework-firstpass-source/UIBase.cs')
    folder = recover_roots(work, [('EnterGameStoryTransitionPanel', BUNDLE, RELATIVE)],
        folder_name=RECOVERY_FOLDER, code_paths=original_code, generator=__file__)
    recovered = json.loads((folder / 'source-manifest.json').read_bytes())
    panel = json.loads((folder / 'EnterGameStoryTransitionPanel.json').read_bytes())
    if panel['unresolved'] or len(panel['documents']) != 12:
        raise ValueError('Recover the complete original transition before binding it')
    # Reopen the same individually verified field cache for the shared binder.
    index = folder / 'component-index.json'
    if identity(index) != recovered['component_cache']:
        raise ValueError('Selected original transition component records changed')
    selected = json.loads(index.read_bytes())
    recovery = object.__new__(PartnerNativeRecovery)
    recovery.cache = source.prepared_path / 'native-conversion'
    recovery.native = recovery.cache / 'native-export/ExportedProject/Assets'
    recovery.export_name = 'native-export'
    recovery.field_cache = recovery.cache / 'component-fields-all'
    recovery.schema_managed = recovery.cache / 'inputs/Managed'
    recovery.cached = {row['cab'].lower() + ':' + row['path_id']: row for row in selected['records']}
    recovery.native_verified = {(ROOT / row['path']).relative_to(recovery.cache / 'native-export').as_posix(): row['sha256']
        for row in recovered['native_inputs']}
    recovery.typed, recovery.schemas, recovery.outputs = {}, None, []
    recovery.bundle = BUNDLE
    recovery.proof = recovered
    recovery.apk = Apk.current()
    recovery.objects = recovery.apk.objects(BUNDLE)
    outputs = {}

    def add(path, raw, importer):
        value = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:initial-story-transition:' + path.relative_to(ROOT).as_posix()).hex
        outputs[path] = raw
        outputs[Path(str(path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + value
            + '\n' + importer + ':\n  externalObjects: {}\n').encode('utf8')

    try:
        text = (code / 'client-source/EnterGameStoryTransitionPanel.cs').read_text('utf-8-sig')
        text = '\n'.join(line for line in text.splitlines() if not line.startswith('[UIWindow(')) + '\n'
        text = ('namespace Zjcs.Official.StoryTransitions\n{\n'
            'using UIBase = Zjcs.Official.ProfessionUI.UIBase;\n' + text + '}\n')
        add(RUNTIME / 'EnterGameStoryTransitionPanel.cs', text.encode('utf8'), 'MonoImporter')
        assembly = dict(name='Zjcs.Official.StoryTransitions', references=[
            'Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI'], autoReferenced=True)
        add(RUNTIME / 'Zjcs.Official.StoryTransitions.asmdef',
            (json.dumps(assembly, indent=2) + '\n').encode('utf8'), 'AssemblyDefinitionImporter')
        package = ROOT / 'unity/Library/PackageCache/com.unity.ugui@1.0.0/Runtime/UI/Core'
        scripts = {
            'EnterGameStoryTransitionPanel': RUNTIME / 'EnterGameStoryTransitionPanel.cs',
            'PopupWindow': ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/WorldPopupWindow.cs',
            'UnityEngine.UI.Image': package / 'Image.cs',
            'UnityEngine.UI.GraphicRaycaster': package / 'GraphicRaycaster.cs',
        }
        binding = bind_transition(recovery, panel, outputs, scripts)
        popup, = [row for row in panel['scripts'] if row['type'] == 'PopupWindow']
        popup_fields = panel['documents'][str(popup['nativeFileID'])]['MonoBehaviour']
        add(TARGET.parent / 'bindings.json', (json.dumps(dict(WindowType=popup_fields['mWindowType']),
            indent=2) + '\n').encode('utf8'), 'TextScriptImporter')
        folders = set()
        for path in outputs:
            parent = path.parent
            while parent.is_relative_to(DEST) or parent == RUNTIME:
                folders.add(parent)
                parent = parent.parent
        for parent in folders:
            value = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:initial-story-transition-folder:' + parent.relative_to(ROOT).as_posix()).hex
            outputs[Path(str(parent) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + value
                + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode('utf8')
        inputs = dict(recovered['original_code_inputs'])
        for row in recovered['native_inputs'] + binding['inputs']:
            inputs[row['path']] = row['sha256']
        for path in (Path(__file__).resolve(), ROOT / 'scripts/current_native_ui_recovery.py',
            ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/UIBase.cs'):
            inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        inputs.update(binding['shared_resources'])
        if any(sha((ROOT / path).read_bytes()) != digest for path, digest in inputs.items()):
            raise RuntimeError('Original transition input changed during binding')
        records = {}
        for path, raw in outputs.items():
            target = work / 'initial-story-transition-staged' / path.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            records[path.relative_to(ROOT).as_posix()] = sha(raw)
        proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
            root=recovered['prefabs'][0]['originalRoot'], source=recovered['prefabs'][0]['originalSource'],
            objects=binding['objects'], bindings=binding['bindings'],
            native_dependency_closure=binding['dependency_closure'],
            outputs=records, adaptations=[
                'Keep the complete original two-node hierarchy, component order, image, popup fields and show clip.',
                'Reuse the existing official UIBase and PopupWindow lifecycle; the original transition subclass is empty.',
                'Resolve the original window address through packaged local Resources.'])
        (work / RECEIPT.name).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        print('Staged complete original initial-story transition:', len(records), 'outputs', flush=True)
    finally:
        recovery.apk.close()


def install(work):
    work = work_directory(work)
    proof = json.loads((work / RECEIPT.name).read_bytes())
    if proof['manifest'] != OfficialSource().version:
        raise ValueError('Original transition source is no longer selected')
    for path, digest in proof['inputs'].items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Original transition input changed: ' + path)
    pending = []
    for relative, digest in proof['outputs'].items():
        raw = (work / 'initial-story-transition-staged' / relative).read_bytes()
        target = ROOT / relative
        if sha(raw) != digest or target.exists() and sha(target.read_bytes()) != digest:
            raise ValueError('Preserve independently changed transition output: ' + relative)
        pending.append((target, raw))
    for target, raw in pending:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.workspace)
