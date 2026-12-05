"""Previous payload ledgers must never certify current installed resources."""
import unittest

from inventory_resource_source_versions import records


class PreviousOutputSourceTests(unittest.TestCase):
    def test_current_manifest_does_not_promote_retained_or_retired_payloads(self):
        source = {
            'manifest': '911_156995',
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
            ('unity/Assets/Official/Home/Current.asset', '1' * 64, '911_156995', '/outputs/0', None)])

    def test_explicit_current_output_can_certify_a_retained_path_independently(self):
        path = 'unity/Assets/Official/Home/Shared.asset'
        source = {
            'manifest': '911_156995',
            'retained_previous_outputs': {path: '2' * 64},
            'replacements': {'outputs': [{'path': path, 'sha256': '7' * 64, 'meta_sha256': '8' * 64}]},
        }
        self.assertEqual(list(records(source)), [
            (path, '7' * 64, '911_156995', '/replacements/outputs/0', '8' * 64)])


if __name__ == '__main__':
    unittest.main()
