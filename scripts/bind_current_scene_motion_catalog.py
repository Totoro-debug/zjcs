"""Bind the existing player scene-motion directory to complete current clip outputs."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from bind_current_existing_font_copies import native_match, pointer as at
from inventory_resource_source_versions import records, sha
from official_apk import ROOT
from current_native_apk import CurrentNativeApk
from official_source import OfficialSource
from prepare_current_partner_native import documents

CATALOG = 'unity/Assets/Official/Combat/SceneMotionSources/Resources/Combat/SceneAppearance/player-motions.asset'
HISTORY = 'assets/reference/battle-animation/scene-motions-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-scene-motion-catalog-source-manifest.json'


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, owners, dependencies, entries = {}, {}, [], []

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        assert name not in inputs or inputs[name] == sha(raw)
        inputs[name] = sha(raw)
        return raw

    def owner(name):
        if name not in owners:
            value = json.loads(read(name))
            owners[name] = value, set(records(value))
        return owners[name]

    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    history, historical_records = owner(HISTORY)
    assert history['manifest'] == '884_156692'
    raw, meta = read(CATALOG), read(CATALOG + '.meta')
    assert any(name == CATALOG and digest in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))} and version == history['manifest']
        for name, digest, version, _, _ in historical_records)
    docs = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
    assert list(docs) == [11400000]
    body = docs[11400000]['MonoBehaviour']
    script, = lookup[body['m_Script']['guid']]
    assert script == 'unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeSceneMotionCatalog.cs'
    read(script)
    read(script + '.meta')
    assert len(body['entries']) == len(history['clips'])
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        bundles, seen = {}, set()
        for row, previous in zip(body['entries'], history['clips']):
            assert set(row) == {'Sex', 'Clip'} and row['Sex'] == previous['sex'] in {'male', 'female'}
            expected_bundle = 'defaultpackage_assets_appearanceassets_character_model_' + row['Sex'] + '_1_anim.bundle'
            assert previous['original']['bundle'] == expected_bundle
            if expected_bundle not in bundles:
                bundles[expected_bundle] = {str(obj.path_id): obj for obj in apk.objects(expected_bundle)}
            native = bundles[expected_bundle][str(previous['original']['path_id'])]
            assert native.type.name == 'AnimationClip' and native.peek_name() == previous['name']
            assert (row['Sex'], previous['name']) not in seen
            seen.add((row['Sex'], previous['name']))
            path, = lookup[row['Clip']['guid']]
            assert path in [entry['path'] for entry in previous['outputs']]
            clip, clip_meta = read(path), read(path + '.meta')
            assert row['Clip'] == dict(fileID=7400000, guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})', clip_meta)[1].decode(), type=2)
            assert re.search(rb'(?m)^--- !u!74 &7400000\r?$', clip)
            proof = None
            for candidate in covered[path]:
                if candidate['manifest'] != source.version or candidate['sha256'] not in {sha(clip), sha(clip.replace(b'\r\n', b'\n'))}:
                    continue
                document, output_records = owner(candidate['receipt'])
                assert (path, candidate['sha256'], source.version, candidate['pointer'], candidate.get('meta_sha256')) in output_records
                if candidate.get('meta_sha256'):
                    assert sha(clip_meta) == candidate['meta_sha256']
                values = [at(document, candidate['pointer'])]
                values.extend(r for r in document.get('sources', []) if isinstance(r, dict) and r.get('path') == path)
                if any(native_match(value, native, apk) for value in values):
                    proof = candidate
                    break
            assert proof, ('No complete current clip output for the actual native subasset', path)
            dependencies.append(dict(path=path, sha256=sha(clip), meta_sha256=sha(clip_meta), proof=proof,
                source=apk.provenance(native), object_sha256=sha(native.get_raw_data())))
            entries.append(dict(sex=row['Sex'], name=previous['name'], path=path, source=apk.provenance(native),
                object_sha256=sha(native.get_raw_data())))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Changed during binding', name)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, dependencies=dependencies,
        outputs=[dict(path=CATALOG, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta), entries=entries)],
        format_changed=False,
        operation='Bind only the installed 884 player scene-motion directory. Preserve every existing sex/name row and exact clip reference; resolve the actual current AnimationClip subasset in its official male/female model bundle and require a matching complete current installed output proof. Clip contents are owned by those proofs. Preserve catalog order, bytes, GUID and loading identity; do not expand to unused new motions or perform same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound current existing player scene motions:', len(entries), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', type=Path, required=True)
    bind(parser.parse_args().selection_work.resolve())
