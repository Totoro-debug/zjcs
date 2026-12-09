"""Bind original drag-guide prefabs and their complete native dependencies."""
import argparse
import json
from pathlib import Path
from official_apk import ROOT
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_partner_card_native import PartnerCardBinding, sha
from prepare_partner_roster_native import PartnerRosterBinding
from home_native_prefab import register_script, bind_prefab
from home_native_assets import write_staged_assets, verify_staged_asset_references, install_staged_assets


class CameraDragBinding(PartnerRosterBinding):
    def __init__(self, work, **kwargs):
        PartnerCardBinding.__init__(self, work, **kwargs)
        self.original_pointers = {}
        self.prefab_object_pointers = {}
        self.prefab_references = {}
        self.original_objects_by_guid = {}

    def load(self, source_guid):
        result = super().load(source_guid)
        self.script_guids.update(value['guid'] for value in self.redirects.values() if value.get('guid'))
        return result

    def asset_guid(self, source_guid):
        import hashlib
        return hashlib.md5(('zjcs:story-camera-drag:' + source_guid).encode()).hexdigest()

    def register_scripts(self):
        super().register_scripts()
        runtime = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name, path in {
            'DragGuide': runtime / 'StoryMasks/DragGuide.cs',
            'GuideCameraDragPanel': runtime / 'StoryMasks/GuideCameraDragPanel.cs',
            'PopupWindow': runtime / 'WorldUI/WorldPopupWindow.cs',
        }.items():
            register_script(self, name, path)


def prepare(work, install=False):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    bundle = 'defaultpackage_assets_prefabs_ui_story.bundle'
    recovery = PartnerNativeRecovery(bundle=bundle)
    try:
        binding = CameraDragBinding(work, recovery=recovery, allow_checkpoint=True)
        roots = {}
        for name in ('DragGuide', 'GuideCameraDragPanel'):
            _, _, pointer, root = bind_prefab(binding, bundle, 'Prefabs/UI/Story/' + name + '.prefab',
                name, 'zjcs:story-camera-drag')
            roots[name] = dict(pointer=pointer, source=root)
        binding.queue = [(Path('Resources/StoryUI/CameraDrag') / path if path.name in
            ('DragGuide.prefab', 'GuideCameraDragPanel.prefab') else path, token, data)
            for path, token, data in binding.queue]
        staged = work / 'camera-drag-assets'
        outputs = write_staged_assets(binding.queue, staged)
        references = verify_staged_asset_references(staged, outputs, binding.script_sources)
        proof = dict(manifest=recovery.apk.version, roots=roots, inputs=binding.inputs,
            scripts=binding.script_sources, resources=binding.proof, recovery=recovery.proof,
            outputs=outputs, references=references, generator_sha256=sha(Path(__file__).read_bytes()))
        receipt = ROOT / 'assets/reference/official-map/story-camera-drag-assets-source-manifest.json'
        if install:
            previous = json.loads(receipt.read_bytes()).get('installed', {}) if receipt.exists() else {}
            proof['installed'] = install_staged_assets(work, staged, outputs,
                ROOT / 'unity/Assets/Official/StoryUI/CameraDrag', 'zjcs:story-camera-drag', previous_outputs=previous)
            receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        (work / 'camera-drag-assets-source-manifest.json').write_text(
            json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('STORY_CAMERA_DRAG_ASSETS_BOUND', references, flush=True)
    finally:
        recovery.apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    prepare(args.workspace, args.install)
