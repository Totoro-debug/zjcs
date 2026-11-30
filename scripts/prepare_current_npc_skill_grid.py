"""Isolate current SkillGrid code and native fields for validation before NPC selection binding."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from home_native_prefab import register_script
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_controls import ControlResources, stage


class GridResources(ControlResources):
    def register_scripts(self):
        super().register_scripts()
        register_script(self, 'SkillGrid', ROOT / 'unity/Assets/Game/Runtime/Official/NpcAdventureUI/SkillGrid.cs')

    def new_prefab_metadata(self, name, data):
        if name != 'NativeSkillGridValidation' or not data.get('isolated_component'):
            raise ValueError('Declare the isolated component validation context')
        token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-npc-skill-grid-validation-only').hex
        return ('fileFormatVersion: 2\nguid: '+token+'\nPrefabImporter:\n  externalObjects: {}\n').encode()

    def prepare_documents(self, docs, data):
        self.native_adaptations = [data['isolated_component']]


def extract(work):
    work = work_directory(work)
    folder = work / 'current-npc-skill-grid-native'
    folder.mkdir(exist_ok=True)
    original_path = work / 'current-dungeon-native/NpcAdventureSelectNpcItem.json'
    data = json.loads(original_path.read_bytes())
    omitted_types = {'NpcAdventureSelectNpcItem', 'StoryTarget', 'SkillPanelMismatchRedDotItem'}
    removed = [row for row in data['scripts'] if row['type'] in omitted_types]
    removed_ids = {row['nativeFileID'] for row in removed}
    for document in data['documents'].values():
        if 'GameObject' in document:
            document['GameObject']['m_Component'] = [row for row in document['GameObject']['m_Component'] if row['component']['fileID'] not in removed_ids]
    for file_id in removed_ids:
        del data['documents'][str(file_id)]
    data['scripts'] = [row for row in data['scripts'] if row['nativeFileID'] not in removed_ids]
    data['objectMap'] = {key:value for key,value in data['objectMap'].items() if int(value) not in removed_ids}
    data['isolated_component'] = dict(source=identity(original_path), removed_sibling_controllers=removed,
        operation='Validation-only isolation of SkillGrid. Original native hierarchy, slot arrays and rendering components retained. Unrelated selector, tutorial target and skill-mismatch controllers omitted from this isolated test; no production prefab is installed from this template.')
    target = folder / 'NativeSkillGridValidation.json'
    target.write_bytes((json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode())
    proof = json.loads((original_path.parent / 'source-manifest.json').read_bytes())
    selection = copy.deepcopy(next(row for row in proof['prefabs'] if row['name']=='NpcAdventureSelectNpcItem'))
    selection.update(name='NativeSkillGridValidation', output=target.name, output_sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    proof['prefabs'] = [selection]
    proof['component_extractor'] = identity(Path(__file__).resolve())
    (folder / 'source-manifest.json').write_bytes((json.dumps(proof, ensure_ascii=False, indent=2)+'\n').encode())
    source = OfficialSource()
    files = [source.prepared_path / 'official-code/client-source' / (name+'.cs') for name in ('SkillGridBase','SkillGrid','StoryTarget')]
    files.append(source.prepared_path / 'official-code/common-source/Common/ItemType.cs')
    source.verify_code_files(files)
    print('Prepared the actual current native eight-slot grid context; original current controller inputs verified.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    extract(args.work.resolve())
    stage(args.work.resolve(), names=('NativeSkillGridValidation',), folder_name='current-npc-skill-grid',
        resources=GridResources, recovered_folder='current-npc-skill-grid-native',
        dependency_root='unity/Assets/Official/Dungeons/SkillGridValidationOnly')
