"""Verify recovered island monster state operations against current source evidence."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
RECEIPT_PATH = ROOT / 'assets/reference/official-map/current-island-monster-story-interactions-source-manifest.json'
RECEIPT = json.loads(RECEIPT_PATH.read_bytes())
DATA_PATH = ROOT / RECEIPT['output']['path']
DATA = json.loads(DATA_PATH.read_bytes())


class MonsterStoryInteractionTests(unittest.TestCase):
    def test_current_source_identity_and_output(self):
        self.assertEqual(RECEIPT['manifest'], current_version())
        self.assertEqual(DATA['manifest'], RECEIPT['manifest'])
        self.assertEqual(hashlib.sha256(DATA_PATH.read_bytes()).hexdigest(), RECEIPT['output']['sha256'])
        self.assertEqual({row['modelPath'] for row in DATA['entries']}, {
            'Map/Common/EntityDisplaysWorldMonster/5002_view',
            'Map/Map_10/EntityDisplays/WorldMonster/5006_10_view'})

    def test_first_chaos_has_no_implicit_second_battle(self):
        entry = next(value for value in DATA['entries'] if value['modelPath'].endswith('/5002_view'))
        operation = json.loads(entry['operations'][0])
        self.assertEqual(operation['type'], 'ECWorldStageInteractionOperationCondition')
        self.assertEqual(operation['data']['mConditionIds'], [4050, 4049])
        self.assertEqual(operation['data']['mNeedAllMeet'], 0)
        not_met = operation['data']['mNoMeetConditionOper']['InteractionOperation']
        self.assertEqual(not_met['type'], 'ECWorldStageInteractionOperationOnlyStory')
        self.assertEqual(not_met['data']['mNpcTalkScenario'], 6)
        self.assertIsNone(not_met['data']['StoryEndOperation']['InteractionOperation'])

    def test_guardian_retains_official_post_story_battle(self):
        entry = next(value for value in DATA['entries'] if value['modelPath'].endswith('/5006_10_view'))
        operation = json.loads(entry['operations'][0])
        self.assertEqual(operation['data']['mConditionIds'], [4045])
        after = operation['data']['mNoMeetConditionOper']['InteractionOperation']['data']['StoryEndOperation']['InteractionOperation']
        self.assertEqual(after['type'], 'ECWorldStageInteractionOperationClick')

    def test_condition_closure_is_original_story_counts(self):
        conditions = {value['ClassId']: value['Condition'] for value in DATA['playerConditions']}
        self.assertEqual(set(conditions), {4045, 4049, 4050})
        self.assertEqual(conditions[4050]['StoryKey'], 'FirstMeetChaos')
        self.assertEqual(conditions[4049]['StoryKey'], 'SavingChick')
        self.assertEqual(conditions[4045]['StoryKey'], 'ChickChat')


if __name__ == '__main__':
    unittest.main()
