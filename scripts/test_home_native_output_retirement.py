import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import home_native_output_retirement as retirement
from validation_workspace import temporary_validation_directory


class NativeRetirementTests(unittest.TestCase):
    def setUp(self):
        self.directory = temporary_validation_directory('native-retirement-')
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.work = self.root / 'output/validation/test'
        self.work.mkdir(parents=True)
        (self.work / '.zjcs-validation.json').write_text(json.dumps(dict(format=1, repository=str(self.root))))
        self.destination = self.root / 'unity/Assets/Building'
        self.destination.mkdir(parents=True)
        self.receipt = self.root / 'assets/reference/building.json'
        self.receipt.parent.mkdir(parents=True)
        tool = self.root / 'scripts/home_native_output_retirement.py'
        tool.parent.mkdir(parents=True)
        tool.write_bytes(Path(retirement.__file__).read_bytes())
        self.tool_patch = patch.object(retirement, '__file__', str(tool))
        self.root_patch = patch.object(retirement, 'ROOT', self.root)
        self.source_patch = patch.object(retirement, 'OfficialSource', return_value=SimpleNamespace(version='current'))
        self.root_patch.start(); self.source_patch.start(); self.tool_patch.start()
        self.addCleanup(self.root_patch.stop); self.addCleanup(self.source_patch.stop); self.addCleanup(self.tool_patch.stop)
        self.previous = {}

    def asset(self, name, token, reference=None):
        path = self.destination / (name + '.asset')
        path.write_text('payload' + (('\nguid: ' + reference) if reference else ''))
        meta = Path(str(path) + '.meta')
        meta.write_text('guid: ' + token + '\n')
        for value in (path, meta):
            self.previous[value.relative_to(self.root).as_posix()] = retirement.sha(value.read_bytes())
        return path

    def run_retirement(self):
        self.receipt.write_text(json.dumps(dict(manifest='current', inputs={}, retained_previous_outputs=self.previous)))
        return retirement.retire(self.work, receipt=self.receipt, destination=self.destination)

    def test_removes_unrooted_cycle_and_preserves_shared_dependency_closure(self):
        a = self.asset('A', 'a' * 32, 'b' * 32)
        b = self.asset('B', 'b' * 32, 'a' * 32)
        c = self.asset('C', 'c' * 32, 'd' * 32)
        d = self.asset('D', 'd' * 32)
        (self.root / 'unity/Assets/Shared.prefab').write_text('guid: ' + 'c' * 32)
        result = self.run_retirement()
        self.assertFalse(a.exists()); self.assertFalse(b.exists())
        self.assertTrue(c.exists()); self.assertTrue(d.exists())
        self.assertEqual(len(result['retired_previous_outputs']), 4)
        self.assertEqual(len(result['retained_previous_outputs']), 4)

    def test_modified_payload_stops_before_any_deletion(self):
        a = self.asset('A', 'a' * 32)
        b = self.asset('B', 'b' * 32)
        b.write_text('unsaved edit')
        with self.assertRaises(AssertionError):
            self.run_retirement()
        self.assertTrue(a.exists()); self.assertEqual(b.read_text(), 'unsaved edit')

    def test_scan_failure_stops_before_deletion(self):
        a = self.asset('A', 'a' * 32)
        with patch.object(retirement.subprocess, 'run', return_value=SimpleNamespace(returncode=2, stderr=b'failed')):
            with self.assertRaises(AssertionError):
                self.run_retirement()
        self.assertTrue(a.exists())

    def test_removes_empty_owned_folder_and_preserves_nonempty_root_importer(self):
        self.asset('A', 'a' * 32)
        old = self.destination / 'Old'
        old.mkdir()
        old_meta = Path(str(old) + '.meta')
        root_meta = Path(str(self.destination) + '.meta')
        for meta in (old_meta, root_meta):
            meta.write_text('guid: ' + 'e' * 32 + '\nfolderAsset: yes\n')
            self.previous[meta.relative_to(self.root).as_posix()] = retirement.sha(meta.read_bytes())
        (self.destination / 'current.asset').write_text('current output')
        result = self.run_retirement()
        self.assertFalse(old.exists()); self.assertFalse(old_meta.exists())
        self.assertTrue(root_meta.exists())
        self.assertIn(old_meta.relative_to(self.root).as_posix(), result['retired_previous_outputs'])


if __name__ == '__main__':
    unittest.main()
