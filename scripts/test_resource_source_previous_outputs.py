"""Previous payload ledgers must never certify current installed resources."""
from official_source import current_version
import unittest

from inventory_resource_source_versions import records


class PreviousOutputSourceTests(unittest.TestCase):
    def test_current_manifest_does_not_promote_retained_or_retired_payloads(self):
        source = {
            'manifest': current_version(),
            'outputs': [{'path': 'unity/Assets/Official/Home/Current.asset', 'sha256': '1' * 64}],
            'retained_previous_outputs': {'unity/Assets/Official/Home/OldShared.asset': '2' * 64},
            'retired_previous_outputs': {'unity/Assets/Official/Home/OldUnused.asset': '3' * 64},
            'reused_previous_outputs': [{'path': 'unity/Assets/Official/Home/OldReuse.asset', 'sha256': '4' * 64}],
            'previous_output_references': {
                'unity/Assets/Official/Home/OldShared.asset': [
                    {'path': 'unity/Assets/Official/Home/OldConsumer.prefab', 'sha256': '5' * 64}]
            },
        }
        self.assertEqual(list(records(source)), [
            ('unity/Assets/Official/Home/Current.asset', '1' * 64, current_version(), '/outputs/0', None)])

    def test_explicit_current_output_can_certify_a_retained_path_independently(self):
        path = 'unity/Assets/Official/Home/Shared.asset'
        source = {
            'manifest': current_version(),
            'retained_previous_outputs': {path: '2' * 64},
            'replacements': {'outputs': [{'path': path, 'sha256': '7' * 64, 'meta_sha256': '8' * 64}]},
        }
        self.assertEqual(list(records(source)), [
            (path, '7' * 64, current_version(), '/replacements/outputs/0', '8' * 64)])

    def test_atlas_owner_evidence_does_not_certify_the_whole_font(self):
        source = {
            'manifest': current_version(),
            'outputs': [{'path': 'unity/Assets/Official/Atlas.asset', 'sha256': '1' * 64,
                'source_proofs': {'font_owner': {
                    'path': 'unity/Assets/Official/Font.asset', 'sha256': '2' * 64,
                    'source': {'manifest': current_version()}, 'object_sha256': '3' * 64}}}],
        }
        self.assertEqual(list(records(source)), [
            ('unity/Assets/Official/Atlas.asset', '1' * 64, current_version(), '/outputs/0', None)])


if __name__ == '__main__':
    unittest.main()
