"""Extract changed-schema samples only from the selected staged map resources."""
from official_source import current_version
import argparse
import base64
import json
from pathlib import Path

from official_apk import ROOT
from official_ec_codec import Reader
from official_source import OfficialSource
from prepare_current_shared_map_resources import UsedFormats
from refresh_current_battle_bgm_assets import sha, encode


def prepare(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    plan_path = work / 'complete-shared-resource-plan.json'
    plan = json.loads(plan_path.read_bytes())
    source = OfficialSource()
    assert source.version == plan['manifest'] == current_version()
    wanted = {row['type'] for row in plan['requires_validation']}

    class Samples(UsedFormats):
        def __init__(self):
            super().__init__(source.prepared_path / 'official-code')
            self.samples = {}

        def read(self, reader, typ):
            start = reader.pos
            value = super().read(reader, typ)
            short = typ.strip().removeprefix('Common.')
            if short in wanted and value is not None:
                raw = reader.data[start:reader.pos]
                self.samples[(short, sha(raw))] = dict(type=short, raw=base64.b64encode(raw).decode(), expected=value)
            return value

    formats = Samples()
    selected = {row.get('original_path'): row for row in plan['outputs'] if row.get('original_path')}
    for original, decoded in plan['decoded'].items():
        row = selected[original]
        raw = (work / 'staged' / row['path']).read_bytes()
        assert sha(raw) == row['sha256'] == decoded['sha256']
        reader = Reader(raw)
        value = formats.read(reader, decoded['type'])
        assert reader.pos == len(raw)
        if decoded['type'] == 'EcPersistentConfig':
            for entity in value['EcRawEntities']:
                for component in entity['EcRawComponents']:
                    info = component['ComponentInfoBytes']
                    formats.component(component['ComponentType'], bytes(info) if info is not None else None)
    samples = sorted(formats.samples.values(), key=lambda row: (row['type'], row['raw']))
    assert {row['type'] for row in samples} == wanted
    fixture = ROOT / 'scripts/fixtures/current_shared_map_format_validation.cs'
    inputs = dict(plan['inputs'])
    inputs.update(source.verify_code_files(sorted(set(formats.sources.values()))))
    inputs['scripts/prepare_current_shared_map_format_validation.py'] = sha(Path(__file__).read_bytes())
    inputs[fixture.relative_to(ROOT).as_posix()] = sha(fixture.read_bytes())
    document = dict(manifest=source.version, plan_sha256=sha(plan_path.read_bytes()), samples=samples, inputs=inputs)
    (work / 'changed-format-samples.json').write_bytes(encode(document))
    print('Prepared changed-format native samples:', len(samples), 'types:', len(wanted), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
