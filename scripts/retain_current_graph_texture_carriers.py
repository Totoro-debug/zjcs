"""Keep authenticated current Texture2D carriers when a graph conversion only changes defaults."""
import hashlib
import json
from pathlib import Path
import re
import shutil

from finalize_current_grid_entity_assets import documents, sha
from official_source import ROOT, OfficialSource


def texture_value(path):
    raw = path.read_bytes()
    buffers = re.findall(rb'(?m)^\s*_typelessdata: ([0-9a-fA-F]*)\r?$', raw)
    assert len(buffers) == 1, 'Require one complete inline Texture2D pixel buffer'
    docs = documents(path)
    assert len(docs) == 1
    kind, body = next(iter(docs.values()))
    assert kind == 28 and set(body) == {'Texture2D'}
    body = body['Texture2D']
    body['_typelessdata'] = hashlib.sha256(bytes.fromhex(buffers[0].decode())).hexdigest()
    # These exporter-only fields have the same Unity defaults when omitted.
    for field, default in {'m_VTOnly': 0, 'm_AlphaIsTransparency': 0,
            'm_ImageContentsHash': {'serializedVersion': 2, 'Hash': 0}}.items():
        if field in body and body[field] == default:
            body.pop(field)
    for field in ('m_MipmapLimitGroupName', 'm_PlatformBlob'):
        if body.get(field) is None:
            body[field] = ''
    if body.get('m_StreamData', {}).get('path') is None:
        body['m_StreamData']['path'] = ''
    return json.dumps(body, sort_keys=True, allow_nan=False, separators=(',', ':'))


def retain(work, destination, inputs):
    source = OfficialSource()
    conversion_path = work / 'current-native-conversion.json'
    conversion = json.loads(conversion_path.read_bytes())
    assert conversion['manifest'] == source.version
    retained = []
    outputs = {(ROOT / row['path']).relative_to(work / 'staged').as_posix(): row for row in conversion['outputs']}
    for receipt in ('assets/reference/current-unanimous-texture-contents-source-manifest.json',
            'assets/reference/current-recovered-native-textures-source-manifest.json'):
        proof = json.loads((ROOT / receipt).read_bytes())
        assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
        for index, row in enumerate(proof['outputs']):
            name = row['path']
            if not name.startswith(destination + '/') or name not in outputs:
                continue
            original, staged = ROOT / name, work / 'staged' / name
            if sha(original) == sha(staged):
                continue
            assert sha(original) == row['sha256'] and sha(ROOT / (name + '.meta')) == row['meta_sha256']
            assert texture_value(original) == texture_value(staged), 'Current pixel data, mips or texture settings differ: ' + name
            inputs[receipt] = sha(ROOT / receipt)
            retained.append(dict(path=name, sha256=row['sha256'], meta_sha256=row['meta_sha256'],
                current_receipt=receipt, current_pointer='/outputs/' + str(index),
                newly_converted_sha256=sha(staged),
                equivalence='Every Texture2D field and complete inline pixel/mip buffer equal; normalize only three omitted default fields and known empty string/blob spelling. Preserve the already authenticated current carrier.'))
            shutil.copy2(original, staged)
            outputs[name]['sha256'] = row['sha256']
    conversion['retained_current_textures'] = retained
    conversion_path.write_text(json.dumps(conversion, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Retained authenticated current graph textures:', len(retained), flush=True)
