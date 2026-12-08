"""Bind existing timed appearance rules to the current official table."""
import hashlib
import json
import subprocess
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors

DATA = 'unity/Assets/Official/Character/item-time-limits.json'
SOURCE = 'unity/Assets/Official/Character/source-manifest.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/Progression/OfficialCharacterAssetCatalog.cs'
RECEIPT = 'assets/reference/character/current-timed-appearance-rules-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    for path in (DATA, SOURCE, LOADER, DATA + '.meta'):
        assert path not in dirty, path
    assert not (ROOT / RECEIPT).exists()
    old_raw = (ROOT / DATA).read_bytes()
    source_raw = (ROOT / SOURCE).read_bytes()
    loader_raw = (ROOT / LOADER).read_bytes()
    meta_raw = (ROOT / (DATA + '.meta')).read_bytes()
    old, previous = json.loads(old_raw), json.loads(source_raw)
    output, = [x for x in previous['outputs'] if x['name'] == 'item-time-limits.json']
    canonical_old = old_raw.replace(b'\r\n', b'\n')
    assert old['manifest'] == '854_156383' and output['sha256'] == sha(canonical_old)
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        asset = apk.asset('config_luban', 'item_time_limit.g.bytes')
        raw = asset.read().m_Script.encode('utf-8', 'surrogateescape')
        constructors = Constructors(apk.source.prepared_path / 'official-code')
        current = constructors.table(raw, 'TbItemTimeLimitInfo')
        identities = [x['ClassId'] for x in old['rows']]
        assert len(set(identities)) == len(identities)
        rows = [x for x in current if x['ClassId'] in set(identities)]
        assert rows == old['rows']
        paths = []
        for name in constructors.sources:
            candidates = [apk.source.prepared_path / 'official-code/common-source/Common' / (name + '.cs'),
                          apk.source.prepared_path / 'official-code/common-source/Common.LubanGen' / (name + '.cs')]
            paths.extend(path for path in candidates if path.is_file())
        formatter_sources = apk.source.verify_code_files(sorted(set(paths)))
        provenance, apk_hash = apk.provenance(asset), apk.source.apk_sha256
    assert canonical_old.count(b'854_156383') == 1
    payload = canonical_old.replace(b'854_156383', b'911_156995')
    before = b'if (Text(timed, "manifest") != "854_156383")\n                throw new FormatException("Timed appearance data are not pinned to 854_156383.");'
    after = before.replace(b'854_156383', b'911_156995')
    line_ending = b'\r\n' if b'\r\n' in loader_raw else b'\n'
    before, after = before.replace(b'\n', line_ending), after.replace(b'\n', line_ending)
    assert loader_raw.count(before) == 1
    new_loader = loader_raw.replace(before, after)
    old_hash, new_hash = sha(canonical_old).encode(), sha(payload).encode()
    assert source_raw.count(old_hash) == 1
    new_source = source_raw.replace(old_hash, new_hash)
    proof = {'manifest': '911_156995', 'apk_sha256': apk_hash,
             'source': {'asset': 'item_time_limit.g.bytes', 'constructor': 'TbItemTimeLimitInfo',
                        'payload_sha256': sha(raw), 'provenance': provenance},
             'formatter_sources': formatter_sources,
             'binding_tool': {'path': Path(__file__).relative_to(ROOT).as_posix(),
                              'sha256': sha(Path(__file__).read_bytes())},
             'operation': 'Bind only the existing timed appearance rows to the current table; all selected fields match.',
             'selected_rows': len(rows), 'source_rows': len(current), 'meta_sha256': sha(meta_raw),
             'previous_outputs': {DATA: sha(old_raw), SOURCE: sha(source_raw), LOADER: sha(loader_raw)},
             'outputs': {DATA: sha(payload), SOURCE: sha(new_source), LOADER: sha(new_loader)}}
    receipt = (json.dumps(proof, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8')
    assert (ROOT / DATA).read_bytes() == old_raw and (ROOT / SOURCE).read_bytes() == source_raw
    assert (ROOT / LOADER).read_bytes() == loader_raw and (ROOT / (DATA + '.meta')).read_bytes() == meta_raw
    (ROOT / DATA).write_bytes(payload)
    (ROOT / SOURCE).write_bytes(new_source)
    (ROOT / LOADER).write_bytes(new_loader)
    (ROOT / RECEIPT).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / RECEIPT).write_bytes(receipt)
    print('Bound', len(rows), 'existing timed appearance rows to the current APK.')


if __name__ == '__main__':
    bind()
