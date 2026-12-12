"""Source isolation and cache reuse tests for the worktree-free Unity exporter."""
import json
import os
import hashlib
import io
from pathlib import Path
import subprocess
import unittest
import threading
from unittest.mock import patch

from committed_unity_snapshot import checked_path, restore_lfs, snapshot
from official_source import current_version
from validation_workspace import temporary_validation_directory


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temp = temporary_validation_directory('unity-snapshot-')
        self.addCleanup(self.temp.cleanup)
        self.repository = Path(self.temp.name) / 'repository'
        self.repository.mkdir()
        self.git('init', '-q')
        self.git('config', 'user.name', 'Snapshot fixture')
        self.git('config', 'user.email', 'snapshot@example.invalid')
        self.git('config', 'core.autocrlf', 'true')
        self.workspace = self.repository / 'output/validation/snapshot-fixture'
        self.workspace.mkdir(parents=True)
        (self.workspace / '.zjcs-validation.json').write_text(json.dumps(
            dict(format=1, repository=str(self.repository))), 'utf8')
        (self.repository / '.gitignore').write_text('/output/\n')
        self.asset = self.repository / 'unity/Assets/测试.cs'
        self.asset.parent.mkdir(parents=True)
        self.asset.write_bytes(b'// original\nclass Test {}\n')
        self.commit('initial')

    def git(self, *arguments):
        return subprocess.check_output(['git', '-C', str(self.repository), *arguments]).decode().strip()

    def commit(self, message):
        self.git('add', '.')
        self.git('commit', '-qm', message)
        return self.git('rev-parse', 'HEAD')

    def test_committed_bytes_incremental_restore_and_no_worktree(self):
        before = self.git('worktree', 'list', '--porcelain')
        self.asset.write_bytes(b'// uncommitted\r\n')
        root = snapshot(self.repository, self.workspace)
        copied = root / self.asset.relative_to(self.repository)
        self.assertEqual(copied.read_bytes(), b'// original\nclass Test {}\n')
        self.assertFalse((root / '.git').exists())
        self.assertEqual(self.git('worktree', 'list', '--porcelain'), before)
        stamp = copied.stat().st_mtime_ns
        cache = root / 'unity/Library/cache'
        cache.parent.mkdir()
        cache.write_bytes(b'independent import cache')
        snapshot(self.repository, self.workspace)
        self.assertEqual(copied.stat().st_mtime_ns, stamp)
        copied.write_bytes(b'// mutated by build')
        snapshot(self.repository, self.workspace)
        self.assertEqual(copied.read_bytes(), b'// original\nclass Test {}\n')
        extra = copied.with_name('unexpected.cs')
        extra.write_bytes(b'class Unexpected {}')
        with self.assertRaisesRegex(ValueError, 'Unexpected snapshot input'):
            snapshot(self.repository, self.workspace)
        extra.unlink()
        self.asset.unlink()
        replacement = self.asset.with_name('Next.cs')
        replacement.write_bytes(b'class Next {}\n')
        commit = self.commit('replace source')
        snapshot(self.repository, self.workspace, commit)
        self.assertFalse(copied.exists())
        self.assertEqual((copied.parent / 'Next.cs').read_bytes(), b'class Next {}\n')
        self.assertEqual(cache.read_bytes(), b'independent import cache')
        self.assertEqual(self.git('worktree', 'list', '--porcelain').replace(commit, 'COMMIT'),
                         before.replace(before.split('HEAD ')[1].splitlines()[0], 'COMMIT'))

    def test_repository_source_configuration_first_export_and_update(self):
        configuration = self.repository / 'official-source.json'
        original = b'{"format":1,"active":"' + current_version().encode() + b'"}\n'
        configuration.write_bytes(original)
        first = self.commit('source configuration')
        configuration.write_bytes(b'{"active":"uncommitted"}\n')
        root = snapshot(self.repository, self.workspace, first)
        copied = root / 'official-source.json'
        self.assertEqual(copied.read_bytes(), original)
        receipt = json.loads((self.workspace / 'committed-source-snapshot.json').read_bytes())
        self.assertEqual(receipt['files']['official-source.json']['oid'],
                         self.git('rev-parse', first + ':official-source.json'))

        updated = b'{"format":2,"active":"' + current_version().encode() + b'"}\n'
        configuration.write_bytes(updated)
        second = self.commit('update source configuration')
        configuration.write_bytes(b'{"active":"another-uncommitted-source"}\n')
        snapshot(self.repository, self.workspace, second)
        self.assertEqual(copied.read_bytes(), updated)
        copied.write_bytes(b'build-mutated configuration')
        snapshot(self.repository, self.workspace, second)
        self.assertEqual(copied.read_bytes(), updated)

    def test_paths_and_workspace_ownership(self):
        for name in ('../outside', '/absolute', 'C:/outside', 'unity\\outside'):
            with self.assertRaises(ValueError):
                checked_path(self.workspace, name)
        with self.assertRaises(ValueError):
            snapshot(self.repository, self.repository)
        (self.workspace / '.zjcs-validation.json').write_text(json.dumps(
            dict(format=1, repository=str(self.workspace))), 'utf8')
        with self.assertRaisesRegex(ValueError, 'another repository'):
            snapshot(self.repository, self.workspace)

    def test_first_archive_drains_padding_before_waiting_for_git(self):
        archive = subprocess.check_output(['git', '-C', str(self.repository), 'archive', 'HEAD', '--', 'unity/Assets'])
        payload = archive + bytes(64 * 1024)

        class PaddedArchive:
            def __init__(self):
                self.stdout = io.BytesIO(payload)
                self.returncode = None

            def wait(self):
                if self.returncode is None:
                    # A Windows pipe writer can still be blocked on this tail
                    # after tarfile has recognized the archive terminator.
                    if self.stdout.tell() != len(payload):
                        raise AssertionError('Git archive output was not drained before waiting')
                    self.returncode = 0
                return self.returncode

            def poll(self):
                return self.returncode

            def terminate(self):
                self.returncode = -1

        process = PaddedArchive()
        original_popen = subprocess.Popen

        def start(arguments, *args, **kwargs):
            if 'archive' in arguments:
                return process
            return original_popen(arguments, *args, **kwargs)

        with patch('committed_unity_snapshot.subprocess.Popen', side_effect=start):
            root = snapshot(self.repository, self.workspace)
        self.assertEqual(process.returncode, 0)
        self.assertTrue(process.stdout.closed)
        self.assertEqual((root / self.asset.relative_to(self.repository)).read_bytes(), b'// original\nclass Test {}\n')

    def test_explicit_line_endings_and_lfs_payload(self):
        (self.repository / '.gitattributes').write_text('*.cs text eol=crlf\n')
        payload = b'local native texture payload\0' * 100
        digest = hashlib.sha256(payload).hexdigest()
        lfs = self.repository / '.git/lfs/objects' / digest[:2] / digest[2:4] / digest
        lfs.parent.mkdir(parents=True)
        lfs.write_bytes(payload)
        asset = self.asset.with_name('Texture.asset')
        asset.write_bytes(('version https://git-lfs.github.com/spec/v1\n'
                           f'oid sha256:{digest}\nsize {len(payload)}\n').encode())
        self.commit('native payload')
        root = snapshot(self.repository, self.workspace)
        self.assertEqual((root / self.asset.relative_to(self.repository)).read_bytes(),
                         b'// original\nclass Test {}\n')
        self.assertEqual((root / asset.relative_to(self.repository)).read_bytes(), payload)
        copied = root / asset.relative_to(self.repository)
        receipt = self.workspace / 'committed-source-snapshot.json'
        cached = json.loads(receipt.read_bytes())
        # Importing an existing working-source copy records the expanded blob's
        # identity rather than the commit's small LFS pointer identity.
        cached['files'][asset.relative_to(self.repository).as_posix()]['oid'] = 'expanded-copy'
        receipt.write_text(json.dumps(cached), 'utf8')
        stamp = copied.stat().st_mtime_ns
        with patch('committed_unity_snapshot.restore_lfs', side_effect=AssertionError('verified payload must be reused')):
            snapshot(self.repository, self.workspace)
        self.assertEqual(copied.stat().st_mtime_ns, stamp)
        self.assertEqual(copied.read_bytes(), payload)
        # Same-size corruption must still restore the committed bytes.
        copied.write_bytes(b'x' * len(payload))
        snapshot(self.repository, self.workspace)
        self.assertEqual(copied.read_bytes(), payload)

    def test_archive_ignores_lfs_filter_and_keeps_committed_raw_assets(self):
        asset = self.asset.with_name('Native.asset')
        asset.write_bytes(b'%YAML 1.1\n--- !u!1 &1\nGameObject: {}\n')
        (self.repository / '.gitattributes').write_text('*.asset filter=lfs\n')
        self.git('config', 'filter.lfs.process', '')
        self.git('config', 'filter.lfs.clean', 'cat')
        self.git('config', 'filter.lfs.required', 'false')
        self.commit('raw assets predating LFS attributes')
        self.git('config', 'filter.lfs.smudge', 'false')
        self.git('config', 'filter.lfs.required', 'true')
        root = snapshot(self.repository, self.workspace)
        self.assertEqual((root / asset.relative_to(self.repository)).read_bytes(), asset.read_bytes())
        self.assertEqual(self.git('config', 'filter.lfs.smudge'), 'false')
        self.assertEqual(self.git('config', 'filter.lfs.required'), 'true')

    def test_partial_first_export_reuses_verified_blobs_and_restores_missing_or_corrupt_inputs(self):
        missing = self.asset.with_name('Missing.cs')
        missing.write_bytes(b'class Missing {}\n')
        corrupt = self.asset.with_name('Corrupt.cs')
        corrupt.write_bytes(b'class Corrupt {}\n')
        self.commit('partial export inputs')
        root = snapshot(self.repository, self.workspace)
        receipt = self.workspace / 'committed-source-snapshot.json'
        cached = json.loads(receipt.read_bytes())
        for record in cached['files'].values():
            record.update(size=-1, mtime_ns=-1)
        receipt.write_text(json.dumps(cached), 'utf8')
        original = root / self.asset.relative_to(self.repository)
        stamp = original.stat().st_mtime_ns
        (root / missing.relative_to(self.repository)).unlink()
        (root / corrupt.relative_to(self.repository)).write_bytes(b'corrupt partial output')
        original_popen = subprocess.Popen

        def start(arguments, *args, **kwargs):
            if 'archive' in arguments:
                raise AssertionError('A partial export must not restart the whole archive')
            return original_popen(arguments, *args, **kwargs)

        with patch('committed_unity_snapshot.subprocess.Popen', side_effect=start):
            snapshot(self.repository, self.workspace)
        self.assertEqual(original.stat().st_mtime_ns, stamp)
        self.assertEqual((root / missing.relative_to(self.repository)).read_bytes(), b'class Missing {}\n')
        self.assertEqual((root / corrupt.relative_to(self.repository)).read_bytes(), b'class Corrupt {}\n')
        self.assertTrue(all(record['size'] >= 0 for record in json.loads(receipt.read_bytes())['files'].values()))

    def test_links_are_rejected_with_cached_parents(self):
        root = self.workspace
        verified = set()
        name = 'source/unity/Assets/Native/asset.cs'
        target = checked_path(root, name, verified)
        # Inventory may already have checked the parent when a source file is
        # replaced by a link. Each subsequent read/write must still refuse it.
        for predicate in ('is_symlink', 'is_junction'):
            with self.subTest(predicate=predicate):
                with patch.object(type(root), predicate, new=lambda path: path == target):
                    with self.assertRaisesRegex(ValueError, 'Linked snapshot path'):
                        checked_path(root, name, verified)
                # A new subtree below a verified directory needs its own check.
                linked = target.parent / 'linked'
                with patch.object(type(root), predicate, new=lambda path: path == linked):
                    with self.assertRaisesRegex(ValueError, 'Linked snapshot path'):
                        checked_path(root, 'source/unity/Assets/Native/linked/asset.cs', verified)
        for name in ('', '.', 'source/unity/Assets/Native/other.cs'):
            self.assertEqual(checked_path(root, name, verified), root / name)

    def prepare_working_lfs_payload(self):
        payload = b'original native texture\0' * 100
        digest = hashlib.sha256(payload).hexdigest()
        asset = self.asset.with_name('WorkingTexture.asset')
        asset.write_bytes(('version https://git-lfs.github.com/spec/v1\n'
                           f'oid sha256:{digest}\nsize {len(payload)}\n').encode())
        self.commit('working texture pointer')
        asset.write_bytes(payload)
        return asset, payload

    def test_first_export_reuses_verified_working_lfs_without_smudge(self):
        asset, payload = self.prepare_working_lfs_payload()
        original_run = subprocess.run

        def run(arguments, *args, **kwargs):
            if arguments[-2:] == ['lfs', 'smudge']:
                raise AssertionError('Verified working payload must not start Git LFS')
            return original_run(arguments, *args, **kwargs)

        with patch('committed_unity_snapshot.subprocess.run', side_effect=run):
            root = snapshot(self.repository, self.workspace)
        self.assertEqual((root / asset.relative_to(self.repository)).read_bytes(), payload)
        self.assertEqual(asset.read_bytes(), payload)

    def lock_snapshot_pointer(self, asset):
        import ctypes
        from ctypes import wintypes
        relative = asset.relative_to(self.repository).as_posix()
        pointer = self.git('show', 'HEAD:' + relative).encode() + b'\n'
        target = self.workspace / 'source' / relative
        target.parent.mkdir(parents=True)
        target.write_bytes(pointer)
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                      ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        kernel.CreateFileW.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.CloseHandle.restype = wintypes.BOOL
        # Permit readers/writers, but hold the exact Windows deletion/rename lease.
        handle = kernel.CreateFileW(str(target), 0x80000000, 3, None, 3, 0x80, None)
        if handle == wintypes.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        return target, pointer, lambda: kernel.CloseHandle(handle)

    @unittest.skipUnless(os.name == 'nt', 'Windows file sharing')
    def test_lfs_restore_completes_after_real_windows_file_lease_releases(self):
        asset, payload = self.prepare_working_lfs_payload()
        target, _, close = self.lock_snapshot_pointer(asset)
        release = threading.Timer(.2, close)
        release.start()
        try:
            restore_lfs(self.repository, target, asset.relative_to(self.repository).as_posix())
        finally:
            release.join()
        self.assertEqual(target.read_bytes(), payload)
        self.assertEqual(asset.read_bytes(), payload)
        self.assertFalse(target.with_name(target.name + '.snapshot-tmp').exists())

    @unittest.skipUnless(os.name == 'nt', 'Windows file sharing')
    def test_persistent_windows_file_lease_keeps_pointer_and_cleans_temporary_payload(self):
        asset, payload = self.prepare_working_lfs_payload()
        target, pointer, close = self.lock_snapshot_pointer(asset)
        try:
            with self.assertRaises(PermissionError):
                restore_lfs(self.repository, target, asset.relative_to(self.repository).as_posix())
        finally:
            close()
        self.assertEqual(target.read_bytes(), pointer)
        self.assertEqual(asset.read_bytes(), payload)
        self.assertFalse(target.with_name(target.name + '.snapshot-tmp').exists())

    def test_same_size_modified_working_payload_is_not_reused(self):
        asset, payload = self.prepare_working_lfs_payload()
        asset.write_bytes(b'x' * len(payload))
        original_run = subprocess.run

        def run(arguments, *args, **kwargs):
            if arguments[-2:] == ['lfs', 'smudge']:
                raise RuntimeError('Committed payload restoration is required')
            return original_run(arguments, *args, **kwargs)

        with patch('committed_unity_snapshot.subprocess.run', side_effect=run):
            with self.assertRaisesRegex(RuntimeError, 'restoration is required'):
                snapshot(self.repository, self.workspace)
        self.assertEqual(asset.read_bytes(), b'x' * len(payload))

    def test_working_payload_changed_during_copy_is_rejected(self):
        asset, payload = self.prepare_working_lfs_payload()

        def copy(source, target):
            Path(target).write_bytes(b'x' * len(payload))

        with patch('committed_unity_snapshot.shutil.copyfile', side_effect=copy):
            with self.assertRaisesRegex(ValueError, 'differs from committed pointer'):
                snapshot(self.repository, self.workspace)
        self.assertEqual(asset.read_bytes(), payload)

    def test_interrupted_first_export_reuses_verified_bytes_and_preserves_cache(self):
        with patch('committed_unity_snapshot.restore_lfs', side_effect=RuntimeError('interrupted')):
            with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                snapshot(self.repository, self.workspace)
        cache = self.workspace / 'source/unity/Library/cache'
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(b'independent import cache')
        copied = self.workspace / 'source' / self.asset.relative_to(self.repository)
        stamp = copied.stat().st_mtime_ns
        original_popen = subprocess.Popen
        archives = []

        def start(arguments, *args, **kwargs):
            if 'archive' in arguments:
                archives.append(arguments)
            return original_popen(arguments, *args, **kwargs)

        with patch('committed_unity_snapshot.subprocess.Popen', side_effect=start):
            root = snapshot(self.repository, self.workspace)
        self.assertEqual(len(archives), 0)
        self.assertEqual(copied.stat().st_mtime_ns, stamp)
        self.assertEqual((root / self.asset.relative_to(self.repository)).read_bytes(), b'// original\nclass Test {}\n')
        self.assertEqual(cache.read_bytes(), b'independent import cache')

    def test_resume_interrupted_incremental_export(self):
        root = snapshot(self.repository, self.workspace)
        added = self.asset.with_name('Added.cs')
        added.write_bytes(b'class Added {}\n')
        commit = self.commit('add source')
        with patch('committed_unity_snapshot.restore_lfs', side_effect=RuntimeError('interrupted')):
            with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                snapshot(self.repository, self.workspace, commit)
        self.assertTrue((root / added.relative_to(self.repository)).exists())
        snapshot(self.repository, self.workspace, commit)
        self.assertEqual((root / added.relative_to(self.repository)).read_bytes(), b'class Added {}\n')

    def case_fixture(self):
        folder = self.asset.parent / 'models'
        folder.mkdir()
        asset = folder / 'plane.asset'
        asset.write_bytes(b'original mesh bytes\n')
        meta = asset.with_suffix('.asset.meta')
        meta.write_bytes(b'fileFormatVersion: 2\nguid: 11111111111111111111111111111111\n')
        folder.with_suffix('.meta').write_bytes(b'fileFormatVersion: 2\nguid: 22222222222222222222222222222222\n')
        self.commit('original model')
        return asset, meta, snapshot(self.repository, self.workspace)

    def rename_case(self, source, target):
        self.assertTrue(source.resolve().is_relative_to(self.repository.resolve()))
        self.assertTrue(target.absolute().is_relative_to(self.repository.absolute()))
        temporary = source.with_name(source.name + '.case-temp')
        os.replace(source, temporary)
        os.replace(temporary, target)

    @unittest.skipUnless(os.name == 'nt', 'Windows case-preserving paths')
    def test_case_only_asset_and_meta_rename_can_be_repeated(self):
        self.git('config', 'core.ignorecase', 'false')
        asset, meta, root = self.case_fixture()
        renamed = asset.with_name('Plane.asset')
        self.rename_case(asset, renamed)
        self.rename_case(meta, renamed.with_suffix('.asset.meta'))
        commit = self.commit('rename model case')
        snapshot(self.repository, self.workspace, commit)
        copied = root / renamed.relative_to(self.repository)
        self.assertEqual(copied.read_bytes(), b'original mesh bytes\n')
        self.assertIn('Plane.asset', [entry.name for entry in copied.parent.iterdir()])
        self.assertNotIn('plane.asset', [entry.name for entry in copied.parent.iterdir()])
        self.assertEqual(copied.with_suffix('.asset.meta').read_bytes(), renamed.with_suffix('.asset.meta').read_bytes())
        snapshot(self.repository, self.workspace, commit)
        self.assertEqual(copied.read_bytes(), b'original mesh bytes\n')

    @unittest.skipUnless(os.name == 'nt', 'Windows case-preserving paths')
    def test_case_only_directory_rename_keeps_descendants_and_folder_meta(self):
        self.git('config', 'core.ignorecase', 'false')
        asset, _, root = self.case_fixture()
        previous = asset.parent
        renamed = previous.with_name('Models')
        self.rename_case(previous, renamed)
        self.rename_case(previous.with_suffix('.meta'), renamed.with_suffix('.meta'))
        # Windows resolves the old directory spelling too. Remove those index
        # names explicitly so the fixture commit contains only the new spelling.
        for path in (asset, asset.with_suffix('.asset.meta'), previous.with_suffix('.meta')):
            self.git('update-index', '--force-remove', '--', path.relative_to(self.repository).as_posix())
        commit = self.commit('rename model folder case')
        snapshot(self.repository, self.workspace, commit)
        copied = root / renamed.relative_to(self.repository)
        self.assertIn('Models', [entry.name for entry in copied.parent.iterdir()])
        self.assertNotIn('models', [entry.name for entry in copied.parent.iterdir()])
        self.assertEqual((copied / asset.name).read_bytes(), b'original mesh bytes\n')
        self.assertEqual(copied.with_suffix('.meta').read_bytes(), renamed.with_suffix('.meta').read_bytes())
        snapshot(self.repository, self.workspace, commit)

    @unittest.skipUnless(os.name == 'nt', 'Windows case-preserving paths')
    def test_case_rename_does_not_keep_real_deletions_or_stale_bytes(self):
        self.git('config', 'core.ignorecase', 'false')
        asset, meta, root = self.case_fixture()
        removed = asset.with_name('removed.asset')
        removed.write_bytes(b'removed mesh')
        self.commit('second model')
        snapshot(self.repository, self.workspace)
        renamed = asset.with_name('Plane.asset')
        self.rename_case(asset, renamed)
        self.rename_case(meta, renamed.with_suffix('.asset.meta'))
        renamed.write_bytes(b'updated mesh bytes\n')
        removed.unlink()
        commit = self.commit('rename update and delete')
        snapshot(self.repository, self.workspace, commit)
        self.assertEqual((root / renamed.relative_to(self.repository)).read_bytes(), b'updated mesh bytes\n')
        self.assertFalse((root / removed.relative_to(self.repository)).exists())
        snapshot(self.repository, self.workspace, commit)

    @unittest.skipUnless(os.name == 'nt', 'Windows case-insensitive collisions')
    def test_case_colliding_commit_is_rejected_before_snapshot_changes(self):
        root = snapshot(self.repository, self.workspace)
        before = (self.workspace / 'committed-source-snapshot.json').read_bytes()
        oid = self.git('rev-parse', 'HEAD:' + self.asset.relative_to(self.repository).as_posix())
        other = self.asset.with_suffix('.CS').relative_to(self.repository).as_posix()
        self.git('update-index', '--add', '--cacheinfo', '100644,' + oid + ',' + other)
        self.git('commit', '-qm', 'case-colliding fixture')
        with self.assertRaisesRegex(ValueError, 'collide on Windows'):
            snapshot(self.repository, self.workspace)
        self.assertEqual((self.workspace / 'committed-source-snapshot.json').read_bytes(), before)
        self.assertEqual((root / self.asset.relative_to(self.repository)).read_bytes(), b'// original\nclass Test {}\n')


if __name__ == '__main__':
    unittest.main()
