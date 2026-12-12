"""Compare island runtime graphs and dialogue with the independently recovered source."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Map10RuntimeSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = json.loads((ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json').read_bytes())
        cls.runtime = json.loads((ROOT / 'unity/Assets/Official/World/Map/10/Resources/Map10/stories.json').read_bytes())
        if cls.runtime['manifest'] != current_version():
            raise unittest.SkipTest('Install the current island runtime projection before comparing it with current source.')

    def test_every_island_graph_retains_gameplay_fields_and_links(self):
        # Source extraction intentionally omits these editor-only fields.
        editor_fields = {'position', 'Mono', 'IsMonoShow'}
        for story in self.runtime['stories']:
            if story['key'] == 'FangjianbeiActive':
                continue  # Shared map graph has its own source receipt.
            with self.subTest(story=story['key']):
                expected = self.source['graphs'][story['key']]['nodes']
                actual = json.loads(story['graphJson'])['nodes']
                self.assertEqual(set(actual), set(expected))
                for node_id, original in expected.items():
                    projected = {k: v for k, v in actual[node_id].items() if k not in editor_fields}
                    self.assertEqual(projected, original, node_id)
                nodes = {str(n['id']): n for n in story['nodes']}
                self.assertEqual(set(nodes), set(expected))
                for node_id, node in nodes.items():
                    self.assertEqual(node['type'], expected[node_id]['_type'])
                    self.assertEqual(json.loads(node['sourceJson']), actual[node_id])
                    self.assertEqual({p['name']: [(str(c['nodeId']), c['port']) for c in p['connections']]
                                      for p in node['ports']},
                                     {name: [(c['node'], c['port']) for c in port['connections']]
                                      for name, port in expected[node_id]['ports'].items()})

    def test_story_trigger_order_and_replay_limits(self):
        rows = {r['StoryName']: r for r in self.source['storyRows']}
        before_island = {'FirstStory', 'RepaireFurniture2', 'InitialWeapon',
                         'FirstWearEquip', 'FirstEquipSkill', 'FirstEnterMap'}
        self.assertEqual({s['key'] for s in self.runtime['stories']},
                         set(rows) - before_island | {'FangjianbeiActive'})
        self.assertEqual([s['key'] for s in self.runtime['stories'] if s['key'] != 'FangjianbeiActive'],
            [row['StoryName'] for row in self.source['storyRows'] if row['StoryName'] not in before_island])
        for story in self.runtime['stories']:
            if story['key'] == 'FangjianbeiActive':
                continue
            with self.subTest(story=story['key']):
                row = rows[story['key']]
                self.assertEqual(story['order'], row['Order'])
                self.assertEqual(story['maxCount'], row['MaxCount'])
                self.assertEqual(story['autoRunOnMeetCondition'], bool(row['AutoRunOnMeetCondition']))

    def test_current_catalog_receipt(self):
        receipt = json.loads((ROOT / 'assets/reference/official-map/current-map10-story-catalog-source-manifest.json').read_bytes())
        self.assertEqual(receipt['manifest'], current_version())
        for path, digest in {**receipt['inputs'], **receipt['outputs']}.items():
            with self.subTest(path=path):
                self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest)
        self.assertEqual(self.runtime['sourceSha256'], hashlib.sha256(
            (ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json').read_bytes()).hexdigest())

    def test_dialogue_speakers_order_text_and_voice(self):
        source_rows = {(r['StoryName'], r['Id'], r['Order']): r for r in self.source['dialogues']}
        for story in self.runtime['stories']:
            if story['key'] == 'FangjianbeiActive':
                continue
            group_ids = {json.loads(n['sourceJson'])['DialogId'] for n in story['nodes']
                         if n['type'] in ('DialogNode', 'OptionDialogNode')}
            expected_keys = {key for key in source_rows if key[0] == story['key'] and key[1] in group_ids}
            actual_keys = {(story['key'], group['Id'], line['Order'])
                           for group in story['dialogueGroups'] for line in group['Lines']}
            self.assertEqual(actual_keys, expected_keys, story['key'])
            for group in story['dialogueGroups']:
                for line in group['Lines']:
                    key = (story['key'], group['Id'], line['Order'])
                    with self.subTest(dialogue=key):
                        row = source_rows[key]
                        for field in ('RoleId', 'RoleFaceType', 'VoiceEventKey', 'PlayablePath'):
                            self.assertEqual(line[field], row[field] if field == 'RoleId' else row[field] or '')
                        self.assertEqual(line['Text'], self.source['localization'][
                            'dialog_{}_{}_{}'.format(*key)])

    def test_only_confirmed_empty_dialogue_is_allowed(self):
        missing = []
        for story in self.runtime['stories']:
            groups = {g['Id']: g['Lines'] for g in story['dialogueGroups']}
            for node in story['nodes']:
                if node['type'] not in ('DialogNode', 'OptionDialogNode'):
                    continue
                original = json.loads(node['sourceJson'])
                if not groups.get(original['DialogId']):
                    missing.append((story['key'], node['id'], original['DialogId']))
        self.assertEqual(missing, [('ChickChat2', 27, 0)])


if __name__ == '__main__':
    unittest.main()
