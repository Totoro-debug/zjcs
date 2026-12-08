"""Replace the existing raw interaction table selection without changing its schema."""
import argparse
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_unity_map16_battle_data import sha
from prepare_unity_map10_battle_data import json_bytes


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    official = OfficialSource()
    folder = work / 'map16-interaction-tables-current'
    plan = json.loads((folder / 'plan.json').read_bytes())
    assert plan['manifest'] == official.version and plan['apk_sha256'] == official.apk_sha256
    assert not plan['format_changed'], 'Changed formats require a separate validated installation'
    for name, expected in dict(plan['inputs'], **plan['original_code']).items():
        assert sha((ROOT / name).read_bytes()) == expected, name
    output = plan['output']
    target = ROOT / output['path']
    raw = (folder / target.name).read_bytes()
    assert sha(raw) == output['sha256'] and sha(target.read_bytes()) == output['previous_sha256']
    assert sha(Path(str(target) + '.meta').read_bytes()) == output['meta_sha256']
    current, old = json.loads(raw), json.loads(target.read_bytes())
    assert current.keys() == old.keys()
    assert {name: len(rows) for name, rows in current.items()} == plan['counts']
    assert all(len(current[name]) == len(rows) for name, rows in old.items())
    receipt = dict(plan, installed=True,
        operation='Replace only the installed raw interaction table identities from current official definitions and the two additional current tables. Existing nullable strings and optional string lists retain their declared schema; preserve source identity order and metadata, with no new unused records.',
        installer=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())))
    target.write_bytes(raw)
    path = ROOT / 'assets/reference/official-map/current-map16-interaction-tables-source-manifest.json'
    path.write_bytes(json_bytes(receipt))
    assert sha(target.read_bytes()) == output['sha256']
    print('Installed current existing raw Map16 interaction tables; metadata preserved.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work.resolve())
