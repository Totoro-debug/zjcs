"""Stage the existing timeline catalog binding for its current PNG source."""
from official_source import current_version
import argparse
import copy
import hashlib
import json
import re
import subprocess
from pathlib import Path
from official_apk import ROOT

CATALOG = 'unity/Assets/Official/Combat/Timeline/Resources/Combat/OfficialBattleTimelineAssets.asset'
SOURCE = 'unity/Assets/Official/Combat/Timeline/Resources/Combat/battle-timeline.json'
HISTORY = 'assets/reference/battle-hud/timeline-native-source-manifest.json'
CURRENT = 'assets/reference/current-material-png-dependencies-source-manifest.json'
PNG_RECEIPT = 'assets/reference/current-single-mip-png-materials-source-manifest.json'
REVISION = '0f0e0ffe4a^'


def sha(value):
    return hashlib.sha256(value).hexdigest()


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    stage_dir = work / 'current-timeline-binding-stage'
    assert not stage_dir.exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    current, history = json.loads(read(CURRENT)), json.loads(read(HISTORY))
    png_receipt = json.loads(read(PNG_RECEIPT))
    assert current['manifest'] == png_receipt['manifest'] == current_version()
    change, = [row for row in current['outputs'] if row['path'] == SOURCE]
    assert change['changed_fields'] == ['/textures/8']
    previous = subprocess.check_output(['git', 'show', REVISION + ':' + SOURCE], cwd=ROOT)
    present = read(SOURCE)
    assert sha(previous) == change['previous_sha256'] == history['input_sha256']
    assert sha(present) == change['sha256']
    old, new = json.loads(previous), json.loads(present)
    assert len(old['textures']) > 8 and old['textures'][8]['sha256'] != new['textures'][8]['sha256']
    png = 'unity/' + new['textures'][8]['path']
    assert sha(read(png)) == new['textures'][8]['sha256']
    assert new['textures'][8]['sha256'] in json.dumps(png_receipt)
    adjusted = copy.deepcopy(old)
    adjusted['textures'][8]['sha256'] = new['textures'][8]['sha256']
    assert adjusted == new, 'Unexpected timeline data change'
    old_asset, meta = read(CATALOG), read(CATALOG + '.meta')
    recorded, = [row for row in history['outputs'] if row['path'] == CATALOG]
    assert sha(old_asset) == recorded['sha256']
    match = re.search(rb'(?m)^  SourceSha256: ([0-9a-f]{64})$', old_asset)
    assert match and match[1].decode() == sha(previous)
    new_asset = old_asset[:match.start(1)] + sha(present).encode() + old_asset[match.end(1):]
    read('scripts/stage_current_timeline_binding.py')
    for name, digest in inputs.items(): assert sha((ROOT / name).read_bytes()) == digest, name
    stage_dir.mkdir()
    (stage_dir / 'OfficialBattleTimelineAssets.asset').write_bytes(new_asset)
    plan = dict(manifest=current_version(), inputs=inputs, historical_revision=REVISION,
                historical_source_sha256=sha(previous), texture_path=png,
                output=dict(path=CATALOG, previous_sha256=sha(old_asset), sha256=sha(new_asset),
                            meta_sha256=sha(meta)),
                operation='Update the existing timeline catalog source hash after the verified current PNG replacement; preserve its other fields and bindings.')
    (stage_dir / 'plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Staged current timeline source binding; project files are unchanged.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work)
