"""Stage current skill and empty item icons for the native NPC selector."""
import argparse
import hashlib
from pathlib import Path
import uuid
from UnityPy.classes.PPtr import PPtr
from official_apk import ROOT
from home_native_prefab import register_script
from prepare_current_dungeon_controls import stage
from prepare_current_npc_selection_native import SelectionResources
from official_manifest import read_asset_manifest
from prepare_partner_card_native import guid


class SkillIconResources(SelectionResources):
    def prepare_documents(self, docs, data):
        super().prepare_documents(docs, data)
        if getattr(self, 'item_icon_configuration', None) is not None:
            return
        apk = self.recovery.apk
        manifest = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        asset, = [row for row in manifest if row['path'].endswith('/ItemIconConfig.asset')]
        obj = apk.asset(asset['bundle'], asset['path'])
        native = self.native / asset['path'].removeprefix('Assets/')
        original_guid = guid(Path(str(native) + '.meta'))
        self.objects[original_guid] = obj
        self.item_icon_configuration = self.load(original_guid)
        self.native_adaptations = getattr(self, 'native_adaptations', [])
        self.native_adaptations.append(dict(operation='Bind the current native ItemIcon quality-background configuration.',
            asset=asset, source=apk.provenance(obj), object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
            pointer=self.item_icon_configuration))
        asset, = [row for row in manifest if row['path'].endswith('/ItemIconAttachmentConfig.asset')]
        obj = apk.asset(asset['bundle'], asset['path'])
        native = self.native / asset['path'].removeprefix('Assets/')
        original_guid = guid(Path(str(native) + '.meta'))
        self.objects[original_guid] = obj
        pointer = self.load(original_guid)
        hint, = [row for row in self.recovery.fields(obj)['Templates'] if row['Type']==13]
        self.native_adaptations.append(dict(operation='Bind the current native item attachment configuration and center-hint address.',
            asset=asset, source=apk.provenance(obj), object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
            pointer=pointer, hint_asset_guid=hint['GuidProxy']['mAssetGuid']))

    def learn(self, source, native, owner):
        if isinstance(source, dict) and source.get('m_PathID') and isinstance(native, dict) and native.get('guid'):
            old = self.objects.get(native['guid'])
            obj = PPtr(**source, assetsfile=owner.assets_file).deref()
            if old is not None and old.assets_file.name != obj.assets_file.name:
                if old.type.name == obj.type.name and obj.type.name in ('Shader', 'MonoScript') and old.get_raw_data() == obj.get_raw_data():
                    self.native_adaptations = getattr(self, 'native_adaptations', [])
                    row = dict(operation='Reuse a byte-identical Shader or MonoScript copy shared by original asset bundles.',
                        guid=native['guid'], canonical=self.recovery.apk.provenance(old),
                        duplicate=self.recovery.apk.provenance(obj), object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
                    if row not in self.native_adaptations:
                        self.native_adaptations.append(row)
                    return
                raise ValueError('Inspect repeated native GUID: '+native['guid']+' '+old.type.name+'/'+obj.type.name+
                    ' byte_equal='+str(old.get_raw_data()==obj.get_raw_data()))
        return super().learn(source, native, owner)

    def replace(self, value):
        if isinstance(value, dict) and value == dict(
                **{'class': 'StateUIColorConfig', 'ns': '', 'asm': 'Framework'}):
            return {'class': 'WorldStateUIColorConfig', 'ns': 'Zjcs.Official.WorldUI', 'asm': 'Zjcs.Official.WorldUI'}
        return super().replace(value)

    def asset_guid(self, source_guid):
        return uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-npc-skill-icons:' + source_guid).hex

    def register_scripts(self):
        super().register_scripts()
        for name in ('ItemIcon', 'ItemIconSkill', 'ItemIconAttachment', 'SkillStarInfo', 'StarMiniInfo', 'UIClickSound', 'ItemIconConfig', 'ItemIconAttachmentConfig', 'ItemIconAttachmentHint'):
            register_script(self, name, ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI' / (name + '.cs'))
        register_script(self, 'ItemIconEmpty', ROOT / 'unity/Assets/Game/Runtime/Official/NpcAdventureUI/ItemIconEmpty.cs')
        register_script(self, 'ItemProgress', ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/WorldItemProgress.cs')

    def new_prefab_metadata(self, name, data):
        if name not in ('ItemIconSkill', 'ItemIconEmpty', 'CenterHintContent'):
            raise ValueError('Declare the native skill icon prefab identity')
        token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-npc-skill-icons:prefab:' + name).hex
        return ('fileFormatVersion: 2\nguid: '+token+'\nPrefabImporter:\n  externalObjects: {}\n').encode()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work.resolve(), names=('ItemIconSkill', 'ItemIconEmpty', 'CenterHintContent'),
        folder_name='current-npc-skill-icons', resources=SkillIconResources,
        recovered_folder='current-npc-skill-icons-native', resource_folder='NpcAdventure/UI',
        dependency_root='unity/Assets/Official/NpcAdventure/SkillIcons')
