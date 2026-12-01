"""Keep current code receipts verifiable after flattening the active cache."""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import official_source
from validation_workspace import temporary_validation_directory


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class PreparedSourceTests(unittest.TestCase):
    def setUp(self):
        self.directory = temporary_validation_directory('source-prepared-paths-')
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.cache = self.root / '.tools/source-packages'
        profile = dict(apk=dict(path='input.apk', manifest='builtin', sha256='apk'),
                       cloud_cache='cloud', manifests=[])
        (self.root / 'official-source.json').write_text(json.dumps(dict(
            active='current-version', profiles={'current-version': profile, 'history': profile})))
        self.root_patch = patch.object(official_source, 'ROOT', self.root)
        self.cache_patch = patch.object(official_source, 'CACHE', self.cache)
        self.root_patch.start()
        self.cache_patch.start()
        self.addCleanup(self.root_patch.stop)
        self.addCleanup(self.cache_patch.stop)

    def inputs(self, version, base):
        source = base / 'official-code/client-source/Example.cs'
        assembly = base / 'official-code/managed/decoded/Example.dll'
        source.parent.mkdir(parents=True)
        assembly.parent.mkdir(parents=True)
        source.write_bytes(b'official source bytes')
        assembly.write_bytes(b'opaque assembly bytes; never executed')
        assemblies = {'Example.dll': dict(decoded_sha256=digest(assembly.read_bytes()))}
        code = dict(manifest=version, apk_sha256='apk', assemblies=assemblies)
        code_path = base / 'code-manifest.json'
        code_path.write_text(json.dumps(code))
        archive = dict(manifest=version, apk_sha256='apk', assemblies=assemblies,
                       input_receipt=dict(path=code_path.relative_to(self.root).as_posix(),
                                          sha256=digest(code_path.read_bytes())),
                       projects=[dict(assembly='Example.dll', files=[dict(
                           path=source.relative_to(self.root).as_posix(), bytes=source.stat().st_size,
                           sha256=digest(source.read_bytes()))])])
        (base / 'client-decompilation-manifest.json').write_text(json.dumps(archive))
        return source, assembly

    def test_current_receipts_and_assembly_verify_without_version_directory(self):
        source, assembly = self.inputs('current-version', self.cache / 'current')
        result = official_source.OfficialSource().verify_code_files([source])
        self.assertEqual(result[assembly.relative_to(self.root).as_posix()], digest(assembly.read_bytes()))
        self.assertFalse((self.cache / 'current/current-version').exists())

    def test_historical_receipts_keep_their_separate_directory(self):
        source, _ = self.inputs('history', self.cache / 'current/history')
        self.assertIn(source.relative_to(self.root).as_posix(),
                      official_source.OfficialSource('history').verify_code_files([source]))

    def test_current_selector_rejects_historical_code(self):
        self.inputs('current-version', self.cache / 'current')
        source, _ = self.inputs('history', self.cache / 'current/history')
        with self.assertRaisesRegex(ValueError, 'outside the selected source'):
            official_source.OfficialSource().verify_code_files([source])

    def test_relocation_preserves_original_receipt_bytes_and_hashes(self):
        source, _ = self.inputs('current-version', self.cache / 'current')
        receipt = self.cache / 'current/client-decompilation-manifest.json'
        document = json.loads(receipt.read_bytes())
        # An original receipt keeps the location used when it was generated.
        for project in document['projects']:
            for entry in project['files']:
                entry['path'] = entry['path'].replace('/current/', '/current/current-version/', 1)
        document['input_receipt']['path'] = document['input_receipt']['path'].replace(
            '/current/', '/current/current-version/', 1)
        receipt.write_text(json.dumps(document))
        original = receipt.read_bytes()
        selected = official_source.OfficialSource()
        self.assertIn(source.relative_to(self.root).as_posix(), selected.verify_code_files([source]))
        self.assertEqual(receipt.read_bytes(), original)
        document['input_receipt']['sha256'] = '0' * 64
        receipt.write_text(json.dumps(document))
        with self.assertRaisesRegex(ValueError, 'decompilation and assembly receipts differ'):
            selected.verify_code_files([source])

    def test_moved_cache_still_rejects_modified_source_and_assembly(self):
        source, assembly = self.inputs('current-version', self.cache / 'current')
        selected = official_source.OfficialSource()
        original = source.read_bytes()
        source.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'differs from its official decompilation'):
            selected.verify_code_files([source])
        source.write_bytes(original)
        assembly.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Decoded official assembly changed'):
            selected.verify_code_files([source])

    def test_rewritten_receipt_paths_must_reconstruct_the_exact_original_hash(self):
        source, _ = self.inputs('current-version', self.cache / 'current')
        code = self.cache / 'current/code-manifest.json'
        original = code.read_bytes().replace(b'"assemblies":',
            b'"source": ".tools/source-packages/current/current-version/official-code/input", "assemblies":', 1)
        code.write_bytes(original.replace(b'/current/current-version/', b'/current/'))
        receipt = self.cache / 'current/client-decompilation-manifest.json'
        archive = json.loads(receipt.read_bytes())
        archive['input_receipt']['sha256'] = digest(original)
        receipt.write_text(json.dumps(archive))
        selected = official_source.OfficialSource()
        self.assertIn(source.relative_to(self.root).as_posix(), selected.verify_code_files([source]))
        code.write_bytes(code.read_bytes().replace(b'official-code/input', b'official-code/changed'))
        with self.assertRaisesRegex(ValueError, 'decompilation and assembly receipts differ'):
            selected.verify_code_files([source])


if __name__ == '__main__':
    unittest.main()
