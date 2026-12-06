"""Restore the actual dynamic text and stamina resources to the test project."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT


def repair(work, snapshot):
    work, snapshot = work.resolve(), snapshot.resolve()
    assert work.parent == snapshot.parent == (ROOT / 'output/validation').resolve()
    source, project = snapshot / 'source/unity', work / 'focused-unity'
    overlay_path = work / 'focused-currency-overlay.json'
    overlay = json.loads(overlay_path.read_bytes())
    assert Path(overlay['project']).resolve() == project
    paths = [source / p for p in ('Assets/Game/Resources/Home/item-auto-increase.json',
        'Assets/Game/Resources/Map14/world-alone-preparation.json',
        'Assets/Game/Resources/Map16/world-alone-configuration.json',
        'Assets/Game/Resources/Treasure/treasure-task-data.json')]
    paths.extend(p for p in (source / 'Assets/TextMesh Pro/Resources').rglob('*') if p.is_file() and not p.name.endswith('.meta'))
    copied = {}
    for original in paths:
        relative = original.relative_to(source)
        target = project / relative
        if target.exists():
            assert target.read_bytes() == original.read_bytes(), relative
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, target)
        meta = Path(str(original) + '.meta')
        if meta.is_file():
            shutil.copy2(meta, Path(str(target) + '.meta'))
        copied[relative.as_posix()] = hashlib.sha256(original.read_bytes()).hexdigest()
    assert copied
    overlay['runtime_resource_repair'] = copied
    overlay['asset_paths'] = sorted(set(overlay['asset_paths']) | set(copied))
    overlay['asset_count'] = len(overlay['asset_paths'])
    overlay_path.write_text(json.dumps(overlay, indent=2) + '\n', encoding='utf8')
    print('Restored actual dynamic text and stamina resources:', len(copied), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--snapshot', required=True, type=Path)
    args = parser.parse_args()
    repair(args.work, args.snapshot)
