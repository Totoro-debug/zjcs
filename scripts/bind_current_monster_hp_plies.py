"""Bind the existing monster HP layer table to the current official APK."""
import hashlib
import json
import subprocess
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors

DATA = 'unity/Assets/Official/Combat/monster-hp-plies.json'
SIDECAR = 'unity/Assets/Official/Combat/monster-hp-plies-source-manifest.json'
RECEIPT = 'assets/reference/battle-rules/current-monster-hp-plies-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    for path in (DATA, SIDECAR, DATA + '.meta', SIDECAR + '.meta'):
        assert path not in dirty, path
    assert not (ROOT / RECEIPT).exists()
    old_raw = (ROOT / DATA).read_bytes()
    sidecar_raw = (ROOT / SIDECAR).read_bytes()
    old = json.loads(old_raw)
    sidecar = json.loads(sidecar_raw)
    assert old['manifest'] == sidecar['manifest'] == '854_156383'
    assert sidecar['output_sha256'] == sha(old_raw)
    metas = {path: sha((ROOT / (path + '.meta')).read_bytes()) for path in (DATA, SIDECAR)}
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        asset = apk.asset('config_luban', 'monster_hp_plies.g.bytes')
        raw = asset.read().m_Script.encode('utf-8', 'surrogateescape')
        constructors = Constructors(apk.source.prepared_path / 'official-code')
        rows = constructors.table(raw, 'TbMonsterHpPliesInfo')
        assert rows == old['rows']
        paths = []
        for name in constructors.sources:
            candidates = [apk.source.prepared_path / 'official-code/common-source/Common' / (name + '.cs'),
                          apk.source.prepared_path / 'official-code/common-source/Common.LubanGen' / (name + '.cs')]
            paths.extend(path for path in candidates if path.is_file())
        formatter_sources = apk.source.verify_code_files(sorted(set(paths)))
        provenance, apk_hash = apk.provenance(asset), apk.source.apk_sha256
    before, after = b'854_156383', b'911_156995'
    assert old_raw.count(before) == 1
    payload = old_raw.replace(before, after)
    proof = {'manifest': '911_156995', 'apk_sha256': apk_hash,
             'source': {'asset': 'monster_hp_plies.g.bytes', 'constructor': 'TbMonsterHpPliesInfo',
                        'payload_sha256': sha(raw), 'provenance': provenance},
             'formatter_sources': formatter_sources,
             'binding_tool': {'path': Path(__file__).relative_to(ROOT).as_posix(),
                              'sha256': sha(Path(__file__).read_bytes())},
             'operation': 'Bind the existing HP layer rows to the current source; all rows and fields match.',
             'rows': len(rows), 'previous_sha256': sha(old_raw), 'output_sha256': sha(payload),
             'previous_sidecar_sha256': sha(sidecar_raw), 'meta_sha256': metas}
    receipt_raw = (json.dumps(proof, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8')
    sidecar.update(manifest='911_156995', output_sha256=sha(payload), source_manifest=RECEIPT,
                   source_manifest_sha256=sha(receipt_raw))
    new_sidecar = (json.dumps(sidecar, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8')
    assert (ROOT / DATA).read_bytes() == old_raw and (ROOT / SIDECAR).read_bytes() == sidecar_raw
    for path, digest in metas.items(): assert sha((ROOT / (path + '.meta')).read_bytes()) == digest
    (ROOT / DATA).write_bytes(payload)
    (ROOT / SIDECAR).write_bytes(new_sidecar)
    (ROOT / RECEIPT).write_bytes(receipt_raw)
    print('Bound', len(rows), 'identical monster HP layer rows to the current APK.')


if __name__ == '__main__':
    bind()
