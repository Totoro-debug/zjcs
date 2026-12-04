"""Refresh selected existing key/text JSON catalogs from the pinned Chinese inputs."""
import argparse
import json
from pathlib import Path
import subprocess

from npc_travel_language import language
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import sha, encode


def entries(value):
    if isinstance(value, dict):
        assert all(isinstance(k, str) and isinstance(v, str) for k, v in value.items())
        return list(value.items())
    assert isinstance(value, list)
    assert all(isinstance(r, dict) and set(r) == {'key', 'text'} and isinstance(r['key'], str)
        and isinstance(r['text'], str) for r in value)
    assert len({r['key'] for r in value}) == len(value)
    return [(r['key'], r['text']) for r in value]


def refresh(work, paths, receipt):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve())
    target = (ROOT / receipt).resolve()
    assert target.is_relative_to((ROOT / 'assets/reference').resolve()) and not target.exists()
    work.mkdir(parents=True, exist_ok=True)
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z']).decode().split('\0'))
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    source = OfficialSource()
    inputs, before, catalogs = {}, {}, {}
    assert paths and len(paths) == len(set(paths))
    for path in paths:
        assert path.startswith('unity/Assets/') and path.endswith('.json') and path in tracked
        assert path not in dirty and path + '.meta' not in dirty, ('Concurrent text edit', path)
        raw = (ROOT / path).read_bytes()
        old = json.loads(raw)
        assert set(old) == {'manifest', 'texts'} and old['manifest'] != source.version
        entries(old['texts'])
        before[path], catalogs[path] = raw, old
    keys = {key for value in catalogs.values() for key, _ in entries(value['texts'])}
    current, origins = language(keys, source)
    assert keys == set(current), ('Review removed official text keys', keys - current.keys())
    assert all(r['manifest'] == source.version for r in origins.values())
    outputs, payloads = [], {}
    for path, old in catalogs.items():
        rows = entries(old['texts'])
        texts = {key: current[key] for key, _ in rows} if isinstance(old['texts'], dict) else [dict(key=key, text=current[key]) for key, _ in rows]
        new = dict(manifest=source.version, texts=texts)
        payload = (json.dumps(new, ensure_ascii=False, indent=2) + '\n').encode()
        if b'\r\n' in before[path]:
            payload = payload.replace(b'\n', b'\r\n')
        meta = (ROOT / (path + '.meta')).read_bytes()
        outputs.append(dict(path=path, previous_sha256=sha(before[path]), sha256=sha(payload), meta_sha256=sha(meta),
            keys=[key for key, _ in rows], changed_texts=[key for key, text in rows if text != current[key]],
            layout='map' if isinstance(old['texts'], dict) else 'rows',
            format='Existing manifest/texts JSON and ordered string key/text rows or dictionary; original resource GUID retained'))
        payloads[path] = payload
        inputs[path + '.meta'] = sha(meta)
    for path in ('official-source.json', 'scripts/refresh_current_text_catalogs.py', 'scripts/npc_travel_language.py',
            'scripts/official_bundle_reader.py', 'scripts/official_source.py'):
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    backup = work / 'preimages'
    for row in outputs:
        path = row['path']
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        snapshot = backup / path
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.write_bytes(before[path])
        assert sha(snapshot.read_bytes()) == row['previous_sha256']
    (backup / 'completed.json').write_bytes(encode(dict(outputs=outputs)))
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, language_inputs=origins,
        operation='Replace only selected installed historical text catalogs with their exact current official Chinese entries. Preserve existing keys, order, JSON schema, line endings, paths and Unity metadata; update the source marker. No new text keys or unused language exports. Same format: no runtime validation.')
    (work / 'current-text-catalogs-plan.json').write_bytes(encode(result))
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        (ROOT / row['path']).write_bytes(payloads[row['path']])
    target.write_bytes(encode(result))
    print('Refreshed existing text catalogs:', len(outputs), 'keys:', len(keys), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--path', action='append', required=True)
    parser.add_argument('--receipt', required=True)
    args = parser.parse_args()
    refresh(args.work, args.path, args.receipt)
