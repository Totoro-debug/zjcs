"""Bind the shared map foreground wait to the selected official client source."""
import hashlib
import json
import argparse
from pathlib import Path

from official_source import OfficialSource, ROOT


def main(check=False):
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([code / 'WaitMapIsFront.cs'])
    outputs = {}
    for relative in (
        'unity/Assets/Game/Runtime/Offline/Story/StoryMapFrontWait.cs',
        'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryMapFront.cs',
    ):
        path = ROOT / relative
        metadata = Path(str(path) + '.meta')
        if not metadata.exists():
            if check:
                raise ValueError('Missing installed wait metadata: ' + str(metadata))
            metadata.write_text('fileFormatVersion: 2\nguid: ' + hashlib.md5(
                ('zjcs:story-map-front:' + relative).encode()).hexdigest()
                + '\nMonoImporter:\n  externalObjects: {}\n', 'utf8', newline='\n')
        for item in (path, metadata):
            outputs[item.relative_to(ROOT).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()
    proof = dict(manifest=source.version, inputs=inputs, outputs=outputs,
        generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        adaptation='Original foreground and splash conjunction, scaled ten-second timeout, initial mask reset and input block; no extra final frame. The local host has no animated splash and reads its actual shared-world and native-camera load barrier. Story cancellation and failure use the common abort path.')
    receipt = ROOT / 'assets/reference/official-map/story-map-front-wait-source-manifest.json'
    if check:
        if json.loads(receipt.read_bytes()) != proof:
            raise ValueError('Installed map foreground wait differs from its official source receipt')
        print('STORY_MAP_FRONT_SOURCE_PASSED')
    else:
        receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    main(parser.parse_args().check)
