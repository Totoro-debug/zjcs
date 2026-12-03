"""Check the complete island source closure against its verified official inputs."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class IslandSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof = json.loads((ROOT / 'assets/reference/official-map/current-map10-story-source-manifest.json').read_bytes())
        cls.data = json.loads((ROOT / cls.proof['output']['path']).read_bytes())

    def test_input_identity(self):
        self.assertEqual(self.proof['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        for name, digest in {**self.proof['sources'], self.proof['output']['path']: self.proof['output']['sha256']}.items():
            with self.subTest(path=name):
                self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), digest)

    def test_graph_closure(self):
        names = {r['StoryName'] for r in self.data['storyRows']}
        self.assertEqual(names, set(self.data['graphs']))
        self.assertEqual(names, set(self.data['serverRecords']))
        for name, graph in self.data['graphs'].items():
            nodes = graph['nodes']
            for node in nodes.values():
                for port in node['ports'].values():
                    for link in port['connections']:
                        with self.subTest(story=name, node=node['NodeId']):
                            self.assertIn(link['node'], nodes)
                            self.assertIn(link['port'], nodes[link['node']]['ports'])

    def test_text_and_reward_closure(self):
        dialogs = {(r['StoryName'], r['Id']) for r in self.data['dialogues']}
        options = {(r['StoryName'], r['Id']) for r in self.data['storyOptions']}
        rewards = {r['Id'] for r in self.data['fixedRewards']}
        missing = []
        for name, graph in self.data['graphs'].items():
            for node in graph['nodes'].values():
                with self.subTest(story=name, node=node['NodeId']):
                    if node['_type'] in ('DialogNode', 'OptionDialogNode'):
                        if (name, node['DialogId']) not in dialogs:
                            missing.append(dict(story=name, nodeId=node['NodeId'], dialogId=node['DialogId']))
                    if node['_type'] == 'OptionDialogNode':
                        for option in node['Options']:
                            self.assertIn((name, option), options)
                    if node['_type'] == 'GetFixAwardNode':
                        self.assertIn(node['AwardId'], rewards)
        for row in self.data['dialogues']:
            self.assertIn(f"dialog_{row['StoryName']}_{row['Id']}_{row['Order']}", self.data['localization'])
        # Keep the exact source omission visible; never fill it with invented text.
        self.assertEqual(missing, self.proof['missingDialogueRows'])
        self.assertEqual(missing, [dict(story='ChickChat2', nodeId=27, dialogId=0)])


if __name__ == '__main__':
    unittest.main()
