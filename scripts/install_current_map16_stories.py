"""Install only the existing Whale Island story closure after isolated Unity import."""
import argparse
import json
import re
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_unity_map16_story_runtime import sha, write_json


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    source = OfficialSource()
    stage = work / 'map16-story-current'
    raw_result = (work / 'map16-story-result.json').read_bytes()
    result = json.loads(raw_result)
    assert result['passed'] and result['graphs'] == 7 and result['nodes'] == 94 and result['options'] == 6
    status = json.loads(Path(json.loads((work / 'story-launch.json').read_text(encoding='utf-8-sig'))['StatusPath']).read_text(encoding='utf-8-sig'))
    assert status['Phase'] == 'completed' and status['ExitCode'] == 0
    assert status['CurrentDesktop'] == status['Desktop'] != status['InputDesktop']
    overlay = json.loads((work / 'map16-story-validation-overlay.json').read_bytes())
    files = {}
    for receipt_name, target in (('source-receipt.json', 'current-map16-story-source-manifest.json'),
                                 ('runtime-receipt.json', 'current-map16-story-runtime-source-manifest.json')):
        payload = (stage / receipt_name).read_bytes()
        receipt = json.loads(payload)
        assert receipt['manifest'] == source.version and receipt['apk_sha256'] == source.apk_sha256
        for row in receipt['outputs']:
            candidate = stage / Path(row['path']).name
            assert sha(candidate.read_bytes()) == row['sha256']
            if candidate.suffix != '.meta':
                files[row['path']] = candidate.read_bytes()
            else:
                assert (ROOT / row['path']).read_bytes() == candidate.read_bytes()
        files['assets/reference/official-map/' + target] = payload
    for row in overlay['files']:
        assert sha((Path(overlay['project']) / row['path']).read_bytes()) == row['sha256']
        assert sha((stage / Path(row['path']).name).read_bytes()) == row['sha256']
    representations = []
    for name, expected in overlay['inputs'].items():
        raw = (ROOT / name).read_bytes()
        assert sha(raw) == expected, name
        if b'\r\n' in raw:
            representations.append(dict(path=name, executed_sha256=expected, repository_lf_sha256=sha(raw.replace(b'\r\n', b'\n')),
                reconstruction='Replace LF with CRLF in the repository LF representation to reproduce executed bytes.'))
    previous = {}
    for name, payload in files.items():
        path = ROOT / name
        if name.startswith('unity/'):
            old = json.loads(path.read_bytes())
            assert old['manifest'] in ('884_156692', source.version)
            previous[name] = sha(path.read_bytes())
            if 'graphs' in old:
                assert set(old['graphs']) == set(json.loads(payload)['graphs']), 'Do not install unused stories'
    profile = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapProfile.cs'
    editor = ROOT / 'unity/Assets/Game/Editor/MainlineMapModuleValidation.cs'
    raw_profile, raw_editor = profile.read_bytes(), editor.read_bytes()
    updated_profile, count = re.subn(rb'(battleDataManifest: "884_156692", storyDataManifest: ")884_156692(")',
                                   rb'\g<1>911_156995\2', raw_profile)
    assert count == 1
    match = re.search(rb'string\[\] story = \{([^}]+)\}', raw_editor)
    assert match
    values = re.findall(rb'"([0-9_]+)"', match[1])
    assert len(values) == 7 and values[-1] == b'884_156692'
    changed = match[0].rsplit(b'"884_156692"', 1)
    updated_editor = raw_editor[:match.start()] + b'"911_156995"'.join(changed) + raw_editor[match.end():]
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, passed=True,
        operation='Unity play-mode import of the installed seven-graph closure with production story DTOs; validate the removed option Text field through current localization, every source node and port, dialogue roles, the new disabled subgraph shady flag, and five-rope hand-in binding. This is data-format validation, not full map gameplay acceptance.',
        format_changed=True, result_sha256=sha(raw_result), fixture_inputs=overlay['inputs'],
        tool_checkout_representations=representations, files=overlay['files'], previous_outputs=previous,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        profile_binding=dict(mapClassId=16, storyResource='Map16/stories', storyDataManifest=source.version))
    for name, payload in files.items():
        (ROOT / name).write_bytes(payload)
    assert profile.read_bytes() == raw_profile and editor.read_bytes() == raw_editor
    profile.write_bytes(updated_profile)
    editor.write_bytes(updated_editor)
    write_json(ROOT / 'assets/reference/official-map/current-map16-story-format-validation-source-manifest.json', proof)
    for name, payload in files.items():
        assert (ROOT / name).read_bytes() == payload
    print('Installed existing Map16 story sources and runtime, preserving metadata and unrelated map gates.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work.resolve())
