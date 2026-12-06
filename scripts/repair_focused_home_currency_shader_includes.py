"""Copy the snapshot's textual shader includes into the focused project."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from official_apk import ROOT


def repair(work, snapshot):
    work, snapshot = work.resolve(), snapshot.resolve()
    assert work.parent == snapshot.parent == (ROOT / 'output/validation').resolve()
    source, project = snapshot / 'source/unity', work / 'focused-unity'
    overlay_path = work / 'focused-currency-overlay.json'
    overlay = json.loads(overlay_path.read_bytes())
    assert not overlay.get('shader_include_repair') and Path(overlay['project']).resolve() == project
    names = subprocess.check_output(['rg', '--files', '--no-ignore', 'Assets', '-g', '*.cginc',
        '-g', '*.hlsl', '-g', '*.glslinc'], cwd=source).decode().splitlines()
    index_name = 'Assets/Game/Resources/Combat/passive-property-packs.json'
    index = json.loads((source / index_name).read_bytes())
    names.append(index_name)
    for resource in index['resources']:
        names.extend('Assets/Game/Resources/' + resource + suffix + '.json' for suffix in ('', '-source-manifest'))
    copied = {}
    for name in names:
        original = source / name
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
    overlay['shader_include_repair'] = copied
    overlay['asset_paths'] = sorted(set(overlay['asset_paths']) | set(copied))
    overlay['asset_count'] = len(overlay['asset_paths'])
    overlay_path.write_text(json.dumps(overlay, indent=2) + '\n', encoding='utf8')
    print('Restored snapshot shader includes and passive skill resource closure:', len(copied), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--snapshot', required=True, type=Path)
    args = parser.parse_args()
    repair(args.work, args.snapshot)
