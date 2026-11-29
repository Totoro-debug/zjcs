"""Stage the complete recovered current decoration hierarchy and dependencies."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_controls import ControlResources
from prepare_current_dungeon_window import native_bytes
from prepare_current_partner_native import PartnerNativeRecovery, identity as object_identity, pointer
from home_native_prefab import register_script, restore_original_empty_values


class DecorationResources(ControlResources):
    def learn(self, source, native, owner):
        # Animation curves can reference the same MonoScript embedded in two
        # bundles. AssetRipper gives those byte-identical scripts one GUID.
        # Keep object ambiguity fatal for every payload and nonidentical script.
        if (isinstance(source, dict) and source.get('m_PathID') and
                isinstance(native, dict) and native.get('guid')):
            obj = pointer(source, owner)
            old = self.objects.get(native['guid'])
            if old is not None and object_identity(old) != object_identity(obj):
                if (old.type.name == obj.type.name == 'MonoScript' and
                        old.get_raw_data() == obj.get_raw_data()):
                    self.script_aliases[object_identity(obj)] = dict(
                        canonical=object_identity(old), guid=native['guid'],
                        sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
                    return
        return super().learn(source, native, owner)

    def asset_guid(self, source_guid):
        return hashlib.md5(('zjcs:current-home-decoration:' + source_guid).encode()).hexdigest()

    def register_scripts(self):
        super().register_scripts()
        root = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name in ('HomeSkinPanel', 'HomeSkinMainTabItem', 'HomeSkinItem', 'HomeViewController',
                     'HomeSkinFurnitureContent', 'HomeSkinThemeContent', 'HomeSkinEnvironmentContent',
                     'HomeSkinFurnitureSubTabItem', 'HomeSkinThemeSubTabItem', 'HomeSkinEnvironmentSubTabItem'):
            register_script(self, name, root / 'HomeDecorationUI' / (name + '.cs'))
        for name, relative in {
            'ItemIconHomeSkin': 'ProfessionUI/ItemIconHomeSkin.cs',
            'ItemIconAttachment': 'ProfessionUI/ItemIconAttachment.cs',
            'ItemIconAttachmentCell': 'ProfessionUI/ItemIconAttachmentCell.cs',
            'ItemProgress': 'WorldUI/WorldItemProgress.cs',
            'UIToggle': 'SkillsUI/UIToggle.cs',
            'UIToggleGroup': 'SkillsUI/UIToggleGroup.cs',
            'UIToggleAnimator': 'SkillsUI/UIToggleAnimator.cs',
            'UnityEngine.UI.Ext.TabGroup': 'WorldUI/WorldTabGroup.cs',
            'UnityEngine.UI.LoopHorizontalScrollRect': 'WorldUI/LoopScroll/LoopHorizontalScrollRect.cs',
        }.items():
            register_script(self, name, root / relative)


def open_recovery(work):
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    folder = work / 'current-home-decoration-native'
    proof = json.loads((folder / 'source-manifest.json').read_bytes())
    selected_path = folder / 'component-index.json'
    selected = json.loads(selected_path.read_bytes())
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Recover the selected current decoration source first')
    if proof['component_cache'] != identity(selected_path) or selected['source'] != identity(cache / 'component-fields-all/source-manifest.json'):
        raise ValueError('The recovered decoration field index changed')
    recovery = object.__new__(PartnerNativeRecovery)
    recovery.apk = Apk.current(); recovery.cache = cache
    recovery.native = cache / 'native-export/ExportedProject/Assets'; recovery.export_name = 'native-export'
    recovery.field_cache = cache / 'component-fields-all'; recovery.schema_managed = cache / 'inputs/Managed'
    recovery.cached = {row['cab'].lower() + ':' + row['path_id']: row for row in selected['records']}
    recovery.typed = {}; recovery.schemas = None
    return recovery, proof


def serialized_references(docs):
    """Non-null authored component pointers, including cross-prefab local IDs."""
    result = []
    def visit(value, path, owner):
        if isinstance(value, dict):
            if 'fileID' in value:
                if value['fileID']:
                    result.append(dict(component_id=int(owner), property_path=path,
                        file_id=value['fileID'], guid=value.get('guid', '')))
                return
            for key, child in value.items():
                if key != 'references': visit(child, path + '.' + key if path else key, owner)
        elif isinstance(value, list):
            for i, child in enumerate(value): visit(child, path + '.Array.data[' + str(i) + ']', owner)
    for key, document in docs.items():
        if 'MonoBehaviour' in document: visit(document['MonoBehaviour'], '', key)
    return result


def stage(work):
    work = work_directory(work)
    folder = work / 'current-home-decoration-bound'; folder.mkdir(exist_ok=True)
    recovery, recovered = open_recovery(work)
    try:
        binding = DecorationResources(work, recovery=recovery, allow_checkpoint=True)
        binding.script_aliases = {}
        roots = []
        for selected in recovered['prefabs']:
            path = work / 'current-home-decoration-native' / selected['output']
            if identity(path)['sha256'] != selected['output_sha256']:
                raise ValueError('Recovered decoration hierarchy changed: ' + selected['name'])
            data = json.loads(path.read_bytes())
            root_id = data['objectMap'][selected['originalRoot']]
            token = hashlib.md5(('zjcs:current-home-decoration-root:' + selected['originalRoot']).encode()).hexdigest()
            roots.append((selected, path, data, int(root_id), token))
        # Resolve cross-prefab references to the complete staged roots, preserving
        # the exact recovered subobject IDs rather than embedding replacement UI.
        root_objects = {}
        for _, _, data, _, token in roots:
            for key, file_id in data['objectMap'].items():
                pointer = (int(file_id), token)
                if key in root_objects and root_objects[key] != pointer:
                    raise ValueError('Resolve original decoration subobject ownership: ' + key)
                root_objects[key] = pointer
        for _, _, data, _, _ in roots:
            for key, pointer in data['external'].items():
                obj = binding.original(key); binding.objects[pointer['guid']] = obj
                if key in root_objects:
                    root_id, token = root_objects[key]
                    binding.redirects[pointer['guid']] = dict(fileID=root_id, guid=token, type=3)
                    binding.script_guids.add(token)
        converted_roots = []
        for selected, path, data, root_id, token in roots:
            docs = copy.deepcopy(data['documents']); restored = []
            for key, file_id in data['objectMap'].items():
                obj = binding.original(key)
                binding.learn(recovery.fields(obj), next(iter(docs[str(file_id)].values())), obj)
            for row in data['scripts']:
                full = '.'.join(filter(None, (row['namespace'], row['type'])))
                if full not in binding.scripts:
                    raise ValueError('Port original decoration component: ' + full)
                fields = docs[str(row['nativeFileID'])]['MonoBehaviour']
                changes = restore_original_empty_values(recovery.fields(binding.original(row['original'])), fields)
                if changes: restored.append(dict(original=row['original'], fields=changes))
                fields['m_Script'] = binding.scripts[full]
            converted_roots.append((selected, path, root_id, token, binding.replace(docs), restored))
        cursor = 0
        while cursor < len(binding.queue):
            item = binding.queue[cursor][2]; cursor += 1
            if isinstance(item, dict): binding.replace(item)
        outputs = []
        def write(relative, raw):
            target = ROOT / relative; staged = folder / 'staged' / relative
            staged.parent.mkdir(parents=True, exist_ok=True); staged.write_bytes(raw)
            outputs.append(dict(path=relative, previous=identity(target) if target.is_file() else None, staged=identity(staged)))
        prefabs = []
        for selected, path, root_id, token, docs, restored in converted_roots:
            relative = 'unity/Assets/Game/Resources/Home/Decoration/UI/' + selected['name'] + '.prefab'
            write(relative, native_bytes(docs))
            write(relative + '.meta', ('fileFormatVersion: 2\nguid: ' + token + '\nPrefabImporter:\n  externalObjects: {}\n').encode())
            prefabs.append(dict(name=selected['name'], source=identity(path), original_root=selected['originalRoot'],
                                root_id=root_id, guid=token, documents=len(docs),
                                game_objects=sum('GameObject' in row for row in docs.values()),
                                components=sum('GameObject' not in row for row in docs.values()),
                                references=serialized_references(docs),
                                restorations=restored))
        file_ids = dict(Material=2100000, Shader=4800000, AnimationClip=7400000, MonoBehaviour=11400000,
                        Texture2D=2800000, Sprite=21300000, AnimatorController=9100000, AnimatorOverrideController=22100000)
        for relative, token, item in binding.queue:
            kinds = {row['type'] for row in binding.proof.values() if row.get('guid') == token}
            if len(kinds) != 1 or next(iter(kinds)) not in file_ids:
                raise ValueError('Declare original decoration dependency importer: ' + str(kinds))
            kind = next(iter(kinds)); target = 'unity/Assets/Official/Home/DecorationNative/' + relative.as_posix()
            write(target, native_bytes(binding.replace(item)) if isinstance(item, dict) else item)
            importer = 'ShaderImporter:\n  externalObjects: {}\n' if kind == 'Shader' else 'NativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: ' + str(file_ids[kind]) + '\n'
            write(target + '.meta', ('fileFormatVersion: 2\nguid: ' + token + '\n' + importer).encode())
        if binding.audio_outputs:
            raise ValueError('Bind original decoration audio payload importers before installation')
        proof = dict(manifest=recovery.apk.version, apk_sha256=recovery.apk.source.apk_sha256,
            generator=identity(Path(__file__)), recovered_source=identity(work / 'current-home-decoration-native/source-manifest.json'),
            prefabs=prefabs, outputs=outputs, runtime_scripts=binding.script_sources, dependencies=binding.proof,
            native_inputs=binding.inputs, audio=binding.audio_proof, script_aliases=binding.script_aliases,
            scope='Complete original decoration hierarchy and dependency staging only; native import, host binding and rendered interactions pending.')
        (folder / 'source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('CURRENT_HOME_DECORATION_STAGED:', len(prefabs), 'prefabs;', len(binding.queue), 'dependencies', flush=True)
    finally:
        recovery.apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work.resolve())
