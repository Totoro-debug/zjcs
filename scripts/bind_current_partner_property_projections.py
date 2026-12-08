"""Bind unchanged, consumed partner property UI fields to the selected APK."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors

DATA = 'unity/Assets/Official/Partners/partner-property-ui.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionPropertyBindings.cs'
OUTPUT = 'assets/reference/current-partner-property-ui-projections-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert not dirty.intersection((DATA, DATA + '.meta', LOADER))
    assert not (ROOT / OUTPUT).exists()
    raw, loader = (ROOT / DATA).read_bytes(), (ROOT / LOADER).read_bytes()
    meta = sha((ROOT / (DATA + '.meta')).read_bytes())
    old = json.loads(raw)
    assert old['manifest'] == '884_156692'
    fields = ('PropType', 'EntryId', 'Percent', 'Float', 'Unit', 'SmallIcon')
    assert all(token.encode() in loader for token in ('row.PropType', 'row.EntryId', 'row.Percent',
                                                        'row.Float', 'row.Unit', 'row.SmallIcon', 'row.Icon'))
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        constructors = Constructors(apk.source.prepared_path / 'official-code')
        mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
            r'new (Tb\w+)\(loader\("([^"]+)"\)', constructors.source('Tables'))}
        sources, tables = {}, {}
        for name in ('prop_cfg', 'entry'):
            kind = mapping[name]
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            payload = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            tables[name] = json.loads(json.dumps(constructors.table(payload, kind), ensure_ascii=False))
            sources[name] = {'source': apk.provenance(obj), 'payload_sha256': sha(payload), 'constructor': kind}
        code_paths = []
        for name, text in constructors.sources.items():
            if not text: continue
            options = [apk.source.prepared_path / 'official-code/common-source/Common' / (name + '.cs'),
                       apk.source.prepared_path / 'official-code/common-source/Common.LubanGen' / (name + '.cs')]
            if name in ('Pos2d', 'Vector2', 'Vector3'): options = options[1:]
            code_paths.append(next(path for path in options if path.is_file()))
        code = apk.source.verify_code_files(sorted(set(code_paths)))
        apk_hash = apk.source.apk_sha256
    current_props = {row['PropType']: row for row in tables['prop_cfg']}
    assert len(current_props) == len(old['prop_cfg'])
    for row in old['prop_cfg']:
        assert {k: row[k] for k in fields} == {k: current_props[row['PropType']][k] for k in fields}
    used = {row['EntryId'] for row in old['prop_cfg'] if row['EntryId'] > 0}
    prior_entries = {row['Id']: row for row in old['entry']}
    current_entries = {row['Id']: row for row in tables['entry']}
    assert used <= prior_entries.keys() and used <= current_entries.keys()
    unchanged = sorted(identity for identity in used if prior_entries[identity]['Icon'] == current_entries[identity]['Icon'])
    different = sorted(used - set(unchanged))
    assert different == [75] and prior_entries[75]['Icon'] == '' and current_entries[75]['Icon'] is None
    assert (ROOT / DATA).read_bytes() == raw and (ROOT / LOADER).read_bytes() == loader
    assert sha((ROOT / (DATA + '.meta')).read_bytes()) == meta
    proof = {'manifest': '911_156995', 'apk_sha256': apk_hash, 'sources': sources,
             'official_code': code, 'property_fields': list(fields), 'property_rows': len(old['prop_cfg']),
             'unchanged_entry_icon_ids': unchanged, 'entry_icons_requiring_separate_migration': different,
             'operation': 'Verify only the property fields and entry icons used by the existing property UI. Retain the mixed-source payload and migrate the changed null icon separately.',
             'loader': {'path': LOADER, 'sha256': sha(loader)},
             'binding_tool': {'path': Path(__file__).relative_to(ROOT).as_posix(), 'sha256': sha(Path(__file__).read_bytes())},
             'output': {'path': DATA, 'sha256': sha(raw), 'meta_sha256': meta}}
    (ROOT / OUTPUT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Bound', len(old['prop_cfg']), 'property rows and', len(unchanged), 'unchanged used entry icons.')


if __name__ == '__main__':
    bind()
