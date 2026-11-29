import contextlib
import copy
import io
import json
import unittest

import verify_first_promotion_skill_sources as sources


class RecordedFirstPromotionSourcesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof = json.loads((sources.ROOT /
            'assets/reference/battle-rules/first-promotion-source-manifest.json').read_bytes())

    def verify(self, proof):
        with contextlib.redirect_stdout(io.StringIO()):
            return sources.verify_recorded_history(proof)

    def test_retained_source_covers_all_skills_and_entities(self):
        self.verify(self.proof)

    def test_changed_official_component_is_rejected(self):
        proof = copy.deepcopy(self.proof)
        entity = next(entity for fragment in proof['configuration']['fragments']
                      for key, entity in fragment['entities'].items() if key == '10500')
        entity['components']['FightSkillComponent']['ElementType'] = -1
        with self.assertRaisesRegex(AssertionError, 'Historical EC differs'):
            self.verify(proof)

    def test_missing_child_entity_is_rejected(self):
        proof = copy.deepcopy(self.proof)
        fragment = next(fragment for fragment in proof['configuration']['fragments']
                        if '10501' in fragment['entities'])
        del fragment['entities']['10501']
        with self.assertRaisesRegex(AssertionError, 'Historical entity scope changed'):
            self.verify(proof)

    def test_changed_skill_table_projection_is_rejected(self):
        proof = copy.deepcopy(self.proof)
        proof['skill_table']['verified_projection_sha256'] = '0' * 64
        with self.assertRaisesRegex(AssertionError, 'Historical skill table differs'):
            self.verify(proof)


if __name__ == '__main__':
    unittest.main()
