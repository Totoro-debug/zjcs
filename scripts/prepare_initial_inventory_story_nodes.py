"""Recover the fixed-source bag's original story registration lists."""
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_unity_schema import ScriptSchemas
import prepare_story_ui_registrations as extraction

OUTPUT = ROOT / 'unity/Assets/Game/Resources/Inventory/story-nodes.json'
RECEIPT = ROOT / 'assets/reference/character-creation/initial-inventory-story-nodes-source-manifest.json'


def prepare():
    with Apk.current() as apk:
        # The shared extractor also decodes native GraphicRaycaster fields with
        # the selected APK metadata. Its older standalone entry keeps its source.
        extraction.VERSION = apk.version
        code = apk.source.prepared_path / 'official-code'
        schemas = ScriptSchemas(code_root=code)
        prefab, evidence = extraction.extract(apk, schemas, 'PlayerBagPanel', 'prefabs_ui_playerbagpanel')
        registrations = []
        for row in prefab['registrations']:
            registrations.append(dict(Owner='/' + '/'.join(row['objects']), Enabled=row['enabled'], Keys=row['keys'],
                Nodes=[None if target is None else '/' + '/'.join(target['objects']) for target in row['nodes']]))
        if not any('PlayerBagPanel.CloseBtn' in row['Keys'] for row in registrations):
            raise ValueError('The original bag close story binding is absent')
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(json.dumps(dict(Manifest=apk.version, Registrations=registrations), ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        extraction.write(OUTPUT, OUTPUT.read_bytes())
        paths = [Path(__file__).resolve(), ROOT / 'scripts/prepare_story_ui_registrations.py',
            ROOT / 'scripts/official_unity_schema.py', code / 'client-source/StoryNodeRegister.cs']
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        RECEIPT.write_text(json.dumps(dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
            inputs={p.relative_to(ROOT).as_posix(): sha(p) for p in paths}, native=evidence,
            outputs={p.relative_to(ROOT).as_posix(): sha(p) for p in (OUTPUT, Path(str(OUTPUT) + '.meta'))}),
            ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('Recovered original bag story registrations:', registrations, flush=True)


if __name__ == '__main__': prepare()
