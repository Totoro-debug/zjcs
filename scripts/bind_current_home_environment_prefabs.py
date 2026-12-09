"""Rebind existing day/night prefabs after exact native hierarchy and field comparison."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_reindexed_control_subtrees import exact_numbers
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents, identity

RECEIPT = 'assets/reference/current-home-environment-prefabs-source-manifest.json'
HISTORY = 'assets/reference/home-environment-native-source-manifest.json'


def bind(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(name):
        assert name not in dirty, ('Concurrent input', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    source = OfficialSource()
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    assert sha(read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    origin = history['recovery']['prefabs'][0]['originalSource']
    raw = (work / (origin['bundle_hash'] + '.bundle')).read_bytes()
    assert sha(raw) == origin['raw_sha256'] and len(raw) == origin['raw_size']
    assert hashlib.md5(raw).hexdigest() == origin['bundle_hash']
    old = UnityPy.load(Apk.decode(raw))
    old.path = str(work)
    results = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        current = apk.objects(origin['bundle'])
        for name in ('Day', 'Night'):
            target = 'unity/Assets/Official/Home/EnvironmentNative/' + name + '.prefab'
            payload, meta = read(target), read(target + '.meta')
            assert any(path == target and digest == sha(payload) and version == '884_156692'
                       for path, digest, version, _, _ in records(history))
            selected, = [row for row in history['recovery']['prefabs'] if row['name'] == name + '_Common']
            previous, = [obj for obj in old.objects if identity(obj) == selected['originalRoot'].lower()]
            latest, = [obj for obj in current if obj.type.name == 'GameObject' and obj.peek_name() == name + '_Common']
            pairs, mapping, script_proofs, context = [], {}, [], []
            def add(a, b, owned=True):
                key = identity(a)
                assert key not in mapping or mapping[key] == identity(b)
                mapping[key] = identity(b)
                if owned: pairs.append((a, b))
            def pair(a, b):
                x, y = a.read(), b.read()
                assert x.m_Name == y.m_Name and len(x.m_Component) == len(y.m_Component)
                add(a, b)
                for u, v in zip(x.m_Component, y.m_Component, strict=True):
                    u, v = u.component.deref(), v.component.deref()
                    assert u.type.name == v.type.name
                    add(u, v)
                for u, v in zip(x.m_Component[0].component.read().m_Children, y.m_Component[0].component.read().m_Children, strict=True):
                    pair(u.read().m_GameObject.deref(), v.read().m_GameObject.deref())
            pair(previous, latest)
            # The two deliberately detached references retain their authored
            # targets. Authenticate those targets by exact hierarchy paths.
            def hierarchy(transform):
                result = []
                while transform:
                    data = transform.read()
                    result.append(data.m_GameObject.read().m_Name)
                    transform = data.m_Father.deref() if data.m_Father.path_id else None
                return list(reversed(result))
            for label in ('Sky', 'FocusObj'):
                a, = [obj for obj in old.objects if obj.type.name == 'GameObject' and obj.peek_name() == label]
                b, = [obj for obj in current if obj.type.name == 'GameObject' and obj.peek_name() == label]
                a, b = a.read().m_Component[0].component.deref(), b.read().m_Component[0].component.deref()
                assert a.type.name == b.type.name == 'Transform' and hierarchy(a) == hierarchy(b)
                add(a, b, False)
                context.append(dict(previous=identity(a), current=identity(b), hierarchy=hierarchy(a),
                                    previous_sha256=sha(a.get_raw_data()), sha256=sha(b.get_raw_data())))
            for a, b in pairs:
                if a.type.name != 'MonoBehaviour': continue
                u, v = a.read(check_read=False).m_Script.deref(), b.read(check_read=False).m_Script.deref()
                assert u.type.name == v.type.name == 'MonoScript'
                before, after = u.read_typetree(check_read=True), v.read_typetree(check_read=True)
                assert exact_numbers(before) == exact_numbers(after)
                add(u, v, False)
                script_proofs.append(dict(previous=identity(u), current=identity(v), fields=after,
                    previous_sha256=sha(u.get_raw_data()), sha256=sha(v.get_raw_data())))
            def normalize(value, owner, remap):
                if isinstance(value, dict):
                    if 'm_FileID' in value and 'm_PathID' in value:
                        if not value['m_PathID']: return {'null': True}
                        index = value['m_FileID']
                        cab = Path(owner.assets_file.externals[index-1].path).name.lower() if index else owner.assets_file.name.lower()
                        key = cab + ':' + str(value['m_PathID'])
                        return {'source': mapping.get(key, key) if remap else key}
                    return {key: normalize(item, owner, remap) for key, item in value.items()}
                if isinstance(value, (list, tuple)): return [normalize(item, owner, remap) for item in value]
                return value
            objects = []
            for a, b in pairs:
                if b.type.name == 'MonoBehaviour':
                    right = schemas.read(b)
                    left = schemas.read(SimpleNamespace(assets_file=a.assets_file, read=b.read, read_typetree=a.read_typetree))
                else:
                    left, right = a.read_typetree(check_read=True), b.read_typetree(check_read=True)
                normalized = exact_numbers(normalize(right, b, False))
                assert exact_numbers(normalize(left, a, True)) == normalized, ('Native field changed', identity(a), identity(b))
                objects.append(dict(previous=identity(a), current=identity(b), type=b.type.name,
                    previous_sha256=sha(a.get_raw_data()), sha256=sha(b.get_raw_data()),
                    fields_sha256=sha(json.dumps(normalized, sort_keys=True, separators=(',', ':')).encode())))
            installed = documents(payload.decode('utf-8-sig'))
            assert len(installed) == len(pairs)
            root = history['roots'][name]['fileID']
            assert installed[root]['GameObject']['m_Name'] == name + '_Common'
            transform = installed[installed[root]['GameObject']['m_Component'][0]['component']['fileID']]['Transform']
            assert transform['m_Father'] == {'fileID': 0}
            follower = history['scripts']['CameraFollower']['pointer']['guid']
            follows = [row['MonoBehaviour'] for row in installed.values() if row.get('MonoBehaviour', {}).get('m_Script', {}).get('guid') == follower]
            assert len(follows) == 1 and follows[0]['Target'] == {'fileID': 0}
            results.append(dict(name=name, output=dict(path=target, sha256=sha(payload), meta_sha256=sha(meta)),
                historical_source=selected['originalSource'], current_source=apk.provenance(latest),
                mapping=mapping, objects=objects, scripts=script_proofs, detached_reference_targets=context))
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    for name in ('scripts/bind_current_home_environment_prefabs.py', 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(name)
    for name, digest in inputs.items(): assert sha((ROOT / name).read_bytes()) == digest, name
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, items=results,
        method='Complete native hierarchy paired in authored child/component order; strict complete typed-field comparison with exact float bits and authenticated script/context reference remapping. Existing converted payloads are byte-identical to their authenticated historical projections.',
        scope='Existing Day and Night prefabs only. CameraFollower.Target and root parent retain the existing local-runtime detach adaptations. External resource content is covered by its separate source receipts; no unused scene objects converted.')
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf-8', newline='\n')
    print('Bound current unchanged native day/night graphs:', [len(row['objects']) for row in results], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
