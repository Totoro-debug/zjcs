"""Recover existing Material history through the recorded texture GUID deduplication."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from refresh_current_material_property_maps import walk


SHARING = 'assets/reference/shared-textures-source-manifest.json'
COMMIT = '424471595dd52fc84a4e3fc5248c85dff218b4c1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def match_snapshot(raw, digest):
    if sha(raw) == digest:
        return raw, 'original'
    canonical = raw.replace(b'\r\n', b'\n')
    for candidate, mode in ((canonical, 'LF'), (canonical.replace(b'\n', b'\r\n'), 'CRLF')):
        if sha(candidate) == digest:
            return candidate, mode
    raise ValueError('Git snapshot does not match the recorded deduplication bytes')


def recover(work):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve())
    history_path = work / 'existing-material-history-selection.json'
    history = json.loads(history_path.read_bytes())
    sharing = json.loads((ROOT / SHARING).read_bytes())
    aliases = {r['source']['guid']: r['canonical']['guid'] for r in sharing['textures']}
    parent = subprocess.check_output(['git', 'rev-parse', COMMIT + '^'], cwd=ROOT).decode().strip()
    previous_rows = {r['path']: r for r in json.loads((work / 'remaining.json').read_bytes())['remaining']}
    selected = {r['path']: r for r in history['selected']}
    recovered = []
    for row in history['pending']:
        path = row['path']
        if path not in sharing['bindings']:
            continue
        transition = sharing['bindings'][path]
        raw = (ROOT / path).read_bytes()
        if transition['after'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
            continue
        git_before = subprocess.check_output(['git', 'show', parent + ':' + path], cwd=ROOT)
        git_after = subprocess.check_output(['git', 'show', COMMIT + ':' + path], cwd=ROOT)
        before, before_mode = match_snapshot(git_before, transition['before'])
        after, after_mode = match_snapshot(git_after, transition['after'])
        rewritten = re.sub(rb'guid: ([a-f0-9]{32})', lambda m: b'guid: ' + aliases.get(m[1].decode(), m[1].decode()).encode(), before)
        assert rewritten == after, ('Deduplication changed more than texture GUIDs', path)
        original = []
        original_hashes = {sha(before), sha(before.replace(b'\r\n', b'\n')), sha(git_before)}
        for name in previous_rows[path]['owners']:
            doc = json.loads((ROOT / name).read_bytes())
            for value, ptr in walk(doc):
                if value.get('path') == path and value.get('sha256') in original_hashes:
                    original.append(dict(receipt=name, pointer=ptr + '/sha256', sha256=value['sha256']))
                elif value.get(path) in original_hashes:
                    original.append(dict(receipt=name, pointer=ptr + '/' + path.replace('~', '~0').replace('/', '~1'), sha256=value[path]))
        assert original, ('Recover original installed Material receipt', path)
        meta = (ROOT / (path + '.meta')).read_bytes()
        old_meta = subprocess.check_output(['git', 'show', parent + ':' + path + '.meta'], cwd=ROOT)
        assert sha(old_meta) in (sha(meta), sha(meta.replace(b'\r\n', b'\n'))), path
        proof = dict(receipt=SHARING, pointer='/bindings/' + path.replace('~', '~0').replace('/', '~1'),
            record=transition, git_commit=COMMIT, git_parent=parent,
            before_sha256=sha(before), after_sha256=sha(after),
            git_before_sha256=sha(git_before), git_after_sha256=sha(git_after),
            snapshot_newlines=dict(before=before_mode, after=after_mode),
            generator=dict(path='scripts/recover_material_deduplication_history.py', sha256=sha(Path(__file__).read_bytes())))
        selected[path] = dict(path=path, historical=original, previous_sha256=sha(raw), meta_sha256=sha(meta), transition=proof)
        recovered.append(path)
    history['selected'] = list(selected.values())
    history['pending'] = [r for r in history['pending'] if r['path'] not in recovered]
    history_path.write_bytes((json.dumps(history, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Recovered Materials through exact GUID-only deduplication:', len(recovered), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    recover(args.work)
