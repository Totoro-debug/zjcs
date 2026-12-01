"""Bind retained materials whose serialized values agree after PPtr relocation."""
import argparse
import json
from pathlib import Path
import struct
import subprocess

from bind_current_materials import guid_owners, sha
from official_apk import Apk, ROOT
from prepare_current_partner_native import documents
from UnityPy.classes.PPtr import PPtr


def compare(source, installed, owner, apk, guids, references, field):
    if isinstance(source, dict):
        if set(source) == {'m_FileID', 'm_PathID'}:
            if not source['m_PathID']:
                if installed != {'fileID': 0}:
                    raise ValueError('Material null pointer differs: ' + field)
                return
            target = PPtr(**source, assetsfile=owner.assets_file).deref()
            current = apk.provenance(target)
            previous = guids.get(installed.get('guid'), {}).get('source', {})
            if (current['bundle'], current['path_id']) != (previous.get('bundle'), previous.get('path_id')):
                raise ValueError('Material dependency identity differs: ' + field)
            references.append(dict(field=field, pointer=installed, source=current))
            return
        if not isinstance(installed, dict):
            raise ValueError('Material field structure differs: ' + field)
        extra = set(installed) - set(source)
        if field == 'Material':
            expected = dict(serializedVersion=8, m_ObjectHideFlags=0,
                m_CorrespondingSourceObject={'fileID': 0}, m_PrefabInstance={'fileID': 0},
                m_PrefabAsset={'fileID': 0}, m_Parent={'fileID': 0},
                m_ModifiedSerializedProperties=0, m_LockedProperties=None)
        elif field == 'Material/m_SavedProperties':
            expected = dict(serializedVersion=3)
        else:
            expected = {}
        if extra != set(expected) or any(installed[k] != v for k, v in expected.items()):
            raise ValueError('Material editor field layout differs: ' + field)
        for key, value in source.items():
            if key not in installed:
                raise ValueError('Material field missing: ' + field + '/' + key)
            compare(value, installed[key], owner, apk, guids, references, field + '/' + key)
    elif isinstance(source, (list, tuple)):
        if isinstance(installed, dict):
            mapped = dict(source)
            if len(mapped) != len(source) or set(mapped) != set(installed):
                raise ValueError('Material property map differs: ' + field)
            for key, value in mapped.items():
                compare(value, installed[key], owner, apk, guids, references, field + '/' + key)
        elif isinstance(installed, list) and len(source) == len(installed):
            for index, (value, other) in enumerate(zip(source, installed)):
                compare(value, other, owner, apk, guids, references, field + '/' + str(index))
        else:
            raise ValueError('Material array differs: ' + field)
    elif isinstance(source, float) and isinstance(installed, (int, float)):
        if struct.pack('<f', source) != struct.pack('<f', installed):
            raise ValueError('Material Float32 value differs: ' + field)
    elif source != installed:
        raise ValueError('Material value differs: ' + field)


def bind(receipt, selected, destination):
    if destination.exists():
        raise FileExistsError(destination)
    raw = receipt.read_bytes()
    document = json.loads(raw)
    sharing_path = ROOT / 'assets/reference/shared-textures-source-manifest.json'
    sharing_raw = sharing_path.read_bytes()
    aliases = [(r['source']['guid'], r['canonical']['guid']) for r in json.loads(sharing_raw)['textures']]
    guids = guid_owners(document, aliases)
    dirty = set(subprocess.check_output(['git', 'diff', '--name-only', '-z', 'HEAD'], cwd=ROOT).decode('utf8').split('\0'))
    inputs = {receipt.relative_to(ROOT).as_posix(): sha(raw),
              sharing_path.relative_to(ROOT).as_posix(): sha(sharing_raw),
              'scripts/bind_current_materials.py': sha((ROOT / 'scripts/bind_current_materials.py').read_bytes())}
    installed = document['installed_output_sha256']
    outputs, sources, bundles = [], [], {}
    with Apk.current() as apk:
        for path in selected:
            if path in dirty or path + '.meta' in dirty:
                raise ValueError('Material has active workspace edits: ' + path)
            payload, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
            if sha(payload) != installed[path] or sha(meta) != installed[path + '.meta']:
                raise ValueError('Installed material changed: ' + path)
            row, = [r for r in document['objects'].values() if r.get('type') == 'Material'
                    and r.get('output') and path.endswith('/' + r['output'])]
            identity = row['source']
            bundle = identity['bundle']
            if bundle not in bundles:
                bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
            obj = bundles[bundle][str(identity['path_id'])]
            if obj.type.name != 'Material':
                raise ValueError('Current object class changed: ' + path)
            docs = documents(payload.decode('utf8').replace('\r\n', '\n'))
            if set(docs) != {2100000} or set(docs[2100000]) != {'Material'}:
                raise ValueError('Installed Material root identity changed: ' + path)
            references = []
            compare(obj.read_typetree(), docs[2100000]['Material'], obj, apk, guids, references, 'Material')
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta)))
            sources.append(dict(path=path, source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                                historical_original_sha256=row['original_sha256'], references=references))
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
                     generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
                     sources=sources, outputs=outputs,
                     replacement_policy='Current Material fields, property names, arrays, nulls and resolved dependency identities match installed data. Unity Float32 values compare by binary representation. Only known empty editor fields and unchanged serialization versions are retained. Source PPtr file-index relocation does not require rewriting identical Windows material values or runtime validation. Dependency payloads are separately sourced.')
    for name, expected in inputs.items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Material comparison input changed: ' + name)
    for row in outputs:
        if sha((ROOT / row['path']).read_bytes()) != row['sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Material changed during comparison: ' + row['path'])
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound current material fields:', len(outputs))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--paths', type=Path, required=True, help='JSON array of installed material paths')
    parser.add_argument('--activate', type=Path, required=True)
    args = parser.parse_args()
    bind(args.receipt.resolve(), json.loads(args.paths.read_bytes()), args.activate)
