"""Protect native installation when Git still lists deleted working files."""
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import home_native_assets as installer
from validation_workspace import validation_root


class NativeAssetInstallTests(unittest.TestCase):
    def exercise(self, mode):
        with tempfile.TemporaryDirectory(prefix='native-installer-', dir=validation_root()) as temp:
            root = Path(temp).resolve()
            self.assertTrue(root.is_relative_to(validation_root().resolve()))
            staged, work = root / 'stage', root / 'work'
            staged.mkdir(); work.mkdir()
            payload = b'original native payload'
            metadata = b'fileFormatVersion: 2\nguid: 0123456789abcdef0123456789abcdef\n'
            (staged / 'selected.asset').write_bytes(payload)
            (staged / 'selected.asset.meta').write_bytes(metadata)
            outputs = {path.name: installer.sha(path.read_bytes()) for path in staged.iterdir()}
            # This cached path is deliberately absent in the live working tree.
            candidates = ['unity/Assets/deleted.asset.meta']
            for i in range(2 if mode == 'collision' else int(mode != 'new')):
                target = root / ('unity/Assets/Existing' + str(i) + '.asset')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b'other payload' if mode == 'different' else payload)
                meta = Path(str(target) + '.meta'); meta.write_bytes(metadata)
                candidates.append(meta.relative_to(root).as_posix())
            listed = SimpleNamespace(returncode=0, stdout=b'\0'.join(value.encode() for value in candidates) + b'\0')
            destination = root / 'unity/Assets/Selected'
            with patch.object(installer, 'ROOT', root), patch.object(installer.subprocess, 'run', return_value=listed):
                if mode in ('collision', 'different'):
                    with self.assertRaisesRegex(ValueError, 'GUID collision' if mode == 'collision' else 'different existing native payload'):
                        installer.install_staged_assets(work, staged, outputs, destination, 'fixture')
                    self.assertFalse(destination.exists())
                    self.assertEqual((root / 'unity/Assets/Existing0.asset').read_bytes(), b'other payload' if mode == 'different' else payload)
                    return
                installed = installer.install_staged_assets(work, staged, outputs, destination, 'fixture')
            target = destination / 'selected.asset' if mode == 'new' else root / 'unity/Assets/Existing0.asset'
            self.assertEqual(target.read_bytes(), payload)
            self.assertEqual(installed[target.relative_to(root).as_posix()], installer.sha(payload))
            self.assertFalse((root / candidates[0]).exists())
            if mode == 'reuse': self.assertFalse(destination.exists())

    def test_deleted_cached_metadata_does_not_block_install(self): self.exercise('new')
    def test_existing_identical_native_guid_is_reused(self): self.exercise('reuse')
    def test_live_native_guid_collision_still_fails(self): self.exercise('collision')
    def test_different_native_payload_is_preserved(self): self.exercise('different')


if __name__ == '__main__': unittest.main()
