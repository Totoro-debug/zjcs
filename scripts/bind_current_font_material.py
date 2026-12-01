"""Bind the retained font material with receipt-proven metadata newline conversion."""
import copy
import json
from pathlib import Path

from bind_current_materials import guid_owners, sha
from bind_current_material_fields import compare
from official_apk import Apk, ROOT
from prepare_current_partner_native import documents


def bind():
    destination = ROOT / 'assets/reference/current-retained-font-material-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    receipt = ROOT / 'assets/reference/partner-detail-properties-native-source-manifest.json'
    raw = receipt.read_bytes()
    previous = json.loads(raw)
    normalized = copy.deepcopy(previous)
    metadata = {}
    for name, expected in previous['installed_output_sha256'].items():
        path = ROOT / name
        if not name.endswith('.meta') or not path.is_file():
            continue
        payload = path.read_bytes()
        lf = payload.replace(b'\r\n', b'\n')
        if expected in {sha(payload), sha(lf), sha(lf.replace(b'\n', b'\r\n'))}:
            # Comparison view only; the original receipt and its hash remain
            # immutable. Each normalized metadata hash is explicitly recorded.
            normalized['installed_output_sha256'][name] = sha(payload)
            metadata[name] = dict(historical_sha256=expected, sha256=sha(payload))
    guids = guid_owners(normalized)
    name = 'unity/Assets/Official/Partners/UI/Card/TextMesh Pro/Assets/Fonts & Materials/MPLUSRounded1c-Medium Atlas Material.mat'
    payload, meta = (ROOT / name).read_bytes(), (ROOT / (name + '.meta')).read_bytes()
    if sha(payload) != previous['installed_output_sha256'][name] or name + '.meta' not in metadata:
        raise ValueError('Retained font material changed beyond metadata newlines')
    row, = [r for r in previous['objects'].values() if r.get('type') == 'Material' and r.get('output') and name.endswith('/' + r['output'])]
    with Apk.current() as apk:
        obj, = [o for o in apk.objects(row['source']['bundle']) if str(o.path_id) == row['source']['path_id'] and o.type.name == 'Material']
        if sha(obj.get_raw_data()) != row['original_sha256']:
            raise ValueError('Current font material requires replacement')
        references = []
        docs = documents(payload.decode('utf8').replace('\r\n', '\n'))
        if set(docs) != {2100000}:
            raise ValueError('Retained font material root changed')
        compare(obj.read_typetree(), docs[2100000]['Material'], obj, apk, guids, references, 'Material')
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
                     generator_sha256=sha(Path(__file__).read_bytes()),
                     inputs={receipt.relative_to(ROOT).as_posix():sha(raw)}, metadata=metadata,
                     outputs=[dict(path=name, sha256=sha(payload), meta_sha256=sha(meta),
                                   source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()), references=references)],
                     replacement_policy='Current original Material bytes, all runtime fields and resolved dependency identities agree. Historical metadata hashes differ only by LF/CRLF convention. Retain exact installed payload and metadata; do not rewrite historical provenance or perform runtime validation for identical material data.')
    if receipt.read_bytes() != raw or (ROOT / name).read_bytes() != payload or (ROOT / (name + '.meta')).read_bytes() != meta:
        raise ValueError('Font material or receipt changed during binding')
    for path, row in metadata.items():
        if sha((ROOT / path).read_bytes()) != row['sha256']:
            raise ValueError('Font material reference metadata changed')
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound retained current font material')


if __name__ == '__main__':
    bind()
