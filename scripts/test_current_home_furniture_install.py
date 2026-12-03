import json
from pathlib import Path
import shutil
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import current_home_furniture_install as installer
from validation_workspace import validation_root


class FurnitureRollbackTests(unittest.TestCase):
    def run_plan(self, fail_backup):
        with tempfile.TemporaryDirectory(prefix='furniture-rollback-', dir=validation_root()) as temp:
            root = Path(temp)
            asset = root / 'unity/Assets/building.prefab'
            receipt = root / 'assets/reference/building.json'
            asset.parent.mkdir(parents=True)
            receipt.parent.mkdir(parents=True)
            asset.write_bytes(b'previous native building')
            receipt.write_bytes(b'{"previous":true}')
            work = root / 'work'
            work.mkdir()
            generator = root / 'generator.py'
            generator.write_bytes(b'# replacement generator')
            original_receipt = receipt.read_bytes()
            plan = dict(work=work, receipt=receipt, previous_raw=original_receipt,
                previous=dict(outputs={'unity/Assets/building.prefab': installer.sha(asset.read_bytes())}),
                staged=dict(manifest='selected', inputs={}, generator_sha256='generator',
                    prefabs=[dict(name='Bed', pointer={'guid': 'native'})], selections={'Bed': {}},
                    recovery={}, native_scripts={}, resources={}, audio={}),
                mapped=work / 'mapped', outputs={'building.prefab': 'new'},
                destination=asset.parent, mapping={}, label='Bed')
            copied = shutil.copy2

            def backup(src, dst):
                if fail_backup and Path(src) == receipt:
                    raise OSError('simulated backup disk failure')
                return copied(src, dst)

            def replace(*args, **kwargs):
                self.assertEqual((work / 'previous-assets/unity/Assets/building.prefab').read_bytes(),
                    b'previous native building')
                self.assertEqual((work / 'previous-assets/assets/reference/building.json').read_bytes(),
                    original_receipt)
                asset.write_bytes(b'new native building')
                return {'unity/Assets/building.prefab': installer.sha(asset.read_bytes())}

            with patch.object(installer, 'ROOT', root), patch.object(installer.shutil, 'copy2', side_effect=backup), \
                    patch.object(installer, 'install_staged_assets', side_effect=replace) as runtime_write:
                if fail_backup:
                    with self.assertRaisesRegex(OSError, 'backup disk failure'):
                        installer.install_replacement(plan, generator=generator)
                    runtime_write.assert_not_called()
                    self.assertEqual(asset.read_bytes(), b'previous native building')
                    self.assertEqual(receipt.read_bytes(), original_receipt)
                else:
                    result = installer.install_replacement(plan, generator=generator)
                    runtime_write.assert_called_once()
                    self.assertEqual(json.loads(receipt.read_bytes()), result)

    def test_runtime_write_waits_for_complete_verified_byte_backups(self):
        self.run_plan(False)

    def test_failed_backup_keeps_runtime_assets_and_receipt_untouched(self):
        self.run_plan(True)


class FurnitureDependencyTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='furniture-dependencies-', dir=validation_root())
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.root_patch = patch.object(installer, 'ROOT', self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)
        self.path = 'unity/Assets/building/image.asset'
        asset = self.root / self.path
        asset.parent.mkdir(parents=True)
        asset.write_bytes(b'current verified sprite')
        Path(str(asset) + '.meta').write_bytes(b'stable importer')
        self.previous = dict(outputs={self.path: installer.sha(b'historical sprite')})
        self.source = SimpleNamespace(version='current', apk_sha256='apk')
        self.row = dict(path=self.path, previous_sha256=self.previous['outputs'][self.path],
            sha256=installer.sha(asset.read_bytes()), meta_sha256=installer.sha(b'stable importer'))
        self.receipt = self.root / 'assets/reference/current-sprites.json'
        self.receipt.parent.mkdir(parents=True)

    def resolve(self, **identity):
        self.receipt.write_text(json.dumps(dict(manifest='current', apk_sha256='apk',
            outputs=[self.row], **identity)))
        return installer.previous_outputs(self.previous, self.source, [self.receipt])

    def test_accepts_exact_source_upgrade_and_keeps_its_receipt(self):
        expected, inputs = self.resolve()
        self.assertEqual(expected[self.path], self.row['sha256'])
        self.assertEqual(inputs, {'assets/reference/current-sprites.json': installer.sha(self.receipt.read_bytes())})
        self.assertEqual(self.previous['outputs'][self.path], installer.sha(b'historical sprite'))

    def test_rejects_unrelated_previous_output(self):
        self.row['previous_sha256'] = installer.sha(b'other building')
        with self.assertRaisesRegex(ValueError, 'does not continue'):
            self.resolve()

    def test_rejects_modified_current_output(self):
        (self.root / self.path).write_bytes(b'unsaved edits')
        with self.assertRaisesRegex(ValueError, 'dependency changed'):
            self.resolve()

    def test_rejects_modified_current_importer(self):
        (self.root / (self.path + '.meta')).write_bytes(b'changed identity')
        with self.assertRaisesRegex(ValueError, 'importer changed'):
            self.resolve()

    def test_rejects_receipt_from_another_source(self):
        self.source.version = 'different'
        with self.assertRaisesRegex(ValueError, 'another official source'):
            self.resolve()

    def test_ignores_outputs_owned_by_another_building(self):
        self.row['path'] = 'unity/Assets/other-building/image.asset'
        expected, inputs = self.resolve()
        self.assertEqual(expected, self.previous['outputs'])
        self.assertFalse(inputs)


if __name__ == '__main__':
    unittest.main()
