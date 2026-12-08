"""Remove only obsolete reward prefab copies already replaced by current effects."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_source import ROOT, OfficialSource

GRAPHS = 'assets/reference/dungeon-ui/current-reward-prefab-graphs-source-manifest.json'
EFFECTS = 'assets/reference/dungeon-ui/current-effects-source-manifest.json'
CATALOG = 'unity/Assets/Game/Resources/Dungeons/Effects/catalog.json'
RECEIPT = 'assets/reference/dungeon-ui/current-reward-duplicate-retirement-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def retire():
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    assert not (ROOT / RECEIPT).exists()
    graphs, effects = json.loads(read(GRAPHS)), json.loads(read(EFFECTS))
    assert graphs['manifest'] == effects['manifest'] == source.version
    assert graphs['apk_sha256'] == effects['apk_sha256'] == source.apk_sha256
    installed = {r['path']: r['sha256'] for r in effects['installed_outputs']}
    catalog_raw = read(CATALOG)
    assert sha(catalog_raw) == installed[CATALOG]
    catalog = json.loads(catalog_raw)
    assert catalog['manifest'] == source.version
    retired, outputs, tokens = [], [], []
    for row in graphs['outputs']:
        old = row['path']
        assert old.startswith('unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/GameObject/')
        name = Path(old).stem
        replacement, = [r for r in effects['prefabs'] if r['name'] == name]
        assert replacement['source'] == row['source']
        assert replacement['object_sha256'] == row['native_objects'][row['source']['path_id']]['sha256']
        resource = replacement['resource']
        assert resource == 'Dungeons/Effects/Prefabs/' + name
        assert resource == catalog['defaultQualityChange'] or resource in [r['effect'] for r in catalog['resultQualityChanges']]
        target = 'unity/Assets/Game/Resources/' + resource + '.prefab'
        for path in (target, target + '.meta'):
            raw = read(path)
            assert sha(raw) == installed[path]
            outputs.append(dict(path=path, sha256=sha(raw)))
        for path, expected in ((old, row['sha256']), (old + '.meta', row['meta_sha256'])):
            assert sha(read(path)) == expected
            retired.append(dict(path=path, sha256=expected, replacement=target))
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / (old + '.meta')).read_bytes())[1].decode() == row['guid']
        tokens.extend((row['guid'], old.removeprefix('unity/Assets/Game/Resources/').removesuffix('.prefab')))
    assert len(retired) == 8
    command = ['rg', '-l', '|'.join(re.escape(t) for t in tokens), 'unity/Assets', 'scripts']
    for pattern in ('*.prefab', '*.unity', '*.json', '*.cs', '*.asset', '*.py', '*.controller', '*.anim', '*.playable', '*.mat'):
        command.extend(('-g', pattern))
    scan = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert scan.returncode == 1 and not scan.stdout and not scan.stderr, (scan.returncode, scan.stdout, scan.stderr)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in retired:
        path = (ROOT / row['path']).resolve()
        assert path.is_relative_to((ROOT / 'unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/GameObject').resolve())
        assert row['path'] not in dirty and row['path'] + '.meta' not in dirty
    for row in retired:
        (ROOT / row['path']).unlink()
    (ROOT / RECEIPT).write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        inputs={p: h for p, h in inputs.items() if p not in {r['path'] for r in retired}},
        retired=retired, outputs=outputs, configuration=dict(path=CATALOG, sha256=sha(catalog_raw)),
        reference_scan=dict(command=command, exit_code=scan.returncode),
        operation='Retire only four unreferenced historical reward prefab copies and their metadata after authenticating complete current native graphs, installed replacements and the active effects catalog. Keep referenced dependencies. No new conversion or backup.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Retired four obsolete reward prefab copies and their metadata.', flush=True)


if __name__ == '__main__':
    retire()
