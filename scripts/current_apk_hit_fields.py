"""Recover APK-only generic hit fields with the matching embedded APK assemblies."""
import copy
import hashlib
import json
from pathlib import Path
import re

import yaml
from UnityPy.classes.PPtr import PPtr
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from prepare_battle_scene_appearance_runtime import identity


class ApkHitFields:
    def __init__(self, exported, paths):
        self.exported = exported
        self.paths = {int(Path(path).stem): exported / path for path in paths}
        self.fields, self.records, self.pointers = {}, [], []
        cache = exported.parents[2]
        schemas = CurrentSchemas(cache.parent / 'official-code/managed/decoded', apk_assemblies=True)
        settings = json.loads((ROOT / 'unity-tools.json').read_bytes())
        editor = Path(settings['editorInstallPath']) / 'Editor/Data'
        for path in (editor / 'MonoBleedingEdge/lib/mono/unityjit-win32/mscorlib.dll', editor / 'Managed/UnityEngine/UnityEngine.CoreModule.dll'):
            schemas.generator.load_dll(path.read_bytes())
        self.inputs = [identity(cache.parent / 'apk-code-manifest.json'), identity(ROOT / 'unity-tools.json')]
        with CurrentNativeApk(cache, json.loads((cache / 'source-manifest.json').read_bytes())['manifest']) as apk:
            for entity, path in self.paths.items():
                metadata = Path(str(path) + '.meta')
                bundle = re.search(r'(?m)^  assetBundleName: (.+)$', metadata.read_text('utf-8-sig'))[1] + '.bundle'
                root = apk.asset(bundle, '/' + str(entity) + '.prefab')
                component, = (obj for ref in root.read().m_Component if
                    (obj := ref.component.deref()).type.name == 'MonoBehaviour'
                    and obj.read(check_read=False).m_Script.read().m_ClassName == 'MyFightHitFixed')
                original = schemas.read(component)  # Requires complete byte consumption.
                values = {key: value for key, value in original.items() if not key.startswith('m_')}

                def convert(value):
                    if isinstance(value, dict) and set(value) == {'m_FileID', 'm_PathID'}:
                        if not value['m_PathID']:
                            return dict(fileID=0)
                        target = PPtr(**value, assetsfile=component.assets_file).deref()
                        assert target.type.name == 'GameObject'
                        name = target.read().m_Name
                        native = path.parent / (name + '.prefab')
                        target_meta = Path(str(native) + '.meta')
                        source = apk.provenance(target)
                        assert re.search(r'(?m)^  assetBundleName: (.+)$', target_meta.read_text('utf-8-sig'))[1] + '.bundle' == source['bundle']
                        guid = re.search(r'(?m)^guid: ([a-f0-9]{32})$', target_meta.read_text('utf-8-sig'))[1]
                        file_id = int(re.search(r'(?m)^--- !u!1 &(-?\d+)$', native.read_text('utf-8-sig'))[1])
                        self.pointers.append(dict(entity_id=entity, source=source,
                            object_sha256=hashlib.sha256(target.get_raw_data()).hexdigest(),
                            native=identity(native), native_meta=identity(target_meta), guid=guid, file_id=file_id))
                        return dict(fileID=file_id, guid=guid, type=3)
                    if isinstance(value, dict):
                        return {key: convert(child) for key, child in value.items()}
                    if isinstance(value, list):
                        return [convert(child) for child in value]
                    return value

                self.fields[entity] = convert(copy.deepcopy(values))
                self.records.append(dict(entity_id=entity, source=apk.provenance(component),
                    object_sha256=hashlib.sha256(component.get_raw_data()).hexdigest(), fields=original,
                    native=identity(path), native_meta=identity(metadata)))

    def preprocess(self, text, path):
        entity = next((key for key, value in self.paths.items() if path == value), None)
        if entity is None:
            return text
        blocks = re.split(r'(?m)(?=^--- !u!)', text)
        matched = 0
        for index, block in enumerate(blocks):
            if not re.search(r'm_Script: \{fileID: 1288110169,', block):
                continue
            fields = self.fields[entity]
            assert not any(re.search(r'(?m)^  ' + re.escape(key) + ':', block) for key in fields), 'APK generic fields are already exported; review before restoring'
            blocks[index] = block.rstrip() + '\n' + ''.join('  ' + line + '\n' for line in yaml.safe_dump(fields, sort_keys=False).splitlines())
            matched += 1
        assert matched == 1
        return ''.join(blocks)

    def install_converted(self, destination):
        script = ROOT / 'unity/Assets/Game/Runtime/Official/BattleSkillPlayables/MyFightHitFixed.cs.meta'
        script_guid = re.search(r'(?m)^guid: ([a-f0-9]{32})$', script.read_text('utf-8-sig'))[1]
        changes = []
        for entity, native in self.paths.items():
            target = destination / native.relative_to(self.exported)
            fields = copy.deepcopy(self.fields[entity])
            replacements = {}
            for pointer in self.pointers:
                installed = destination / (ROOT / pointer['native']['path']).relative_to(self.exported)
                guid = re.search(r'(?m)^guid: ([a-f0-9]{32})$', Path(str(installed) + '.meta').read_text('utf-8-sig'))[1]
                replacements[pointer['guid']] = guid
            text = target.read_text('utf-8-sig')
            blocks = re.split(r'(?m)(?=^--- !u!)', text)
            matched = 0
            for index, block in enumerate(blocks):
                if not re.search(r'm_Script: \{fileID: 11500000, guid: ' + script_guid, block):
                    continue
                restored = yaml.safe_dump(fields, sort_keys=False)
                for before, after in replacements.items():
                    restored = restored.replace(before, after)
                existing = yaml.safe_load('MonoBehaviour:\n' + block.split('MonoBehaviour:\n', 1)[1])['MonoBehaviour']
                wanted = yaml.safe_load(restored)
                if all(key in existing for key in wanted):
                    assert all(existing[key] == value for key, value in wanted.items()), ('Recovered APK fields changed', target)
                    matched += 1
                    continue
                assert not any(key in existing for key in wanted)
                blocks[index] = block.rstrip() + '\n' + ''.join('  ' + line + '\n' for line in restored.splitlines())
                matched += 1
            assert matched == 1
            target.write_bytes(''.join(blocks).encode('utf-8'))
            changes.append(identity(target))
        return changes
