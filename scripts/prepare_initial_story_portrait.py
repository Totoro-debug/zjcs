"""Append the selected original first-story portrait to the shared Home catalog."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from home_native_assets import install_staged_assets
from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_story_portrait_code import NAMES, port
from prepare_home_story_portrait_native import StoryPortraitBinding
from prepare_current_partner_native import documents
from prepare_partner_card_native import Dumper
import yaml

RECEIPT = ROOT / 'assets/reference/character-creation/initial-story-portrait-source-manifest.json'
CATALOG = ROOT / 'unity/Assets/Game/Resources/Home/HomeStoryPortraitAssets.asset'
DEST = ROOT / 'unity/Assets/Official/Home/InitialStoryPortrait'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stage(work):
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    runtime = ROOT / 'unity/Assets/Game/Runtime/Official/HomeStoryPortrait'
    inputs = source.verify_code_files([code / (name + '.cs') for name in NAMES])
    staged = work / 'home-story-portrait-code'
    staged.mkdir(exist_ok=True)
    for name in NAMES:
        target = runtime / (name + '.cs')
        expected = port(name, (code / target.name).read_bytes()).encode('utf8')
        if target.read_bytes().replace(b'\r\n', b'\n') != expected:
            raise ValueError('Migrate changed selected portrait application code: ' + name)
        for path in (target, Path(str(target) + '.meta')):
            inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
            shutil.copyfile(path, staged / path.name)

    class InitialPortrait(StoryPortraitBinding):
        numbers = (8401,)

    binding = InitialPortrait(work, allow_checkpoint=True)
    try:
        if binding.recovery.apk.version != source.version:
            raise ValueError('Selected portrait source differs')
        binding.build()
    finally:
        binding.recovery.apk.close()
    native = json.loads((work / 'home-story-portrait-native-source-manifest.json').read_bytes())
    for row in native['script_bindings'].values():
        path = ROOT / row['path']
        if path.parent == staged:
            row['path'] = (runtime / path.name).relative_to(ROOT).as_posix()
    inputs.update(native['inputs'])
    for path in (Path(__file__).resolve(), ROOT / 'scripts/prepare_home_story_portrait_native.py',
                 ROOT / 'unity/Assets/Game/Runtime/Offline/HomeUI/HomeStoryPortraitAssets.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Offline/HomeStory/HomeStoryCharacterServices.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    raw = CATALOG.read_bytes()
    data = documents(raw.decode('utf8'))[11400000]['MonoBehaviour']
    existing = {row['Guid']: row['Sprite'] for row in data['Sprites']}
    for key, pointer in native['sprite_proxy_bindings'].items():
        if key in existing and existing[key] != pointer:
            raise ValueError('Existing shared portrait Sprite has a different identity: ' + key)
        existing[key] = pointer
    data['Portrait8401'] = native['roots']['Npc_Portrait_8401']
    data['Sprites'] = [dict(Guid=key, Sprite=value) for key, value in sorted(existing.items())]
    catalog_raw = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n'
        + yaml.dump(dict(MonoBehaviour=data), Dumper=Dumper, sort_keys=False, allow_unicode=True)).encode('utf8')
    (work / 'initial-story-portrait-catalog.asset').write_bytes(catalog_raw)
    native['inputs'] = inputs
    native['generator'] = Path(__file__).resolve().relative_to(ROOT).as_posix()
    native['catalog_before_sha256'] = sha(raw)
    native['catalog_after_sha256'] = sha(catalog_raw)
    (work / RECEIPT.name).write_text(json.dumps(native, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Prepared selected FirstStory portrait and shared catalog extension', flush=True)


def install(work):
    proof = json.loads((work / RECEIPT.name).read_bytes())
    if proof['manifest'] != OfficialSource().version:
        raise ValueError('Staged portrait source is no longer selected')
    for name, expected in proof['inputs'].items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Selected portrait input changed: ' + name)
    for row in proof['script_bindings'].values():
        path = ROOT / row['path']
        if sha(path.read_bytes()) != row['sha256'] or sha(Path(str(path) + '.meta').read_bytes()) != row['meta_sha256']:
            raise ValueError('Shared portrait script changed: ' + str(path))
    if sha(CATALOG.read_bytes()) not in (proof['catalog_before_sha256'], proof['catalog_after_sha256']):
        raise ValueError('Preserve concurrent shared portrait catalog changes')
    installed = install_staged_assets(work, work / 'home-story-portrait-assets', proof['outputs'], DEST,
        'initial-story-portrait')
    raw = (work / 'initial-story-portrait-catalog.asset').read_bytes()
    if sha(raw) != proof['catalog_after_sha256']:
        raise ValueError('Staged portrait catalog changed')
    CATALOG.write_bytes(raw)
    installed[CATALOG.relative_to(ROOT).as_posix()] = sha(raw)
    proof['installed_output_sha256'] = installed
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Installed original FirstStory portrait in the shared Home services', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    work = args.workspace.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Owned validation workspace required')
    install(work) if args.install else stage(work)
