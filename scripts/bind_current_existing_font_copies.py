"""Bind the five remaining installed 884 font copies to identical current fields and dependencies."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_weapon_meshes import same_native_fields

RECEIPT = 'assets/reference/current-existing-font-copies-source-manifest.json'
TARGETS = tuple('unity/Assets/Official/' + prefix + '/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic_0.asset'
    for prefix in ('Combat/ArenaResult', 'Combat/DemonResult', 'DailyChallenges/UI/Activity', 'DailyChallenges/UI/Rank', 'Home/StoryDialogUI'))


def pointer(value, path):
    for part in path.split('/')[1:]:
        key = part.replace('~1', '/').replace('~0', '~')
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def native_match(value, native, apk):
    if isinstance(value, dict):
        source = value.get('source')
        if isinstance(source, dict):
            bundle = source.get('bundle') or Path(source.get('input', '')).name
            digest = value.get('object_sha256', value.get('original_sha256', source.get('object_sha256')))
            if bundle == apk.provenance(native)['bundle'] and str(source.get('path_id')) == str(native.path_id) and digest == sha(native.get_raw_data()):
                return True
        return any(native_match(child, native, apk) for child in value.values() if isinstance(child, (dict, list)))
    if isinstance(value, list):
        return any(native_match(child, native, apk) for child in value)
    return False


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, owners, dependencies, outputs = {}, {}, {}, []

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    covered = {row['path']: row['proofs'] for row in selection['covered']}
    remaining = {row['path']: row for row in selection['remaining']}

    def owner(name):
        if name not in owners:
            raw = read(name)
            assert sha(raw) == selection['receipts'][name]
            owners[name] = json.loads(raw)
        return owners[name]

    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        native, = [obj for obj in apk.objects('defaultpackage_assets_textmesh_pro_assets_fonts_&_materials.bundle')
                   if str(obj.path_id) == '-1054575886599457342']
        script = native.read(check_read=False).m_Script.read()
        assert (script.m_Namespace, script.m_ClassName) == ('TMPro', 'TMP_FontAsset')
        fields = schemas.read(native)

        def compare(value, local, path=()):
            if isinstance(value, dict):
                if set(value) == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        assert local == {'fileID': 0}, path
                        return
                    target = UnityPy.classes.PPtr(**value, assetsfile=native.assets_file).deref()
                    if path == ('m_Script',):
                        assert local == dict(fileID=11500000, guid='71c1514a6bd24e1e882cebbe1904ce04', type=3)
                        return
                    assert target.type.name in {'Material', 'Texture2D'}, (path, target.type.name)
                    name, = lookup[local['guid']]
                    raw, meta = read(name), read(name + '.meta')
                    assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == local['guid']
                    assert re.search(rb'(?m)^--- !u!\d+ &' + str(local['fileID']).encode() + rb'\r?$', raw)
                    selected = None
                    for proof in covered[name]:
                        if proof['manifest'] != source.version or proof['sha256'] not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                            continue
                        document = owner(proof['receipt'])
                        assert (name, proof['sha256'], source.version, proof['pointer'], proof.get('meta_sha256')) in set(records(document))
                        if proof.get('meta_sha256'):
                            assert sha(meta) == proof['meta_sha256']
                        candidates = [pointer(document, proof['pointer'])]
                        candidates.extend(row for row in document.get('sources', []) if isinstance(row, dict) and row.get('path') == name)
                        if any(native_match(candidate, target, apk) for candidate in candidates):
                            selected = proof
                            break
                    assert selected, ('No current dependency bound to the actual font-owned native object', path, name)
                    dependencies[name] = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), proof=selected,
                        source=apk.provenance(target), object_sha256=sha(target.get_raw_data()))
                else:
                    assert isinstance(local, dict)
                    for key, child in value.items():
                        assert key in local, path + (key,)
                        compare(child, local[key], path + (key,))
            elif isinstance(value, list):
                assert isinstance(local, list) and len(value) == len(local), path
                for index, child in enumerate(value):
                    compare(child, local[index], path + (index,))
            elif isinstance(value, str) and value == '' and local is None:
                # Unity's serialized empty string is emitted as an empty YAML scalar
                # by the historical exporter. Both deserialize to the same value.
                return
            else:
                same_native_fields(value, local, path)

        for name in TARGETS:
            raw, meta = read(name), read(name + '.meta')
            selected = []
            for row in remaining[name]['historical']:
                if row['manifest'] != '884_156692' or row['sha256'] not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                    continue
                assert (name, row['sha256'], row['manifest'], row['pointer'], row.get('meta_sha256')) in set(records(owner(row['receipt'])))
                selected.append(row)
            assert selected, ('No complete historical installed output', name)
            docs = documents(raw.decode('utf-8-sig'))
            assert list(docs) == [11400000]
            compare(fields, docs[11400000]['MonoBehaviour'])
            outputs.append(dict(path=name, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(meta),
                historical=selected, source=apk.provenance(native), object_sha256=sha(native.get_raw_data()),
                complete_fields_sha256=sha(json.dumps(fields, sort_keys=True).encode()),
                initial_glyphs=len(fields['m_GlyphTable']), initial_characters=len(fields['m_CharacterTable'])))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py',
                 'scripts/prepare_current_partner_native.py', 'scripts/refresh_current_weapon_meshes.py'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        dependencies=list(dependencies.values()), format_changed=False,
        operation='Compare every strict current TMP_FontAsset field, float32 value, complete initial glyph table and actual font-owned Material/Texture2D reference with the five installed 884 copies. Empty YAML scalars represent native empty strings. All remaining values and native dependency identities match complete current output proofs. Preserve private font/atlas instances, original paths/GUIDs and external runtime font services. Identical content and format: no rewriting, unused conversion or runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound five existing independent font copies to the complete current native font.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', required=True, type=Path)
    bind(parser.parse_args().selection_work.resolve())
