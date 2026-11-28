import json
from pathlib import Path
import shutil
import tempfile
import unittest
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


if __name__ == '__main__':
    unittest.main()
