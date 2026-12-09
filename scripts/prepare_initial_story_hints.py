"""Recover the Chinese hints referenced by the selected onboarding graphs."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from prepare_map16_story_source import decode_localization
from prepare_unity_map13_sources import meta


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    graph = ROOT / 'unity/Assets/Official/Home/Source/initial-mainline-stories.json'
    graph_receipt = ROOT / 'assets/reference/character-creation/initial-mainline-source-manifest.json'
    evidence = json.loads(graph_receipt.read_bytes())
    if hashlib.sha256(graph.read_bytes()).hexdigest() != evidence['output']['sha256']:
        raise ValueError('Selected original onboarding graphs changed')
    keys = set()

    def visit(value):
        if isinstance(value, dict):
            if value.get('TipUIKeyId', 0):
                keys.add('story_tip_' + str(value['TipUIKeyId']))
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(json.loads(graph.read_bytes())['graphs'])
    island = ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json'
    island_receipt = ROOT / 'assets/reference/official-map/current-map10-story-source-manifest.json'
    island_evidence = json.loads(island_receipt.read_bytes())
    if hashlib.sha256(island.read_bytes()).hexdigest() != island_evidence['output']['sha256']:
        raise ValueError('Selected original island graphs changed')
    visit(json.loads(island.read_bytes())['graphs'])
    with Apk.current() as apk:
        if evidence['manifest'] != apk.version or island_evidence['manifest'] != apk.version:
            raise ValueError('Use the selected original onboarding graphs')
        localized, language = decode_localization(apk, keys, keys)
        output = ROOT / 'unity/Assets/Game/Resources/StoryUI/initial-mask-hints.json'
        raw = (json.dumps(dict(Manifest=apk.version, Entries=[dict(Key=key, Text=localized[key])
            for key in sorted(keys)]), ensure_ascii=False, indent=2) + '\n').encode()
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        sources = [graph, graph_receipt, island, island_receipt,
                   Path(__file__).resolve(), ROOT / 'scripts/prepare_map16_story_source.py']
        code = apk.source.prepared_path / 'official-code/common-source/Common/LanguageUtils.cs'
        proof = dict(manifest=apk.version, language=language,
            inputs={p.relative_to(ROOT).as_posix(): sha(p) for p in sources},
            official_sources=apk.source.verify_code_files([code]),
            outputs={output.relative_to(ROOT).as_posix(): hashlib.sha256(raw).hexdigest()})
        (work / output.name).write_bytes(raw)
        output.write_bytes(raw)
        meta(output)
        (ROOT / 'assets/reference/character-creation/initial-mask-hints-source-manifest.json').write_text(
            json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('Recovered original story hints:', len(keys))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    prepare(parser.parse_args().workspace)
