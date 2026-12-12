"""Bind the installed shared partner Animator closure to current formal NPC assets."""
from official_source import current_version
import argparse
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import sha, encode


RECEIPT = 'assets/reference/current-partner-shared-battle-animators-source-manifest.json'
HISTORICAL = 'assets/reference/partner-native-battle-animators-source-manifest.json'
CURRENT = 'assets/reference/battle-animation/npc-mecanim-source-manifest.json'
GUID = re.compile(rb'guid: ([a-f0-9]{32})')


def bind(work):
    assert work.is_dir() and work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent Animator edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    assert json.loads(read('official-source.json'))['active'] == source.version == current_version()
    previous = json.loads(read(HISTORICAL))
    current = json.loads(read(CURRENT))
    assert current['manifest'] == source.version
    conversion = current['native_conversion']
    assert sha(read(conversion['path'])) == conversion['sha256']
    retained, = previous['retained_controller_bindings']
    assert retained['binding']['NpcId'] == 10607
    outputs = {r['path']: r['sha256'] for r in current['outputs']}
    old_outputs = {r['installed']['path']: r['installed']['sha256'] for r in retained['assets']}
    pairs, remap = [], {}
    for old in retained['assets']:
        path = old['installed']['path']
        if path.endswith('.meta'):
            continue
        assert Path(path).suffix == '.anim' or Path(path).suffix == '.controller'
        suffix = path.split('/npc_middle_model/', 1)[1]
        selected, = [p for p in outputs if p.endswith('/npc_middle_model/' + suffix)]
        raw, meta = read(path), read(path + '.meta')
        assert sha(raw) == old_outputs[path] and sha(meta) == old_outputs[path + '.meta']
        payload, selected_meta = read(selected), read(selected + '.meta')
        assert sha(payload) == outputs[selected] and sha(selected_meta) == outputs[selected + '.meta']
        old_guid = re.search(rb'^guid: ([a-f0-9]{32})', meta, re.M)[1]
        new_guid = re.search(rb'^guid: ([a-f0-9]{32})', selected_meta, re.M)[1]
        assert new_guid not in remap
        remap[new_guid] = old_guid
        pairs.append(dict(path=path, selected=selected, raw=raw, meta=meta, payload=payload))
    assert len(pairs) == 18 and len(set(remap.values())) == 18
    rows = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        native = apk.objects('defaultpackage_assets_appearanceassets_npc_npc_middle_model_anim.bundle')
        for pair in pairs:
            path, raw, payload = pair['path'], pair['raw'], pair['payload']
            # Both modules already select the same official asset path. Only their
            # independently scoped GUIDs differ; never infer equality by name alone.
            payload = GUID.sub(lambda m: b'guid: ' + remap[m[1]], payload)
            assert payload == raw, ('Current shared Animator content changed; replace separately', path)
            kind = 'AnimationClip' if path.endswith('.anim') else 'AnimatorController'
            parsed = documents(payload.decode())
            root, = [v[kind] for v in parsed.values() if kind in v]
            obj, = [o for o in native if o.type.name == kind and o.read().m_Name == root['m_Name']]
            key = next(k for k in current['sources'] if k.lower() == (obj.assets_file.name + ':' + str(obj.path_id)).lower())
            assert current['sources'][key]['sha256'] == sha(obj.get_raw_data())
            references = []
            if kind == 'AnimatorController':
                for pointer in obj.read().m_AnimationClips:
                    clip = pointer.deref()
                    clip_key = next(k for k in current['sources'] if k.lower() == (clip.assets_file.name + ':' + str(clip.path_id)).lower())
                    assert current['sources'][clip_key]['sha256'] == sha(clip.get_raw_data())
                    references.append(dict(name=clip.read().m_Name, source=apk.provenance(clip), original_sha256=sha(clip.get_raw_data())))
                names = {documents(p['payload'].decode())[7400000]['AnimationClip']['m_Name'] for p in pairs if p['path'].endswith('.anim')}
                assert {r['name'] for r in references} == names
            rows.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(pair['meta']), type=kind,
                source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                reused_current=dict(path=pair['selected'], sha256=sha(pair['payload']), receipt=CURRENT),
                serialized_version=root['serializedVersion'], reference_guids=sorted(g.decode() for g in GUID.findall(raw)),
                native_clips=references,
                operation='Retain identical complete current formal NPC payload after explicit closure GUID remapping; no unused assets converted'))
            inputs.pop(path)
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    catalog_path = 'unity/Assets/Official/Combat/NativePartnerAnimators/Resources/Combat/NativePartnerAnimators/catalog.asset'
    catalog = read(catalog_path)
    entry, = [r for v in documents(catalog.decode().replace('\r\n', '\n')).values() for r in v['MonoBehaviour']['entries'] if r['NpcId'] == 10607]
    assert entry == retained['binding']
    controller, = [r for r in rows if r['type'] == 'AnimatorController']
    assert entry['Controller']['guid'].encode() in remap.values()
    assert re.search(rb'^guid: ([a-f0-9]{32})', (ROOT / (controller['path'] + '.meta')).read_bytes(), re.M)[1].decode() == entry['Controller']['guid']
    inputs['scripts/bind_current_partner_shared_animators.py'] = sha(Path(__file__).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_receipt=HISTORICAL, current_receipt=CURRENT, guid_remap={k.decode(): v.decode() for k, v in remap.items()},
        outputs=rows, catalog_binding=dict(installed_path=catalog_path, installed_sha256=sha(catalog), entry=entry,
            scope='Only the retained shared-controller binding; other catalog entries keep their separate sources'),
        operation='Authenticate the already installed shared partner controller/clip closure through the current formal NPC module and actual current native objects. Preserve every existing payload byte, GUID, local ID, format and catalog binding. No new assets or runtime validation needed for identical formats.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound current shared partner Animator assets:', len(rows), 'changed: 0', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
