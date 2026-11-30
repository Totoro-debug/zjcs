"""Recover current original bottom-bar and character story registration lists."""
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from official_unity_schema import ScriptSchemas
import prepare_story_ui_registrations as extraction

OUTPUT = ROOT / 'unity/Assets/Game/Resources/StoryUI/initial-character-registrations.json'
RECEIPT = ROOT / 'assets/reference/character-creation/initial-character-story-nodes-source-manifest.json'
NAMES = ('PublicBottomBar', 'CharacterPanel', 'CharacterPanelSkillPanel', 'SkillPanelSkillDetailDialog')


def prepare():
    with Apk.current() as apk:
        extraction.VERSION = apk.version
        code = apk.source.prepared_path / 'official-code'
        schemas = ScriptSchemas(code_root=code)
        assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        prefabs, sources = [], []
        for name in NAMES:
            asset, = [row for row in assets if row['path'].endswith('/' + name + '.prefab')]
            prefab, evidence = extraction.extract(apk, schemas, name, asset['bundle'])
            rows = [dict(Owner='/' + '/'.join(row['objects']), Enabled=row['enabled'], Keys=row['keys'],
                Nodes=[None if target is None else '/' + '/'.join(target['objects']) for target in row['nodes']])
                for row in prefab['registrations']]
            prefabs.append(dict(Name=name, Registrations=rows))
            sources.append(dict(manifest_asset=asset, native=evidence))
        raw = (json.dumps(dict(Manifest=apk.version, Prefabs=prefabs), ensure_ascii=False, indent=2) + '\n').encode()
        if OUTPUT.exists() and OUTPUT.read_bytes() != raw:
            previous = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
            if previous.get('outputs', {}).get(OUTPUT.relative_to(ROOT).as_posix()) != hashlib.sha256(OUTPUT.read_bytes()).hexdigest():
                raise ValueError('Preserve changed original character story registrations')
        extraction.write(OUTPUT, raw)
        paths = [Path(__file__).resolve(), ROOT / 'scripts/prepare_story_ui_registrations.py',
            ROOT / 'scripts/official_manifest.py', ROOT / 'scripts/official_unity_schema.py',
            code / 'client-source/StoryNodeRegister.cs']
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        RECEIPT.write_text(json.dumps(dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
            inputs={p.relative_to(ROOT).as_posix(): sha(p) for p in paths}, prefabs=sources,
            outputs={p.relative_to(ROOT).as_posix(): sha(p) for p in (OUTPUT, Path(str(OUTPUT) + '.meta'))}),
            ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('Recovered original character story registrations:', ', '.join(NAMES), flush=True)


if __name__ == '__main__': prepare()
