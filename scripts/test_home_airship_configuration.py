"""Protect locally edited configuration outputs during a source refresh."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch
import uuid

import prepare_home_airship_configuration as subject
from validation_workspace import validation_root


class AirshipConfigurationRefreshTests(unittest.TestCase):
    def setUp(self):
        self.work = validation_root() / ('airship-config-guards-' + uuid.uuid4().hex)
        self.work.mkdir()
        (self.work / '.zjcs-validation.json').write_text(json.dumps(dict(format=1, repository=str(subject.ROOT))))
        self.project = self.work / 'unity'
        self.previous = json.loads((subject.ROOT / 'assets/reference/home-airship-config-source-manifest.json').read_bytes())['outputs']
        self.files = {}
        for name in self.previous:
            path = self.project / name.removeprefix('unity/')
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((subject.ROOT / name).read_bytes())
            self.files[name] = path
        self.tables = json.loads((subject.ROOT / 'unity/Assets/Game/Resources/Home/Airship/airship-config.json').read_bytes())['tables']
        self.tables['activity_airship_banner'][0]['Order'] += 1
        self.extracted = patch.object(subject, 'extract', return_value=dict(
            tables=self.tables, official_manifest=current_version(), sources={}, source_code_sha256={}, verified_code_inputs={}))
        self.extracted.start()

    def tearDown(self):
        self.extracted.stop()
        assert self.work.resolve().is_relative_to(validation_root())
        shutil.rmtree(self.work)

    def snapshot(self):
        return {name: path.read_bytes() for name, path in self.files.items()}

    def test_local_edit_prevents_every_write(self):
        last = self.files['unity/Assets/Game/Resources/Home/Airship/airship-config.json.meta']
        last.write_bytes(last.read_bytes() + b'# local edit\n')
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, 'Preserve changed configuration output'):
            subject.prepare(self.project, previous_outputs=self.previous)
        self.assertEqual(before, self.snapshot())

    def test_changed_output_set_prevents_every_write(self):
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, 'output set'):
            subject.prepare(self.project, previous_outputs={**self.previous, 'unity/Assets/unowned.txt': '0' * 64})
        self.assertEqual(before, self.snapshot())

    def test_owned_refresh_preserves_code_and_loading_ids(self):
        before = self.snapshot()
        result = subject.prepare(self.project, previous_outputs=self.previous)
        data = 'unity/Assets/Game/Resources/Home/Airship/airship-config.json'
        self.assertEqual(json.loads(self.files[data].read_bytes())['tables'], self.tables)
        self.assertEqual({k: v for k, v in before.items() if k != data},
                         {k: v for k, v in self.snapshot().items() if k != data})
        for name, digest in result['outputs'].items():
            self.assertEqual(hashlib.sha256((self.project / name).read_bytes()).hexdigest(), digest)


if __name__ == '__main__':
    unittest.main()
