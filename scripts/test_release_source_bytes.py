import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from release_source_bytes import prepare


class ReleaseSourceBytesTests(unittest.TestCase):
    def setUp(self):
        validation = Path(__file__).resolve().parents[1] / 'output/validation'
        validation.mkdir(parents=True, exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(prefix='source-bytes-', dir=validation)
        self.addCleanup(self.temporary.cleanup)
        self.source = Path(self.temporary.name) / 'source'
        self.quality_path = 'unity/Assets/Game/Resources/Combat/battle-skill-qualities.json'
        self.quality_bytes = b'{"manifest":"911_156995","items":[{"itemId":10078,"quality":2}]}\r\n'
        self.write(self.quality_path, self.quality_bytes)
        gradient = b'{}\n'
        self.write('unity/Assets/Official/Skills/skill-quality-gradient.json', gradient)
        self.write_json('unity/Assets/Official/Skills/source-manifest.json', {
            'files': [{'path': 'Assets/Official/Skills/skill-quality-gradient.json',
                       'sha256': self.digest(gradient), 'bytes': len(gradient)}]})
        self.write('unity/Assets/Official/Equipment/Runtime/equipment-runtime-rules.json', gradient)
        self.write_json('unity/Assets/Official/Equipment/Runtime/source-manifest.json', {
            'output': {'sha256': self.digest(gradient), 'bytes': len(gradient)}})
        self.write_json('assets/reference/skill-ui-native-data-source-manifest.json', {'inputs': []})
        self.write_json('unity/Assets/Game/Resources/Combat/battle-skill-qualities-source-manifest.json', {
            'manifest': '911_156995', 'output_sha256': self.digest(self.quality_bytes)})
        self.graphic_path = 'unity/Assets/Game/Resources/Combat/battle-hud-graphic-bindings.json'
        self.graphic_bytes = b'{"manifest":"854_156383","bindings":[]}\r\n'
        self.write(self.graphic_path, self.graphic_bytes.replace(b'\r\n', b'\n'))
        self.write_json('unity/Assets/Game/Resources/Combat/battle-hud-graphic-bindings-source-manifest.json', {
            'manifest': '854_156383', 'output_sha256': self.digest(self.graphic_bytes)})
        self.hud_path = 'unity/Assets/Official/Combat/HUD/panels-runtime.json'
        self.hud_bytes = b'{"manifest":"854_156383","panels":[1,2]}\r\n'
        original = b'{"panels":2}\n'
        self.write('unity/Assets/Official/Combat/HUD/panels.json', original)
        self.write(self.hud_path, self.hud_bytes.replace(b'\r\n', b'\n'))
        self.write_json('unity/Assets/Official/Combat/HUD/panels-runtime-source-manifest.json', {
            'source_path': 'Assets/Official/Combat/HUD/panels.json', 'source_sha256': self.digest(original),
            'output_path': 'Assets/Official/Combat/HUD/panels-runtime.json', 'output_sha256': self.digest(self.hud_bytes)})

        self.lookup_path = 'unity/Assets/Official/World/Map/14/SharedSerialization/Resources/Map14/SharedSerialization/formatter-map.json'
        self.lookup_bytes = b'{"type":"Common.GridTransformComponent"}\r\n'
        self.write(self.lookup_path, self.lookup_bytes.replace(b'\r\n', b'\n'))
        self.write_json('unity/Assets/Official/World/Map/14/SharedSerialization/Resources/Map14/SharedSerialization/catalog.json', {
            'LookupResource': 'Map14/SharedSerialization/formatter-map',
            'LookupSha256': self.digest(self.lookup_bytes)})

    @staticmethod
    def digest(raw):
        return hashlib.sha256(raw).hexdigest()

    def write(self, relative, raw):
        path = self.source / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)

    def write_json(self, relative, value):
        self.write(relative, json.dumps(value).encode('utf8'))

    def test_archived_combat_payloads_recover_exact_receipted_bytes(self):
        self.write(self.quality_path, self.quality_bytes.replace(b'\r\n', b'\n'))
        prepare(self.source)
        self.assertEqual((self.source / self.quality_path).read_bytes(), self.quality_bytes)
        self.assertEqual((self.source / self.graphic_path).read_bytes(), self.graphic_bytes)
        self.assertEqual((self.source / self.hud_path).read_bytes(), self.hud_bytes)
        prepare(self.source)
        self.assertEqual((self.source / self.quality_path).read_bytes(), self.quality_bytes)

    def test_changed_quality_content_is_rejected_without_rewriting_it(self):
        changed = self.quality_bytes.replace(b'"quality":2', b'"quality":3')
        self.write(self.quality_path, changed)
        with self.assertRaisesRegex(ValueError, 'Source bytes cannot be recovered'):
            prepare(self.source)
        self.assertEqual((self.source / self.quality_path).read_bytes(), changed)

    def test_shared_map_lookup_recovers_exact_bytes_and_can_be_rechecked(self):
        prepare(self.source)
        self.assertEqual((self.source / self.lookup_path).read_bytes(), self.lookup_bytes)
        prepare(self.source)
        self.assertEqual((self.source / self.lookup_path).read_bytes(), self.lookup_bytes)

    def test_changed_shared_map_lookup_is_rejected(self):
        changed = self.lookup_bytes.replace(b'GridTransformComponent', b'UnknownComponent')
        self.write(self.lookup_path, changed)
        with self.assertRaisesRegex(ValueError, 'Source bytes cannot be recovered'):
            prepare(self.source)
        self.assertEqual((self.source / self.lookup_path).read_bytes(), changed)

    def test_changed_hud_content_is_rejected_without_rewriting_it(self):
        changed = self.hud_bytes.replace(b'[1,2]', b'[1,3]')
        self.write(self.hud_path, changed)
        with self.assertRaisesRegex(ValueError, 'Source bytes cannot be recovered'):
            prepare(self.source)
        self.assertEqual((self.source / self.hud_path).read_bytes(), changed)


if __name__ == '__main__':
    unittest.main()
