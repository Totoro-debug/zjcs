"""Stage only the two existing remaining UI clips from authenticated current exports."""
import argparse
import json
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
from refresh_current_884_ui_motion_clips import stage
from refresh_current_battle_bgm_assets import sha, encode

RECEIPT = 'assets/reference/current-remaining-ui-clip-projections-source-manifest.json'
TARGETS = (
    ('unity/Assets/Official/Dungeons/Animation/UI/Cooking/HpSlider.anim',
     'defaultpackage_assets_animation_ui_cooking.bundle', 'Animation/UI/Cooking/HpSlider.anim'),
    ('unity/Assets/Official/ProfessionUI/Native/AnimationClip/ProfessionPanel_Show.anim',
     'defaultpackage_assets_prefabs_ui_profession.bundle', 'AnimationClip/ProfessionPanel_Show.anim'),
)


def prepare(work, selection_path):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (work / 'preflight.json').exists()
    source = OfficialSource()
    selection = json.loads(selection_path.read_bytes())
    assert selection['manifest'] == source.version
    remaining = {r['path']: r for r in selection['remaining']}
    export = json.loads((source.prepared_path / 'native-conversion/native-export-source-manifest.json').read_bytes())
    exports = {r['path']: r for r in export['outputs']}
    rows = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for path, bundle, converted in TARGETS:
            row = remaining[path]
            name = Path(path).stem
            obj, = [o for o in apk.objects(bundle) if o.type.name == 'AnimationClip' and o.read().m_Name == name]
            assert sha((ROOT / path).read_bytes()) == row['sha256']
            rows.append(dict(row, name=name, natives=[dict(source=apk.provenance(obj),
                path_id=str(obj.path_id), cab=obj.assets_file.name, object_sha256=sha(obj.get_raw_data()))],
                exports=[exports['ExportedProject/Assets/' + converted]]))
    (work / 'preflight.json').write_bytes(encode(rows))
    stage(work, RECEIPT)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--selection', required=True, type=Path)
    args = parser.parse_args()
    prepare(args.work.resolve(), args.selection.resolve())
