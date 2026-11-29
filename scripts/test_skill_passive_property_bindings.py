import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import prepare_skill_passive_property_bindings as bindings
from validation_workspace import temporary_validation_directory


class PassiveBindingReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = temporary_validation_directory('passive-binding-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.addCleanup(patch.stopall)
        patch.object(bindings, 'ROOT', self.root).start()
        folder = self.root / 'unity/Assets/Official/Combat'
        folder.mkdir(parents=True)
        for name in ('skill-rules', 'battle-rules', 'rules'):
            raw = b'{"fixture":1}'
            (folder / (name + '.json')).write_bytes(raw)
            (folder / (name + '-source-manifest.json')).write_text(json.dumps(dict(
                manifest='fixture', output_sha256=hashlib.sha256(raw).hexdigest())), encoding='utf8')
        character, combat = [], []
        for number, (target, source, name) in enumerate(bindings.BINDINGS, 1):
            guid = f'{number:032x}'
            (folder / (name + '.meta')).write_text('guid: ' + guid + '\n', encoding='utf8')
            character.append(f'  {target}: {{fileID: 4900000, guid: {guid}, type: 3}}')
            combat.append(f'  {source}: {{fileID: 4900000, guid: {guid}, type: 3}}')
        for name, rows in ((bindings.CHARACTER, character), (bindings.COMBAT, combat)):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('\n'.join(rows) + '\n', encoding='utf8')
        scope = self.root / 'assets/reference/battle-rules/first-promotion-growth-source-manifest.json'
        scope.parent.mkdir(parents=True)
        scope.write_text('{"fixture":"retained numeric scope"}', encoding='utf8')
        self.retained = bindings.prepare({'original_code': []})

    def test_unrelated_character_fields_do_not_change_binding_scope(self):
        path = self.root / bindings.CHARACTER
        path.write_text(path.read_text('utf8') + '  unrelatedCatalog: 42\n', encoding='utf8')
        bindings.verify_recorded(self.retained)

    def test_changed_payload_is_rejected_even_with_matching_new_manifest(self):
        folder = self.root / 'unity/Assets/Official/Combat'
        raw = b'{"fixture":2}'
        (folder / 'skill-rules.json').write_bytes(raw)
        (folder / 'skill-rules-source-manifest.json').write_text(json.dumps(dict(
            manifest='fixture', output_sha256=hashlib.sha256(raw).hexdigest())), encoding='utf8')
        with self.assertRaisesRegex(ValueError, 'Recorded passive binding scope differs: inputs'):
            bindings.verify_recorded(self.retained)

    def test_changed_resource_binding_is_rejected(self):
        path = self.root / bindings.CHARACTER
        path.write_text(path.read_text('utf8').replace(f'{1:032x}', 'f' * 32), encoding='utf8')
        with self.assertRaisesRegex(ValueError, 'bind the identical existing TextAsset'):
            bindings.verify_recorded(self.retained)

    def test_changed_numeric_scope_is_rejected(self):
        path = self.root / self.retained['selected_scope']['path']
        path.write_text('{"fixture":"different numeric scope"}', encoding='utf8')
        with self.assertRaisesRegex(ValueError, 'Recorded passive binding scope differs: selected_scope'):
            bindings.verify_recorded(self.retained)


if __name__ == '__main__':
    unittest.main()
