import unittest

from prepare_battle_legacy_animation_bindings import bind_legacy_consumer


class LegacyConsumerTests(unittest.TestCase):
    def test_only_animation_consumer_changes_even_with_negative_local_id(self):
        source = ('--- !u!111 &-21\nAnimation:\n'
                  '  m_Animation: {fileID: 7400000, guid: original}\n'
                  '  m_Animations:\n  - {fileID: 7400000, guid: original}\n'
                  '--- !u!95 &22\nAnimator:\n'
                  '  m_Controller: {fileID: 9100000, guid: original}\n')
        result = bind_legacy_consumer(source, 'original', 'legacy')
        self.assertEqual(source.split('--- !u!95')[1], result.split('--- !u!95')[1])
        self.assertEqual(2, result.count('guid: legacy'))
        self.assertEqual(result, bind_legacy_consumer(result, 'original', 'legacy'))

    def test_ambiguous_or_missing_animation_consumer_is_rejected(self):
        block = '--- !u!111 &1\nAnimation:\n  m_Animation: {guid: original}\n'
        for text in ('--- !u!95 &2\nAnimator:\n  m_Controller: {guid: original}\n', block + block):
            with self.subTest(text=text), self.assertRaises(ValueError):
                bind_legacy_consumer(text, 'original', 'legacy')


if __name__ == '__main__':
    unittest.main()
