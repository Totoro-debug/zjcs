"""Check native island banks against the fixed official inputs, not decoded clips."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from official_bundle_reader import OfficialBundleReader
from convert_wwise_android_package import convert_android_package_to_windows


class Map10NativeAudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof = json.loads((ROOT / 'assets/reference/official-map/map10-native-audio-source-manifest.json').read_bytes())
        cls.catalog = json.loads((ROOT / 'unity/Assets/Official/World/Map/10/Resources/Map10/Audio/native-sound.json').read_bytes())

    def test_source_identity_and_whole_native_packages(self):
        self.assertEqual(self.proof['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        for row in self.proof['inputs'] + self.proof['outputs'] + self.proof['tools']:
            self.assertEqual(hashlib.sha256((ROOT / row['path']).read_bytes()).hexdigest(), row['sha256'], row['path'])
        with OfficialBundleReader() as reader:
            for row in self.proof['packages']:
                raw = reader.read('WwiseBnk', row['original']).data
                self.assertEqual(hashlib.sha256(raw).hexdigest(), row['source']['sha256'])
                installed = ROOT / 'unity/Assets/Official/Combat/NativeSound/Packages' / (row['bank'] + '.pck')
                self.assertEqual(installed.read_bytes(), convert_android_package_to_windows(raw))

    def test_every_island_voice_and_original_music_action_is_bound(self):
        source = json.loads((ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json').read_bytes())
        before = {'FirstStory', 'RepaireFurniture2', 'InitialWeapon', 'FirstWearEquip', 'FirstEquipSkill', 'FirstEnterMap'}
        voices = {row['VoiceEventKey'] for row in source['dialogues']
            if row['StoryName'] not in before and row['DialogType'] == 1 and row['VoiceEventKey']}
        self.assertEqual(set(self.catalog['voices']), voices)
        events = {row['name']: row for row in self.catalog['events']}
        self.assertTrue(voices <= set(events))
        actions = {row['id']: row for row in self.proof['actions']}
        for name, kind, fade_ms in [('Play', 1027, 1000), ('Stop', 258, 250), ('Pause', 514, 250), ('Resume', 770, 500)]:
            event = events[self.catalog['music'][name + 'EventKey']]
            self.assertEqual(len(event['actions']), 1)
            fields = actions[event['actions'][0]]['fields']
            self.assertEqual([v for k, v, _ in fields if k == 'ulActionType'], [kind])
            self.assertEqual([v for k, v, _ in fields if k == 'pValue'], [fade_ms])
            self.assertEqual([v for k, v, _ in fields if k == 'eFadeCurve'], [1])
        stop = events[self.catalog['stopVoiceEvent']]
        self.assertEqual(len(stop['actions']), 2)
        for identifier in stop['actions']:
            fields = actions[identifier]['fields']
            self.assertEqual([v for k, v, _ in fields if k == 'ulActionType'], [258])
            self.assertEqual([v for k, v, _ in fields if k == 'pID'], [])


if __name__ == '__main__':
    unittest.main()
