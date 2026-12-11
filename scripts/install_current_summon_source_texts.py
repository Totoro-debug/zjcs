"""Reinstall only the existing summon skeleton and atlas text assets."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from convert_official_skeletons import reader_type
from current_native_apk import CurrentNativeApk
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from official_source import OfficialSource
from refresh_current_minimap_resource_configuration import layout


RECEIPT = 'assets/reference/battle-rules/current-summon-source-texts-source-manifest.json'
TARGETS = [(str(i), f'defaultpackage_assets_appearanceassets_summons_summons_{i}.bundle',
    f'summons_{i}.skel', f'summons_{i}.atlas', 'unity/Assets/Official/Combat/Summons') for i in (3181, 3193)]
BUTTERFLIES = [
    ('home_butterfly_SkeletonData', 'defaultpackage_assets_appearanceassets_home_home_butterfly.bundle',
     'home_butterfly.skel', 'home_butterfly.atlas', 'unity/Assets/Official/World/Map/14/NativeButterflies'),
    ('Effect_Butterfly_SkeletonData', 'defaultpackage_share_59d476a8ec81fca5d04ff10b20762f4c.bundle',
     'Effect_Butterfly', 'Effect_Butterfly.atlas', 'unity/Assets/Official/World/Map/14/NativeButterflies'),
]


def stage(work, removal_path, targets=TARGETS, receipt=RECEIPT):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / receipt).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    deleted = {r['path']: r for r in removal['removal']}
    reader_class, _ = reader_type()
    inputs, staged, outputs = {}, {}, []
    code_path = 'scripts/convert_official_skeletons.py'
    inputs[code_path] = sha((ROOT / code_path).read_bytes())
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        inputs[union['path']] = sha((ROOT / union['path']).read_bytes())
        for identity, bundle, skeleton_name, atlas_name, destination in targets:
            objects = apk.objects(bundle)
            for suffix, asset_suffix in [('skeleton-source.txt', '.skel'), ('atlas-source.txt', '.atlas')]:
                path = f'{destination}/{identity}.{suffix}'
                assert deleted[path]['kind'] == 'obsolete_payload'
                assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
                old = historical(removal['head'], path)
                if sha(old) != deleted[path]['sha256']:
                    old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
                assert sha(old) == deleted[path]['sha256'], path
                meta = clean_yaml(historical(removal['head'], path + '.meta'))
                obj, = [o for o in objects if o.type.name == 'TextAsset' and o.peek_name() == (skeleton_name if asset_suffix == '.skel' else atlas_name)]
                raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
                if asset_suffix == '.skel':
                    if raw.lstrip().startswith(b'{'):
                        value = json.loads(raw)
                    else:
                        reader = reader_class()
                        value = reader.convert(raw)
                        assert reader.inp.index == len(raw)
                    before, after = defaultdict(set), defaultdict(set)
                    layout(json.loads(old), before)
                    layout(value, after)
                    assert before == after, ('Skeleton text field format changed', path)
                    # The exact selected model and animation scope is retained.
                    assert set(value['animations']) == set(json.loads(old)['animations'])
                    payload = encode(value)
                    format_description = 'Same decoded skeleton JSON field/type layout and existing animation selection'
                else:
                    assert old.decode('utf-8-sig').splitlines() == raw.decode().splitlines(), ('Atlas format/content changed', path)
                    payload = raw
                    format_description = 'Same UTF-8 atlas text format and page/region data'
                staged[path], staged[path + '.meta'] = payload, meta
                outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
                    source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), raw_sha256=sha(raw),
                    format=format_description + '; direct replacement'))
    staged[receipt] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256, native_inputs=union,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs,
        operation='Reinstall only the selected existing skeleton and atlas text resources from current complete native inputs; preserve the existing model and animation selection. Runtime definitions, renderer, texture and material references are maintained separately'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(texts=len(outputs), work=str(work))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--removal-plan', type=Path)
    parser.add_argument('--butterflies', action='store_true')
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve(), BUTTERFLIES if args.butterflies else TARGETS,
            'assets/reference/official-map/current-butterfly-source-texts-source-manifest.json' if args.butterflies else RECEIPT)
    else:
        install(args.work.resolve())
