"""Rebuild the current native skybox's exclusive declarations from verified inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from current_shader_keyword_groups import normalize_exclusive_groups
from current_native_apk import CurrentNativeApk
from official_source import OfficialSource

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / 'assets/reference/official-map/current-map-native-shaders-source-manifest.json'
SHADER = 'unity/Assets/Game/Runtime/Official/World/NativeMap13Entities/Shaders/SkyboxProcedural_776bbedf.shader'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def run(install=False):
    receipt_raw = RECEIPT.read_bytes()
    receipt = json.loads(receipt_raw)
    selected = OfficialSource()
    if receipt['manifest'] != selected.version:
        raise ValueError('The selected official shader source changed')
    row, = [row for row in receipt['outputs'] if row['path'] == SHADER]
    converted = (ROOT / row['converted_path']).read_bytes()
    if sha(converted) != row['converted_sha256']:
        raise ValueError('Verified converted shader changed')
    with CurrentNativeApk(selected.prepared_path / 'native-conversion', selected.version) as apk:
        obj, = [obj for obj in apk.objects(row['source']['bundle'])
                if obj.assets_file.name == row['cab'] and str(obj.path_id) == row['source']['path_id']]
        if obj.type.name != 'Shader' or sha(obj.get_raw_data()) != row['original_sha256']:
            raise ValueError('Original shader object changed')
        if obj.read().m_ParsedForm.m_Name != row['name']:
            raise ValueError('Original shader name changed')
    original = re.sub(rb'\bShader\s+"[^"\r\n]+"',
                      lambda _: ('Shader ' + json.dumps(row['native_name'])).encode(), converted, count=1)
    original = re.sub(rb'(?mi)^(\s*)Fallback\s+[^\r\n]+',
                      lambda match: match[1] + b'Fallback ' + row['native_fallback'].encode(), original)
    path = ROOT / SHADER
    before = path.read_bytes()
    if b'\r\n' in before:
        original = original.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    payload, groups = normalize_exclusive_groups(original)
    if len(groups) != 1 or len(groups[0]['keywords']) != 3:
        raise ValueError('Recheck the original complete exclusive program domain')
    declarations = rb'(?m)^#pragma multi_compile[^\r\n]*\r?\n'
    if re.sub(declarations, b'', original) != re.sub(declarations, b'', payload):
        raise ValueError('Shader contents changed outside keyword declarations')
    if sha(Path(str(path) + '.meta').read_bytes()) != row['meta_sha256']:
        raise ValueError('Native shader identity changed')
    tools = [dict(path='scripts/' + name, sha256=sha(Path(__file__).with_name(name).read_bytes()))
             for name in ('normalize_current_map_shader_keywords.py', 'current_shader_keyword_groups.py')]
    normalization = dict(input_sha256=sha(original), groups=groups, generators=tools)
    if install:
        if sha(before) != row['sha256']:
            raise ValueError('Concurrent native shader modification')
        if before != original and before != payload:
            raise ValueError('Existing shader differs from verified input reconstruction')
        if RECEIPT.read_bytes() != receipt_raw or path.read_bytes() != before:
            raise ValueError('Concurrent source modification')
        row['sha256'] = sha(payload)
        row['keyword_declaration_normalization'] = normalization
        path.write_bytes(payload)
        encoded = (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf8')
        RECEIPT.write_bytes(encoded.replace(b'\n', b'\r\n') if b'\r\n' in receipt_raw else encoded)
    elif before != payload or row['sha256'] != sha(payload) or row.get('keyword_declaration_normalization') != normalization:
        raise ValueError('Native exclusive keyword declarations or provenance differ')
    print('Native skybox verified: original object, three programs, unchanged body and metadata, exclusive declarations.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true')
    run(parser.parse_args().install)
