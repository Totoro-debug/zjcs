"""Verify current official passive appearance resolution and retained runtime inputs."""
from official_source import current_version
import argparse
import hashlib
import json

from official_source import OfficialSource, ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record', action='store_true')
    args = parser.parse_args()
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Passive appearance migration requires the selected current source')
    code = source.prepared_path / 'official-code/common-source/Common'
    names = ('FightPassiveSkillAgentComponent', 'PassiveSkillData', 'FightSkillBaseInfo', 'FightSourceInfo')
    inputs = source.verify_code_files([code / (name + '.cs') for name in names])
    inputs.update(source.verify_code_files([source.prepared_path / 'official-code/client-source' / (name + '.cs')
        for name in ('AppearancePanel', 'AppendAppearanceSkillContent', 'SkillSkinGridItem', 'ItemIconSkill', 'ItemIcon')]))
    retained = [ROOT / path for path in (
        'unity/Assets/Official/Combat/rules.json',
        'unity/Assets/Official/CharacterCreation/wardrobe-ui.json',
        'unity/Assets/Game/Resources/Character/skill-appearance-ui.json',
        'assets/reference/battle-rules/skill-passive-loadout-source-manifest.json')]
    rules = json.loads(retained[0].read_bytes())
    skin = next(row for row in rules['skill_skin'] if row['ClassId'] == 39501)
    if (skin['SkillId'], skin['EffectSkillId']) != (10571, 10128):
        raise ValueError('Retained Golden Fortress appearance mapping changed')
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=path, sha256=digest) for path, digest in sorted(inputs.items())],
        retained_inputs=[dict(path=path.relative_to(ROOT).as_posix(),
            sha256=hashlib.sha256(path.read_bytes()).hexdigest()) for path in retained],
        methods=['FightPassiveSkillAgentComponent.EquipPassiveSkill', 'PassiveSkillData.UseSkillId',
            'PassiveSkillData.Init', 'FightSkillBaseInfo.GetUseSkillId', 'FightSourceInfo.GetSkillItemClassId',
            'AppearancePanel.RefreshTabGroup', 'AppearancePanel.OnTabItemChanged',
            'SkillSkinGridItem.InitView', 'ItemIconSkill.Init', 'ItemIconSkill.HideSkillStar', 'ItemIcon.HideText'],
        boundary='Owned base skill supplies rank and slot cultivation; the equipped appearance resolves the combat skill. Existing configuration retains its recorded provenance.')
    target = ROOT / 'assets/reference/battle-rules/passive-skill-appearance-source-manifest.json'
    if args.record:
        target.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    elif json.loads(target.read_bytes()) != receipt:
        raise ValueError('Passive appearance source receipt changed')
    print('Current official passive appearance resolution and skin icon initialization verified: nine classes and retained Xuanwu mapping/layout.')


if __name__ == '__main__':
    main()
