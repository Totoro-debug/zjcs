"""Bind the existing gem forge rules to the current official source."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors

DATA = 'unity/Assets/Game/Resources/Equipment/gem-forge-rules.json'
SIDECAR = 'unity/Assets/Game/Resources/Equipment/gem-forge-source-manifest.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/Progression/OfflineGemForgeService.cs'
RECEIPT = 'assets/reference/equipment/current-gem-forge-rules-source-manifest.json'
CACHE = '.tools/source-packages/current/official-data/tables.json'
CACHE_PROOF = 'assets/reference/official-map/current-resource-preparation-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    for path in (DATA, SIDECAR, LOADER, DATA + '.meta', SIDECAR + '.meta'):
        assert path not in dirty, path
    assert not (ROOT / RECEIPT).exists()
    old_raw, sidecar_raw, loader_raw = [(ROOT / path).read_bytes() for path in (DATA, SIDECAR, LOADER)]
    old, sidecar = json.loads(old_raw), json.loads(sidecar_raw)
    assert old['manifest'] == sidecar['manifest'] == '854_156383'
    assert sidecar['output']['sha256'] == sha(old_raw) and sidecar['output']['bytes'] == len(old_raw)
    metas = {p: sha((ROOT / (p + '.meta')).read_bytes()) for p in (DATA, SIDECAR)}
    cache_raw = (ROOT / CACHE).read_bytes()
    cache_proof_raw = (ROOT / CACHE_PROOF).read_bytes()
    cache, cache_proof = json.loads(cache_raw), json.loads(cache_proof_raw)
    with Apk.current() as apk:
        assert apk.version == cache_proof['manifest'] == '911_156995'
        assert cache_proof['apk_sha256'] == apk.source.apk_sha256
        assert cache_proof['table_payload']['sha256'] == sha(cache_raw)
        constructors = Constructors(apk.source.prepared_path / 'official-code')
        mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
            r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
        tables, sources = {}, {}
        for name in ('gem_merge', 'gem', 'game_settings'):
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            # JSON table caches stringify integer dictionary keys.
            normalized = json.loads(json.dumps(tables[name], ensure_ascii=False))
            if normalized != cache[name]:
                if isinstance(tables[name], list) and isinstance(cache[name], list):
                    differences = [(i, a, b) for i, (a, b) in enumerate(zip(tables[name], cache[name])) if a != b]
                    raise ValueError((name, len(tables[name]), len(cache[name]), differences[:1]))
                if isinstance(normalized, dict) and isinstance(cache[name], dict):
                    differences = [(key, normalized.get(key), cache[name].get(key))
                                   for key in normalized.keys() | cache[name].keys()
                                   if normalized.get(key) != cache[name].get(key)]
                    raise ValueError((name, differences[:1]))
                raise ValueError((name, type(tables[name]), type(cache[name])))
            sources[name] = {'constructor': mapping[name], 'payload_sha256': sha(raw),
                             'provenance': apk.provenance(obj)}
        paths = []
        for name in constructors.sources:
            candidates = [apk.source.prepared_path / 'official-code/common-source/Common' / (name + '.cs'),
                          apk.source.prepared_path / 'official-code/common-source/Common.LubanGen' / (name + '.cs')]
            paths.extend(path for path in candidates if path.is_file())
        formatter_sources = apk.source.verify_code_files(sorted(set(paths)))
        apk_hash = apk.source.apk_sha256
    assert tables['gem_merge'] == old['gem_merge']
    assert tables['game_settings']['GemMergeStorySetting']['StoryList'][:-1] == old['gem_merge_stories']
    assert len(tables['gem']) == old['table_counts']['gem']
    assert len(tables['gem_merge']) == old['table_counts']['gem_merge']
    current = dict(old, manifest='911_156995', source_sha256=sha(cache_raw))
    payload = (json.dumps(current, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode('utf-8')
    source = dict(sidecar, manifest='911_156995', source=CACHE, source_manifest=CACHE_PROOF,
                  source_sha256=sha(cache_raw))
    source['output'] = dict(source['output'], bytes=len(payload), sha256=sha(payload))
    new_sidecar = (json.dumps(source, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf-8')
    a = b'source.manifest != "854_156383"'
    b = b'parsed.manifest != "854_156383"'
    assert loader_raw.count(a) == loader_raw.count(b) == 1
    new_loader = loader_raw.replace(a, a.replace(b'854_156383', b'911_156995'))
    new_loader = new_loader.replace(b, b.replace(b'854_156383', b'911_156995'))
    proof = {'manifest': '911_156995', 'apk_sha256': apk_hash, 'sources': sources,
             'formatter_sources': formatter_sources,
             'table_cache': {'path': CACHE, 'sha256': sha(cache_raw),
                             'proof': CACHE_PROOF, 'proof_sha256': sha(cache_proof_raw)},
             'binding_tool': {'path': Path(__file__).relative_to(ROOT).as_posix(),
                              'sha256': sha(Path(__file__).read_bytes())},
             'operation': 'Bind existing gem forge rules, story choices and table counts to the current source; fields match.',
             'previous_outputs': {DATA: sha(old_raw), SIDECAR: sha(sidecar_raw), LOADER: sha(loader_raw)},
             'outputs': {DATA: sha(payload), SIDECAR: sha(new_sidecar), LOADER: sha(new_loader)},
             'meta_sha256': metas}
    receipt = (json.dumps(proof, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8')
    for path, raw in ((DATA, old_raw), (SIDECAR, sidecar_raw), (LOADER, loader_raw),
                      (CACHE, cache_raw), (CACHE_PROOF, cache_proof_raw)):
        assert (ROOT / path).read_bytes() == raw, path
    for path, digest in metas.items(): assert sha((ROOT / (path + '.meta')).read_bytes()) == digest
    (ROOT / DATA).write_bytes(payload)
    (ROOT / SIDECAR).write_bytes(new_sidecar)
    (ROOT / LOADER).write_bytes(new_loader)
    (ROOT / RECEIPT).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / RECEIPT).write_bytes(receipt)
    print('Bound the existing gem forge rules to the current APK.')


if __name__ == '__main__':
    bind()
