"""Bind existing exploration gacha projections and multiplier entries to current tables."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors

DATA = 'unity/Assets/Game/Resources/World/Mainline/exploration.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/Progression/OfficialWorldExplorationCatalog.cs'
RECEIPT = 'assets/reference/official-map/current-exploration-gacha-projections-source-manifest.json'
FIELDS = ('ChestGachaId', 'MapClassId', 'ChestGachaItems', 'Condition')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    for path in (DATA, DATA + '.meta', LOADER): assert path not in dirty, path
    assert not (ROOT / RECEIPT).exists()
    raw, loader = (ROOT / DATA).read_bytes(), (ROOT / LOADER).read_bytes()
    meta = sha((ROOT / (DATA + '.meta')).read_bytes())
    old = json.loads(raw)
    assert old['manifest'] == '854_156383'
    schema = loader.decode('utf-8')
    section = schema[schema.index('public sealed class OfficialExploreTreasureGacha'):]
    section = section[:section.index('    [Serializable] public sealed class OfficialExploreItem')]
    declarations = re.findall(r'public\s+(?:int(?:\[\])?|OfficialExploreCondition)\s+([^;]+);', section)
    assert {name.strip() for declaration in declarations for name in declaration.split(',')} == set(FIELDS)
    sources = {}
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        constructors = Constructors(apk.source.prepared_path / 'official-code')

        def table(name, constructor):
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            payload = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            sources[name] = {'constructor': constructor, 'source': apk.provenance(obj),
                             'payload_sha256': sha(payload)}
            return json.loads(json.dumps(constructors.table(payload, constructor), ensure_ascii=False))

        gacha, levels = table('treasure_gacha', 'TbTreasureGachaInfo'), table('level_number', 'TbLevelNumber')
        old_ids = {row['ChestGachaId'] for row in old['treasureGachas']}
        assert len(old_ids) == len(old['treasureGachas'])
        selected = [{field: row[field] for field in FIELDS} for row in gacha if row['ChestGachaId'] in old_ids]
        assert selected == [{field: row[field] for field in FIELDS} for row in old['treasureGachas']]
        by_id = {row['Id']: row for row in levels}
        prefixes = {}
        for previous in old['rewardLevelNumbers']:
            current = by_id[previous['Id']]['Nums']
            assert current[:len(previous['Nums'])] == previous['Nums']
            prefixes[str(previous['Id'])] = {'selected_values': len(previous['Nums']),
                                             'source_values': len(current)}
        code = apk.source.prepared_path / 'official-code'
        paths = []
        for name, content in constructors.sources.items():
            if not content: continue
            candidates = (code / 'common-source/Common' / (name + '.cs'),
                          code / 'common-source/Common.LubanGen' / (name + '.cs'))
            if name in ('Pos2d', 'Vector2', 'Vector3'): candidates = candidates[1:]
            paths.append(next(path for path in candidates if path.is_file()))
        verified_code = apk.source.verify_code_files(sorted(set(paths)))
        apk_hash = apk.source.apk_sha256
    assert (ROOT / DATA).read_bytes() == raw and (ROOT / LOADER).read_bytes() == loader
    assert sha((ROOT / (DATA + '.meta')).read_bytes()) == meta
    proof = {'manifest': '911_156995', 'apk_sha256': apk_hash, 'sources': sources,
             'official_code': verified_code, 'gacha_fields': list(FIELDS), 'gacha_ids': sorted(old_ids),
             'multiplier_prefixes': prefixes,
             'loader': {'path': LOADER, 'sha256': sha(loader)},
             'binding_tool': {'path': Path(__file__).relative_to(ROOT).as_posix(),
                              'sha256': sha(Path(__file__).read_bytes())},
             'operation': 'Verify only existing exploration gacha fields consumed by the runtime and existing multiplier entries; retain the mixed-source payload and compatibility identity.',
             'output': {'path': DATA, 'sha256': sha(raw), 'meta_sha256': meta}}
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Bound existing exploration gacha projections and multiplier entries to the current source.')


if __name__ == '__main__':
    bind()
