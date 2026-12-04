import unittest
from native_texture_reference_types import normalize, restore

A = 'a' * 32
B = 'b' * 32


class NativeTextureReferenceTypes(unittest.TestCase):
    def test_imported_texture_only(self):
        raw = ('    texture: {fileID: 2800000, guid: ' + A + ', type: 2}\n'
               '    native: {fileID: 2800000, guid: ' + B + ', type: 2}\n').encode()
        result, changes = normalize(raw, {A})
        self.assertEqual(result, raw.replace((A + ', type: 2').encode(), (A + ', type: 3').encode()))
        self.assertEqual(len(changes), 1)
        self.assertEqual(restore(result, changes), raw)

    def test_preserves_geometry_and_crlf(self):
        raw = ('  m_IndexBuffer: 010203\r\n  texture: {fileID: 2800000, guid: ' + A + ', type: 2}\r\n  pivot: {x: 0.5, y: 0.5}\r\n').encode()
        result, changes = normalize(raw, {A})
        self.assertEqual(sum(a != b for a, b in zip(raw, result)), 1)
        self.assertEqual(result.count(b'\r\n'), 3)
        self.assertEqual(restore(result, changes), raw)

    def test_imported_texture_already_correct(self):
        raw = ('texture: {fileID: 2800000, guid: ' + A + ', type: 3}\n').encode()
        self.assertEqual(normalize(raw, {A}), (raw, []))

    def test_other_subasset_and_opaque_text_unchanged(self):
        raw = ('sprite: {fileID: 21300000, guid: ' + A + ', type: 2}\n'
               'message: "{fileID: 2800000, guid: ' + A + ', type: 2}"\n').encode()
        self.assertEqual(normalize(raw, {A}), (raw, []))

    def test_multiple_references_and_tampered_journal(self):
        raw = (('  - {fileID: 2800000, guid: ' + A + ', type: 2}\n') * 2).encode()
        result, changes = normalize(raw, {A})
        self.assertEqual(len(changes), 2)
        self.assertEqual(restore(result, changes), raw)
        with self.assertRaises(ValueError): restore(result, changes + changes[:1])
        with self.assertRaises(ValueError): restore(result.replace(A.encode(), B.encode(), 1), changes)
        with self.assertRaises(ValueError): normalize(raw, {'invalid-guid'})


if __name__ == '__main__':
    unittest.main()
