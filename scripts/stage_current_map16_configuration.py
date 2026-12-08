"""Decode only the installed Whale Island map selection from current official inputs."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_ec_codec import Formats
from official_tables import Constructors
from prepare_mainline_map_definition import MainlineMapSource


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf8')


class CurrentMap16Source(MainlineMapSource):
    def __init__(self):
        self.map_id = 16
        self.apk = Apk.current()
        self.code = self.apk.source.prepared_path / 'official-code'
        self.constructors, self.formats = Constructors(self.code), Formats(self.code)
        self.inputs, self.template_sources = {}, {}

    def checked_code(self):
        paths = set(self.formats.sources.values())
        for name in self.constructors.sources:
            paths.add(next(path for path in (self.code / 'common-source' / folder / (name + '.cs')
                for folder in ('Common', 'Common.LubanGen')) if path.is_file()))
        for name in ('MapRootEntityLiteSingleInfo', 'MapRootEntityLiteGridInfo', 'MapRootEntityLiteAreaInfo',
                     'MapInfoWrap', 'MapWorldLoEntityInfoWrap', 'EntityPositionInfo', 'SpawnEntityLiteInfo',
                     'LoEntityComponentSpawnSupportInfo', 'GridMoverComponent', 'GridMoverComponentInfo'):
            paths.add(self.code / 'common-source/Common' / (name + '.cs'))
            formatter = self.code / 'common-source/MessagePack.Formatters.Common' / (name + 'Formatter.cs')
            if formatter.exists():
                paths.add(formatter)
        return self.apk.source.verify_code_files(sorted(paths))


def stage(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    tools = {name: sha((ROOT / name).read_bytes()) for name in (
        'official-source.json', 'scripts/stage_current_map16_configuration.py',
        'scripts/prepare_mainline_map_definition.py', 'scripts/official_ec_codec.py',
        'scripts/official_map_codec.py', 'scripts/official_tables.py', 'scripts/official_apk.py')}
    source = CurrentMap16Source()
    try:
        definition, decoded = source.decode()
        code = source.checked_code()
        outputs = []
        for name, value in decoded.items():
            path = 'unity/Assets/Official/World/Map/16/Source/' + name + '.json'
            previous = (ROOT / path).read_bytes()
            raw = encode(value)
            (work / (name + '.json')).write_bytes(raw)
            outputs.append(dict(path=path, previous_sha256=sha(previous), sha256=sha(raw),
                equal_values=json.loads(previous) == value, staged=name + '.json'))
            print(name, 'equal values:', json.loads(previous) == value, flush=True)
        (work / 'definition.json').write_bytes(encode(definition))
        for name, digest in tools.items():
            assert sha((ROOT / name).read_bytes()) == digest, name
        plan = dict(manifest=source.apk.version, apk_sha256=source.apk.source.apk_sha256, tools=tools,
            generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
            inputs=source.inputs, template_sources=source.template_sources, original_code=code, outputs=outputs,
            definition=dict(staged='definition.json', sha256=sha(encode(definition))), installed=False)
        (work / 'map16-configuration-plan.json').write_bytes(encode(plan))
    finally:
        source.apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work.resolve())
