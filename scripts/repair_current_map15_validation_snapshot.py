"""Overlay existing concurrent fixes for unrelated snapshot compilation errors."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT

RADAR = 'unity/Assets/Game/Editor/Map14/EntityRadar/Zjcs.Editor.Map14.EntityRadar.asmdef'
ICON = 'unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def repair(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    result = json.loads((work / 'map15-template-unity-exit.json').read_text('utf-8-sig'))
    assert result['exit_code'] == 1 and Path(result['project']).resolve() == (work / 'source/unity').resolve()
    log = (work / 'map15-template-unity.log').read_text('utf8', errors='replace')
    assert "error CS0246: The type or namespace name 'EquipmentIconAssets'" in log
    assert "error CS0234: The type or namespace name 'StorySourceFade'" in log
    root = work / 'source'
    before, after = json.loads((root / RADAR).read_bytes()), json.loads((ROOT / RADAR).read_bytes())
    assert 'Zjcs.Official.StorySourceFade' not in before['references']
    assert after['references'].count('Zjcs.Official.StorySourceFade') == 1
    after_copy = dict(after)
    after_copy['references'] = [r for r in after['references'] if r != 'Zjcs.Official.StorySourceFade']
    assert before == after_copy
    assert not (root / ICON).exists() and not (root / (ICON + '.meta')).exists()
    files = {}
    for path in (RADAR, ICON, ICON + '.meta'):
        raw = (ROOT / path).read_bytes()
        files[path] = sha(raw)
        (root / path).write_bytes(raw)
    for path, digest in files.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Concurrent edit', path)
    overlay_path = work / 'map15-template-overlay.json'
    overlay = json.loads(overlay_path.read_bytes())
    assert 'shared_compilation_overlays' not in overlay
    overlay['shared_compilation_overlays'] = files
    overlay_path.write_text(json.dumps(overlay, indent=2) + '\n', encoding='utf8')
    print('Overlaid existing shared compilation fixes in isolated snapshot:', len(files), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    repair(parser.parse_args().work)
