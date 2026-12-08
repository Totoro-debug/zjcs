"""Bind the four installed battle skill slots to the matching current module."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk, ROOT
from official_tables import Constructors


GENERATOR = ROOT / 'scripts/prepare_battle_skill_slots.py'
DATA = 'unity/Assets/Game/Resources/Combat/battle-skill-slots.json'
SIDECAR = 'unity/Assets/Game/Resources/Combat/battle-skill-slots-source-manifest.json'
LOADER = 'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleSkillSlotBindings.cs'
HISTORY = 'assets/reference/battle-hud/skill-slots-source-manifest.json'
RECEIPT = 'assets/reference/battle-hud/current-skill-slots-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    before = {path: (ROOT / path).read_bytes() for path in (DATA, SIDECAR, LOADER, HISTORY)}
    old, sidecar, history = (json.loads(before[path]) for path in (DATA, SIDECAR, HISTORY))
    assert old['manifest'] == sidecar['manifest'] == history['manifest'] == '854_156383'
    assert sidecar['output_sha256'] == history['output_sha256'] == sha(before[DATA])
    source = GENERATOR.read_text(encoding='utf8')
    changes = {
        'from official_unity_schema import ScriptSchemas': 'from current_component_schemas import CurrentSchemas',
        "    source_path = ROOT / 'assets/reference/battle-hud/source-manifest.json'":
            "    source_path = ROOT / 'assets/reference/battle-hud/current-panel-source-manifest.json'",
        "    prefabs = json.loads(source_path.read_bytes())['prefabs']":
            "    current_prefabs = json.loads(source_path.read_bytes())['prefabs']\n"
            "    prefabs = {key: next(row['originalSource'] for row in current_prefabs if row['name'] == name) "
            "for key, name in (('main', 'SkillListContent'), ('skill', 'GameSkillIconItem'))}",
        '    apk, schemas = Apk(), ScriptSchemas()': '    apk, schemas = Apk.current(), CurrentSchemas()',
        "        if root_id != prefabs[key]['path_id'] or value not in trees[key]:":
            "        if key == 'main': value = '/FightMainPanel/Content/Bottom/Anim' + value\n"
            "        if root_id != prefabs[key]['path_id'] or value not in trees[key]:",
        "    rules_path = ROOT / 'assets/official/rules.json'":
            "    rules_path = ROOT / 'unity/Assets/Official/Combat/rules.json'",
        "'manifest': '854_156383'": "'manifest': '911_156995'",
        "ROOT / '.tools/source-packages/current/884_156692/official-code' / p":
            "apk.source.prepared_path / 'official-code' / p",
        'sha((output_root / p).read_bytes())': 'sha((ROOT / p).read_bytes())',
        '    output.write_bytes(payload)':
            '    output.parent.mkdir(parents=True, exist_ok=True)\n'
            '    receipt_path.parent.mkdir(parents=True, exist_ok=True)\n'
            '    output.write_bytes(payload)',
    }
    for old_text, new_text in changes.items():
        assert old_text in source, old_text
        source = source.replace(old_text, new_text)
    namespace = {'__file__': str(GENERATOR), '__name__': 'current_skill_slot_stage'}
    exec(compile(source, str(GENERATOR), 'exec'), namespace)
    namespace['build'](work)
    candidate = (work / DATA).read_bytes()
    generated = json.loads((work / HISTORY).read_bytes())
    current = json.loads(candidate)
    assert current['manifest'] == generated['manifest'] == '911_156995'
    assert {k: v for k, v in old.items() if k != 'manifest'} == {k: v for k, v in current.items() if k != 'manifest'}
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        constructors = Constructors(apk.source.prepared_path / 'official-code')
        mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
                   re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
        obj = apk.asset('config_luban', '/function_limit.g.bytes')
        raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        rows = constructors.table(raw, mapping['function_limit'])
        selected = [row for row in rows if row['Type'] == 62 and row['Key0'] == 0 and row['Key1'] == 0]
        assert selected == generated['pet_unlock_input']['rows']
        table = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), payload_sha256=sha(raw),
                     constructor=mapping['function_limit'])
        apk_sha256 = apk.source.apk_sha256
    loader = before[LOADER]
    assert loader.count(b'854_156383') == 1
    updated_loader = loader.replace(b'854_156383', b'911_156995')
    new_sidecar = (json.dumps(dict(manifest='911_156995', output_sha256=sha(candidate))) + '\n').encode()
    for path, raw in before.items():
        assert (ROOT / path).read_bytes() == raw, ('Concurrent change', path)
    for path, digest in generated['runtime'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    generated['format_changed'] = False
    generated['apk_sha256'] = apk_sha256
    generated['unlock_table'] = table
    generated['previous'] = {path: sha(raw) for path, raw in before.items()}
    generated['meta_sha256'] = sha((ROOT / (DATA + '.meta')).read_bytes())
    generated['outputs'] = {DATA: sha(candidate), SIDECAR: sha(new_sidecar), LOADER: sha(updated_loader)}
    generated['binding_tool_sha256'] = sha(Path(__file__).read_bytes())
    generated['operation'] = ('Compare the existing four inline skill slots, standalone slot, ordered states and pet unlock condition '
                              'with the current native skill module; retain existing resource paths and format.')
    (ROOT / DATA).write_bytes(candidate)
    (ROOT / SIDECAR).write_bytes(new_sidecar)
    (ROOT / LOADER).write_bytes(updated_loader)
    (ROOT / RECEIPT).write_bytes((json.dumps(generated, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())
    print('Bound the existing battle skill slots to the matching current source.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    bind(parser.parse_args().workspace)
