"""Replace only existing historical TTF files with the configured current native font bytes."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_existing_sprites import pointer


RECEIPT = 'assets/reference/current-existing-ttf-fonts-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work, receipt_path=None):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    receipt_path = (receipt_path or ROOT / RECEIPT).resolve()
    assert receipt_path.is_relative_to((ROOT / 'assets/reference').resolve())
    assert not receipt_path.exists()
    selection = work / 'resource-source-selection.json'
    if not selection.exists():
        selection = work / 'whole-repository-old-resource-selection.json'
    inventory = json.loads(selection.read_bytes())
    assert inventory['manifest'] == source.version
    selected = [r for r in inventory['remaining'] if Path(r['path']).suffix.lower() == '.ttf']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, replacements = {}, [], [], []

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        config = apk.asset('textmesh_pro_rawfonts_fontassetfontconfig', '/FontAssetFontConfig.json')
        raw_config = config.read().m_Script
        config_fields = json.loads(raw_config)
        for row in selected:
            path = row['path']
            if any(p in dirty for p in [path, path + '.meta', *[h['receipt'] for h in row['historical']]]):
                pending.append(dict(path=path, reason='Concurrent font or historical source edit'))
                continue
            before, meta = read(path), read(path + '.meta')
            historical = []
            for old in row['historical']:
                record = pointer(json.loads(read(old['receipt'])), old['pointer'])
                digest = record['sha256'] if isinstance(record, dict) else record
                assert digest == old['sha256']
                if sha(before) == digest:
                    historical.append(old)
            assert historical, ('Existing TTF differs from recorded output', path)
            stem = Path(path).stem
            name = 'FZY4K SDF - dynamic' if stem == 'FZY4K' else stem + ' SDF'
            item = config_fields['FontAssetInfoDict'][name]
            filename = Path(item['FontPath']).name
            assert Path(filename).stem == stem
            font = apk.asset('textmesh_pro_fonts_' + stem.lower(), '/' + filename)
            assert font.type.name == 'Font'
            payload = bytes(font.read().m_FontData)
            assert len(payload) == item['Length'] and hashlib.md5(payload).hexdigest() == item['Hash']
            assert before[:4] in (b'\0\1\0\0', b'OTTO', b'true', b'ttcf')
            if before[:4] != payload[:4]:
                pending.append(dict(path=path, reason='Font container signature changed; module validation required'))
                inputs.pop(path)
                continue
            outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta),
                historical=historical, source=apk.provenance(font), object_sha256=sha(font.get_raw_data()),
                config_source=apk.provenance(config), config_object_sha256=sha(config.get_raw_data()), config=item,
                font_name=name, bytes=len(payload), container_signature=payload[:4].hex(),
                format='Existing font container signature, extension, metadata, path and GUID retained'))
            replacements.append((path, payload))
            inputs.pop(path)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('scripts/refresh_current_existing_ttf_fonts.py', 'scripts/current_native_apk.py',
                 'scripts/official_apk.py', 'scripts/refresh_current_existing_sprites.py'):
        read(name)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    assert outputs
    for path, payload in replacements:
        if sha((ROOT / path).read_bytes()) != sha(payload):
            (ROOT / path).write_bytes(payload)
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs, pending=pending,
        operation='Replace only historically installed TTF files with complete current native Font data. Verify the actual selected FontAssetFontConfig path, byte length and MD5. Preserve the existing container signature, metadata and loading GUID; identical bytes are retained. Same format: no runtime validation. No unused font is added or converted; SDF assets, dynamic caches and runtime code retain separate source scopes.')
    receipt_path.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Current existing TTF files:', len(outputs), 'changed:', sum(r['previous_sha256'] != r['sha256'] for r in outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, help='Separate receipt for previously unbound installed copies')
    args = parser.parse_args()
    refresh(args.work, args.receipt)
