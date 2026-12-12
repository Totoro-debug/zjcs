"""Refresh existing mainline reward multipliers from the pinned official APK."""
from official_source import current_version
import hashlib
import json
import re
import subprocess
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors

DATA = {
    'monster': ('unity/Assets/Game/Resources/World/Mainline/monster-reward-inputs.json', 'levelNumbers'),
    'exploration': ('unity/Assets/Game/Resources/World/Mainline/exploration.json', 'rewardLevelNumbers'),
}
PROOFS = {
    'monster': ('current-monster-reward-projections-source-manifest.json',
                'current-monster-map-reward-rows-source-manifest.json'),
    'exploration': ('current-world-exploration-table-projections-source-manifest.json',
                    'current-exploration-gacha-projections-source-manifest.json'),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    paths = [ROOT / value[0] for value in DATA.values()]
    proofs = [ROOT / 'assets/reference/official-map' / name for names in PROOFS.values() for name in names]
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert all(p.relative_to(ROOT).as_posix() not in dirty for p in paths + proofs)
    original = {p: p.read_bytes() for p in paths + proofs}
    with Apk.current() as apk:
        assert apk.version == current_version()
        obj = apk.asset('config_luban', '/level_number.g.bytes')
        raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
        constructors = Constructors(apk.source.prepared_path / 'official-code')
        current = {row['Id']: row for row in json.loads(json.dumps(
            constructors.table(raw, 'TbLevelNumber'), ensure_ascii=False))}
        official = dict(source=apk.provenance(obj), payload_sha256=sha(raw), apk_sha256=apk.source.apk_sha256)
    replacements, lengths = {}, {}
    for key, (relative, field) in DATA.items():
        path = ROOT / relative
        raw = original[path]
        data = json.loads(raw)
        rows = data[field]
        lengths[key] = {}
        for row in rows:
            selected = current[row['Id']]['Nums']
            assert selected[:len(row['Nums'])] == row['Nums']
            lengths[key][str(row['Id'])] = {'selected_values': len(selected), 'source_values': len(selected)}
        if key == 'monster':
            for row in rows:
                old = json.dumps(row, ensure_ascii=False, separators=(',', ':')).encode()
                new = json.dumps(dict(row, Nums=current[row['Id']]['Nums']), ensure_ascii=False, separators=(',', ':')).encode()
                assert raw.count(old) == 1
                raw = raw.replace(old, new, 1)
        else:
            text = raw.decode('utf-8')
            start = text.index('"rewardLevelNumbers"')
            prefix, suffix = text[:start], text[start:]
            for row in rows:
                values = current[row['Id']]['Nums']
                if len(values) == len(row['Nums']):
                    continue
                pattern = r'("Id":\s*' + str(row['Id']) + r'\s*,\s*"Nums":\s*\[)([^\]]*)(\])'
                matches = list(re.finditer(pattern, suffix))
                assert len(matches) == 1
                match = matches[0]
                assert [float(v) for v in re.findall(r'-?\d+\.\d+', match.group(2))] == row['Nums']
                body = match.group(2)
                ending = '\r\n      ' if '\r\n' in body else '\n      '
                assert body.endswith(ending)
                added = ''.join(',\r\n        ' + json.dumps(value) for value in values[len(row['Nums']):])
                body = body[:-len(ending)] + added + ending
                suffix = suffix[:match.start(2)] + body + suffix[match.end(2):]
            # The repository stores this JSON with LF even on Windows.
            raw = (prefix + suffix).replace('\r\n', '\n').encode('utf-8')
        updated = json.loads(raw)
        assert all(row['Nums'] == current[row['Id']]['Nums'] for row in updated[field])
        expected = json.loads(original[path])
        expected[field] = updated[field]
        assert expected == updated
        replacements[path] = raw
        for name in PROOFS[key]:
            proof_path = ROOT / 'assets/reference/official-map' / name
            proof = json.loads(original[proof_path])
            assert proof['output']['sha256'] == sha(original[path])
            proof['output']['sha256'] = sha(raw)
            if 'multiplier_prefixes' in proof:
                proof['multiplier_prefixes'] = lengths[key]
            newline = '\r\n' if b'\r\n' in original[proof_path] else '\n'
            replacements[proof_path] = (json.dumps(proof, ensure_ascii=False, indent=2).replace('\n', newline) + newline).encode('utf-8')
    receipt = ROOT / 'assets/reference/official-map/current-mainline-reward-multipliers-source-manifest.json'
    assert not receipt.exists()
    result = dict(manifest=current_version(), **official, selections=lengths,
                  outputs=[dict(path=p.relative_to(ROOT).as_posix(), sha256=sha(replacements[p])) for p in paths],
                  tool=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())))
    replacements[receipt] = (json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    assert all(p.read_bytes() == data for p, data in original.items())
    for path, data in replacements.items():
        path.write_bytes(data)
    print(json.dumps(lengths))


if __name__ == '__main__':
    build()
