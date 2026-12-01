"""Locate retained old Material IDs in current verified bundle object tables."""
import argparse
import gc
import json
from pathlib import Path

from bind_current_materials import sha
from official_apk import ROOT, UnityPy
from official_source import OfficialSource
from prepare_unity_bundle_inputs import serialized_files


def index(work):
    if not work.resolve().is_relative_to((ROOT / 'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    destination = work / 'current-used-material-index.json'
    if destination.exists():
        raise FileExistsError(destination)
    selected = OfficialSource()
    base = selected.prepared_path / 'native-conversion'
    source_path = base / 'source-manifest.json'
    source_raw = source_path.read_bytes()
    source = json.loads(source_raw)
    if source['manifest'] != selected.version or source['apk_sha256'] != selected.apk_sha256:
        raise ValueError('Selected bundle cache is not current')
    targets = {}
    inputs = {source_path.relative_to(ROOT).as_posix():sha(source_raw)}
    for number in (13, 14):
        receipt = ROOT / f'assets/reference/official-map/current-map{number}-entity-materials-source-manifest.json'
        table = ROOT / f'unity/Assets/Official/World/Map/{number}/Source/native-entity-materials.json'
        receipt_raw, table_raw = receipt.read_bytes(), table.read_bytes()
        rows = {(r['cab'].lower(), r['path_id']):r for r in json.loads(table_raw)['materials']}
        for pending in json.loads(receipt_raw)['pending']:
            if pending['reason'].startswith('Recover'):
                original = rows[pending['cab'], pending['path_id']]
                targets.setdefault(pending['path_id'], set()).add(original['fields']['m_Name'])
        inputs.update({receipt.relative_to(ROOT).as_posix():sha(receipt_raw), table.relative_to(ROOT).as_posix():sha(table_raw)})
    wanted_names = {name for names in targets.values() for name in names}
    bundles = sorted((r for r in source['inputs'] if r.get('package') == 'DefaultPackage' and r.get('format') == 'UnityFS'),
                     key=lambda r:((base / r['output']).stat().st_size, r['name']))
    found, scanned, errors = {}, [], []
    print('Locate retained Material identities:', len(targets), 'IDs;', len(bundles), 'verified bundle candidates', flush=True)
    for index, row in enumerate(bundles):
        path = base / row['output']
        raw = path.read_bytes()
        if sha(raw) != row['decoded_sha256']:
            raise ValueError('Prepared official input changed: ' + row['name'])
        try:
            env = UnityPy.load(raw)
            for loaded in env.files.values():
                for file in serialized_files(loaded):
                    for obj in file.objects.values():
                        if obj.type.name != 'Material' or str(obj.path_id) not in targets:
                            continue
                        name = obj.read().m_Name
                        if name not in targets[str(obj.path_id)]:
                            continue
                        found.setdefault(str(obj.path_id), []).append(dict(bundle=row['name'],
                            input=row['output'], decoded_sha256=row['decoded_sha256'], cab=file.name,
                            path_id=str(obj.path_id), name=name, original_sha256=sha(obj.get_raw_data())))
            scanned.append(row['name'])
            del env
        except Exception as error:
            errors.append(dict(bundle=row['name'], reason=str(error)))
        if (index + 1) % 500 == 0 or len(found) == len(targets):
            gc.collect()
            print('Scanned bundles:', index + 1, '/', len(bundles), 'located:', len(found), '/', len(targets), 'errors:', len(errors), flush=True)
        if len(found) == len(targets):
            break
    for name, expected in inputs.items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Material search input changed: ' + name)
    proof = dict(manifest=selected.version, apk_sha256=selected.apk_sha256,
                 generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
                 targets={pid:sorted(names) for pid, names in targets.items()}, found=found,
                 scanned_bundles=scanned, errors=errors, missing=sorted(set(targets)-set(found)),
                 policy='Object metadata search only. Match existing retained Material IDs and names against SHA-verified current inputs; no unused resource conversion or game asset installation. The located current objects still require complete field/reference comparison before use.')
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Material lookup complete:', len(found), 'found;', len(proof['missing']), 'missing;', len(errors), 'input errors', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    index(args.work)
