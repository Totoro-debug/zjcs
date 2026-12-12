"""Restore the selected client's complete 8417_run prefab without replacing its logic."""
from official_source import current_version
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

import yaml
from official_apk import Apk, ROOT
from official_unity_schema import ScriptSchemas
from prepare_map10_native_windows import read_pointer
from prepare_unity_map13_sources import encode, meta

BUNDLE = 'defaultpackage_assets_prefabs_playables_displaypackage_story_8417_run.bundle'
ASSET = 'Assets/Prefabs/Playables/DisplayPackage/Story/8417_run.prefab'
DESTINATION = ROOT / 'unity/Assets/Game/Resources/Map10/NativeStoryPlayables/8417_run.prefab'
RECEIPT = ROOT / 'assets/reference/official-map/map10-chick-run-playable-source-manifest.json'
SCRIPTS = {'MyPlayableSequence': 'StoryPlayables', 'MyPlayableAnimator': 'StoryAnimation', 'ApplyBySource': 'StoryPlayables'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(work):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    os.environ['PATH'] = str(ROOT / '.tools/dotnet') + os.pathsep + os.environ.get('PATH', '')
    with Apk.current() as apk:
        code = apk.source.prepared_path / 'official-code'
        schemas = ScriptSchemas(code_root=code)
        root = apk.asset(BUNDLE, ASSET)
        objects = []

        def walk(go):
            raw = go.read_typetree()
            objects.append((go, 'GameObject', raw))
            transform = None
            for ref in raw['m_Component']:
                obj = read_pointer(go, ref['component'])
                kind = obj.type.name
                if kind == 'MonoBehaviour':
                    kind = obj.read(check_read=False).m_Script.read().m_ClassName
                    if kind not in SCRIPTS:
                        raise ValueError('Unexpected run prefab logic: ' + kind)
                    fields = schemas.read(obj)
                else:
                    if kind != 'Transform':
                        raise ValueError('Unexpected run prefab component: ' + kind)
                    fields = obj.read_typetree()
                    transform = obj
                objects.append((obj, kind, fields))
            for child in transform.read_typetree()['m_Children']:
                target = read_pointer(transform, child)
                walk(read_pointer(target, target.read_typetree()['m_GameObject']))

        walk(root)
        ids = {obj.path_id for obj, _, _ in objects}
        records, documents, inputs = [], [], {}

        def convert(value):
            if isinstance(value, dict) and set(value) == {'m_FileID', 'm_PathID'}:
                if value['m_FileID'] or value['m_PathID'] and value['m_PathID'] not in ids:
                    raise ValueError('Unexpected external dependency in the pure animator playable')
                return {'fileID': value['m_PathID']}
            if isinstance(value, dict):
                return {key: convert(item) for key, item in value.items()}
            if isinstance(value, list):
                return [convert(item) for item in value]
            return value

        for obj, kind, original in objects:
            raw = dict(original)
            if kind in SCRIPTS:
                script = ROOT / 'unity/Assets/Game/Runtime/Official' / SCRIPTS[kind] / (kind + '.cs')
                script_meta = Path(str(script) + '.meta')
                guid = re.search(r'(?m)^guid: (\w+)', script_meta.read_text('utf8'))[1]
                raw.pop('m_Script')
                raw = convert(raw)
                raw['m_Script'] = {'fileID': 11500000, 'guid': guid, 'type': 3}
                inputs[script.relative_to(ROOT).as_posix()] = sha(script.read_bytes())
                inputs[script_meta.relative_to(ROOT).as_posix()] = sha(script_meta.read_bytes())
            else:
                raw = convert(raw)
            native = 'MonoBehaviour' if kind in SCRIPTS else kind
            documents.append('--- !u!' + str(obj.type.value) + ' &' + str(obj.path_id) + '\n'
                + yaml.safe_dump({native: raw}, allow_unicode=True, sort_keys=False, width=1000))
            records.append(dict(type=kind, fields=original, source=apk.provenance(obj)))
        if sorted(kind for _, kind, _ in objects) != sorted(['GameObject', 'GameObject', 'Transform', 'Transform', *SCRIPTS]):
            raise ValueError('The exact chick run prefab hierarchy changed')
        payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n' + ''.join(documents)).encode('utf8')
        originals = apk.source.verify_code_files([code / ('client-source' if kind == 'MyPlayableAnimator'
            else 'game-framework-source/GameFramework') / (kind + '.cs') for kind in SCRIPTS])
        inputs[Path(__file__).resolve().relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
        proof = dict(manifest=apk.version, asset=ASSET, originalGuid='2d954c9c9b9e46e4ba67899bde52c880',
            originalCode=originals, components=records, schemaRecords=schemas.records, inputs=inputs,
            output=dict(path=DESTINATION.relative_to(ROOT).as_posix(), sha256=sha(payload)),
            scope='Complete original hierarchy, fields and local references; runtime movement integration is separate.')
        folder = work / 'map10-chick-run'
        folder.mkdir(exist_ok=True)
        (folder / DESTINATION.name).write_bytes(payload)
        (folder / RECEIPT.name).write_bytes(encode(proof))
        print('Recovered complete original chick run playable:', len(objects), 'objects', flush=True)


def install(work):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    folder = work / 'map10-chick-run'
    proof = json.loads((folder / RECEIPT.name).read_bytes())
    raw = (folder / DESTINATION.name).read_bytes()
    if proof['manifest'] != current_version() or sha(raw) != proof['output']['sha256']:
        raise ValueError('Use the selected unchanged prefab')
    for path, digest in proof['inputs'].items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Prefab input changed: ' + path)
    if DESTINATION.exists() and DESTINATION.read_bytes() != raw:
        previous = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
        if sha(DESTINATION.read_bytes()) != previous.get('output', {}).get('sha256'):
            raise ValueError('Preserve a changed chick run prefab')
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    meta(DESTINATION.parent, folder=True)
    DESTINATION.write_bytes(raw)
    token = hashlib.md5(('zjcs-official:' + DESTINATION.relative_to(ROOT / 'unity').as_posix()).encode()).hexdigest()
    Path(str(DESTINATION) + '.meta').write_text('fileFormatVersion: 2\nguid: ' + token
        + '\nPrefabImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n', 'utf8')
    proof['outputs'] = {path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in (
        DESTINATION, Path(str(DESTINATION) + '.meta'), Path(str(DESTINATION.parent) + '.meta'))}
    RECEIPT.write_bytes(encode(proof))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else build)(args.workspace.resolve())
