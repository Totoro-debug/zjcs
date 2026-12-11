"""Replace only existing profession property/entry and wiki table projections."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

from current_native_apk import CurrentNativeApk
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from official_source import OfficialSource
from official_tables import Constructors
from refresh_current_minimap_resource_configuration import layout


RECEIPT = 'assets/reference/profession-ui/current-property-wiki-tables-source-manifest.json'
TARGETS = ('unity/Assets/Game/Resources/ProfessionUI/property-config.json',
           'unity/Assets/Official/ProfessionUI/Config/ProfessionWiki.json')


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve() and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    scope = {r['path']: r for r in removal['removal'] if r['kind'] == 'obsolete_payload'}
    code = source.prepared_path / 'official-code'
    constructors = Constructors()
    assert constructors.source_root == code / 'common-source/Common'
    staged, outputs, tables = {}, [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        decoded = {}
        for name, table in (('prop_cfg', 'TbPropCfgInfo'), ('entry', 'TbEntryInfo'), ('wiki', 'TbWikiInfo')):
            original = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = original.read().m_Script.encode('utf8', 'surrogateescape')
            decoded[name] = json.loads(json.dumps(constructors.table(raw, table)))
            tables.append(dict(name=name, source=apk.provenance(original), object_sha256=sha(original.get_raw_data()),
                payload_sha256=sha(raw), rows=len(decoded[name]), fully_consumed=True))
        for path in TARGETS:
            assert path in scope and not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            old = historical(removal['head'], path)
            if sha(old) != scope[path]['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == scope[path]['sha256']
            previous = json.loads(old)
            if path == TARGETS[0]:
                value = dict(prop_cfg=decoded['prop_cfg'], entry=decoded['entry'])
                for key, identity in (('prop_cfg', 'PropType'), ('entry', 'Id')):
                    selected = {row[identity] for row in previous[key]}
                    value[key] = [row for row in value[key] if row[identity] in selected]
                    assert {row[identity] for row in value[key]} == selected, ('Existing table identity removed', key)
            else:
                value = dict(manifest=source.version, clientRegion=previous['clientRegion'], rows=decoded['wiki'])
                assert len(value['rows']) == len(previous['rows'])
            old_layout, new_layout = defaultdict(set), defaultdict(set)
            layout(previous, old_layout)
            layout(value, new_layout)
            assert old_layout == new_layout, ('Existing table projection format changed', path,
                set(new_layout) - set(old_layout), set(old_layout) - set(new_layout))
            payload = encode(value)
            meta = clean_yaml(historical(removal['head'], path + '.meta'))
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
                format='Same existing JSON table field layout; direct replacement'))
    consumed = []
    for name, content in constructors.sources.items():
        if not content:
            continue
        path = constructors.source_root / (name + '.cs')
        if not path.exists():
            path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        assert path.is_file()
        consumed.append(path)
    region = code / 'launch-source/Common/RegionCodeEnum.cs'
    parser = code / 'common-source/Common/WikiInfoParser.cs'
    assert re.search(r'enum RegionCodeEnum\s*\{\s*CN,', region.read_text('utf-8-sig'))
    assert 'RegionCodeEnum regionCodeEnum = RegionCodeEnum.CN;' in parser.read_text('utf-8-sig')
    assert json.loads(staged[TARGETS[1]])['clientRegion'] == 0
    consumed.extend((region, parser))
    inputs = source.verify_code_files(consumed)
    metadata = code / 'global-metadata.dat'
    code_receipt = json.loads((source.prepared_path / 'code-manifest.json').read_bytes())
    assert sha(metadata.read_bytes()) == code_receipt['metadata_sha256']
    inputs[metadata.relative_to(ROOT).as_posix()] = sha(metadata.read_bytes())
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], tables=tables, outputs=outputs,
        operation='Decode the complete current native Luban payloads using their authenticated constructors; replace only the existing property/entry identities and wiki projection, preserving the local client-region selection, JSON layout, GUIDs and loading paths. The shared decoder defaults to configured source inputs without a code-bound resource version'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs,
        outputs={p: sha(raw) for p, raw in staged.items()})))
    print('Staged existing property/entry and wiki tables:', len(outputs))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve())
    else:
        install(args.work.resolve())
