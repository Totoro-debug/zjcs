"""Bind island automatic triggers and their original UI/equipment/skill predicates."""
import hashlib
import json
from pathlib import Path
from official_source import OfficialSource, ROOT
from record_island_player_conditions import fragment


def main():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    client = ('StoryPlayManager', 'StoryGraph', 'WaitNotInBattleConditionNode', 'TaskStateConditionNode',
        'NodeRegisterConditionNode', 'IsStoryGoActiveNode', 'QueryWindowStateNode', 'HasCureItemNode',
        'EquipPosCanWearConditionNode', 'HasEmptySkillSlotNode', 'HasNoWearSkillNode',
        'HasNoWearSkillConditionNode', 'EquipSkillCanUpgradeConditionNode', 'PlayerOnSceneConditionNode')
    common = ('PlayerItemManagerExt', 'PlayerSkillDataExt', 'PlayerSkllSlotDataExt', 'PlayerEquipDataExt', 'TaskState')
    inputs = source.verify_code_files([code / 'client-source' / (name + '.cs') for name in client]
        + [code / 'common-source/Common' / (name + '.cs') for name in common])
    directory = 'unity/Assets/Game/Runtime/Presentation/World/Mainline/'
    references = [fragment(directory + 'OfficialMainlineMapRuntime.StoryValues.cs',
        '                case "WaitNotInBattleConditionNode":', '\n                case "CanRepaireFurnitureConditionNode":'),
        fragment(directory + 'OfficialMainlineMapRuntime.StoryValues.cs',
        '        private bool CanStoryEquipPosWear(', '\n        private object EvaluateStoryValue('),
        fragment(directory + 'OfficialMainlineMapRuntime.Story.cs',
        '        private void EvaluateAutoStartStories()', '\n        private bool CanAutoStartStory(')]
    receipt = dict(manifest=source.version, verified_code=inputs, adapter_fragments=references,
        tools={Path(__file__).relative_to(ROOT).as_posix(): hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        operation='Route island automatic stories through the shared map dispatcher and original graph gates. '
            'Preserve lower-order priority and source insertion order on ties. Query real original UI registrations and activeSelf, '
            'worn equipment positions, available unworn skills and all upgradable skill slots through existing shared services. '
            'Home-scene-only actions remain owned by their scene; predicate binding does not certify their full tutorials.')
    (ROOT / 'assets/reference/official-map/island-story-dispatch-source-manifest.json').write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__':
    main()
