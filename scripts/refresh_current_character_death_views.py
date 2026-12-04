"""Refresh only the installed role-to-death-graph bindings from current native views."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from UnityPy.classes import PPtr
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource

TARGET = 'unity/Assets/Game/Resources/Combat/character-death-views.json'
RECEIPT = 'assets/reference/battle-animation/current-character-death-views-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert TARGET not in dirty and TARGET + '.meta' not in dirty
    raw = (ROOT / TARGET).read_bytes()
    old = json.loads(raw)
    assert set(old) == {'manifest', 'roles'} and old['manifest'] != OfficialSource().version
    source = OfficialSource()
    code_path = source.prepared_path / 'code-manifest.json'
    code = json.loads(code_path.read_bytes())
    assert code['manifest'] == source.version
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    inputs = {code_path.relative_to(ROOT).as_posix(): sha(code_path.read_bytes())}
    for name, row in code['assemblies'].items():
        path = managed / name
        assert sha(path.read_bytes()) == row['decoded_sha256'], name
        inputs[path.relative_to(ROOT).as_posix()] = row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    roles, evidence = [], []
    names = {'mDiePlayable': ('normal', 'playable_die'), 'mDieOnStartPlayable': ('on_start', 'playable_die_onStart')}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for previous in old['roles']:
            entity_id = previous['entity_id']
            assert set(previous) == {'entity_id', 'try_on_start', *names}
            matches = []
            for component in apk.objects(f'defaultpackage_assets_prefabs_ecentity_fight_fightcharacter_{entity_id}.bundle'):
                if component.type.name != 'MonoBehaviour':
                    continue
                if component.read(check_read=False).m_Script.read().m_ClassName != 'ECViewDriver':
                    continue
                fields = schemas.read(component)
                for reference in fields.get('references', {}).get('RefIds', []):
                    if reference['type']['class'] == 'ECFightRoleCharacterView':
                        matches.append((component, reference))
            component, reference = matches[0] if len(matches) == 1 else (None, None)
            assert component is not None, ('Ambiguous role view', entity_id, len(matches))
            data = reference['data']
            enabled = data['mTryDiePlayableOnStart']
            assert type(enabled) in (bool, int) and enabled in (0, 1)
            row = dict(entity_id=entity_id, try_on_start=bool(enabled))
            targets = {}
            for field, (key, expected_name) in names.items():
                pointer = data[field]
                row[field] = ''
                if pointer['m_PathID']:
                    target = PPtr(**pointer, assetsfile=component.assets_file).deref()
                    assert target.type.name == 'GameObject' and target.read().m_Name == expected_name
                    row[field] = key
                    targets[field] = dict(source=apk.provenance(target), object_sha256=sha(target.get_raw_data()))
            roles.append(row)
            evidence.append(dict(entity_id=entity_id, source=apk.provenance(component),
                object_sha256=sha(component.get_raw_data()), role_view=reference, targets=targets))
        union = apk.native_union_identity
        inputs[union['path']] = union['sha256']
    new = dict(manifest=source.version, roles=roles)
    payload = (json.dumps(new, ensure_ascii=False, indent=2) + '\n').encode()
    if b'\r\n' in raw:
        payload = payload.replace(b'\n', b'\r\n')
    meta = (ROOT / (TARGET + '.meta')).read_bytes()
    assert (ROOT / TARGET).read_bytes() == raw
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    backup = work / 'view-preimage.json'
    assert not backup.exists()
    backup.write_bytes(raw)
    output = dict(path=TARGET, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta))
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=[output], native_views=evidence, schemas=schemas.records,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Replace only installed role death bindings using complete current EC role views and exact native death graph pointers. Preserve role selection, order, JSON field layout and Unity metadata; no unused roles or graphs are converted. Same format, no runtime validation.')
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Current death role bindings:', len(roles), 'changed rows:', sum(a != b for a, b in zip(old['roles'], roles)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work)
