"""Recover the complete original delegate-detail prefab and its static dependencies."""
import argparse
import hashlib
import json
from pathlib import Path

from home_native_assets import verify_staged_asset_references, write_staged_assets
from home_native_prefab import register_script
from official_source import ROOT
from prepare_home_task_window_native import HomeTaskWindowBinding
from prepare_partner_card_native import sha

SCOPE = 'zjcs:home-delegate-task-detail'


class DelegateTaskDetailBinding(HomeTaskWindowBinding):
    def register_scripts(self):
        super().register_scripts()
        register_script(self, 'DelegateTaskDetailDialog', ROOT /
            'unity/Assets/Game/Runtime/Official/HomeDelegateTaskDetailUI/DelegateTaskDetailDialog.cs')
        register_script(self, 'ItemListTypeMultiText', ROOT /
            'unity/Assets/Game/Runtime/Official/ItemFilterListUI/ItemListTypeMultiText.cs')
        register_script(self, 'DelegateTaskConditionItem', ROOT /
            'unity/Assets/Game/Runtime/Official/HomeDelegateTaskDetailUI/DelegateTaskConditionItem.cs')
        register_script(self, 'NpcFriendshipLevelContent', ROOT /
            'unity/Assets/Game/Runtime/Official/PartnersUI/GiftController/NpcFriendshipLevelContent.cs')
        register_script(self, 'SlicedFilledImage', ROOT /
            'unity/Assets/Game/Runtime/Official/WorldUI/SlicedFilledImage.cs')

    def build(self):
        root = self.bind_root('defaultpackage_assets_prefabs_ui_task.bundle',
            'Prefabs/UI/Task/DelegateTaskDetailDialog.prefab', 'DelegateTaskDetailDialog')
        resources = self.bind_runtime_resources()
        if self.tip_source_objects:
            raise ValueError('Bind a separate original delegate-detail tip graph before installation')
        # The shared converter collects each window's exact language. Give this
        # payload its own identity so a subset cannot replace the task-panel table.
        for index, (path, key, data) in enumerate(self.queue):
            if path.name == 'home-task-window-texts.json':
                self.queue[index] = (Path('home-delegate-task-detail-texts.json'),
                    hashlib.md5((SCOPE + ':texts').encode()).hexdigest(), data)
        index = 0
        while index < len(self.queue):
            _, _, data = self.queue[index]
            if isinstance(data, dict):
                converted = self.replace(data)
                data.clear(); data.update(converted)
            index += 1
        for record in self.recovery.proof['prefabs']:
            for name in (record['nativeSource'], record['nativeSource'] + '.meta'):
                self.inputs[name] = sha((ROOT / name).read_bytes())
        cache = self.recovery.proof['component_cache']
        self.inputs[cache['path']] = cache['sha256']
        for path in (Path(__file__), ROOT / 'scripts/prepare_home_task_window_native.py',
                     ROOT / 'scripts/home_native_prefab.py', ROOT / 'scripts/home_native_assets.py',
                     ROOT / 'assets/reference/home-delegate-task-detail-runtime-source-manifest.json'):
            self.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        outputs = write_staged_assets(self.queue, self.work / 'assets')
        closure = verify_staged_asset_references(self.work / 'assets', outputs, self.script_sources)
        receipt = dict(manifest=self.recovery.apk.version, root=root, prefabs=self.bound_prefabs,
            inputs=self.inputs, outputs=outputs, native_recovery=self.recovery.proof, objects=self.proof,
            script_bindings=self.script_sources, audio=self.audio_proof, reference_closure=closure,
            runtime_resources=resources, original_empty_value_restorations=self.empty_values,
            scope='Complete original delegate-detail prefab and static dependencies. NPC figures, '
                  'profile/reward/navigation services, native host integration and Player acceptance remain required.')
        target = self.work / 'home-delegate-task-detail-native-source-manifest.json'
        target.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('HOME_DELEGATE_TASK_DETAIL_NATIVE_BOUND', closure, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    DelegateTaskDetailBinding(args.work.resolve()).build()
