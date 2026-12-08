"""Install the unchanged existing Map16 battle payloads with current source provenance."""
import argparse
import json
import re
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_unity_map16_battle_data import sha
from prepare_unity_map10_battle_data import json_bytes


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    official = OfficialSource()
    folder = work / 'map16-battles-current'
    source_raw = (folder / 'source-plan.json').read_bytes()
    runtime = json.loads((folder / 'runtime-plan.json').read_bytes())
    assert runtime['source_plan_sha256'] == sha(source_raw)
    source = json.loads(source_raw)
    pending = {}
    for plan, receipt_name, exclusions in (
            (source, 'current-map16-battles-source-manifest.json', {'manifest'}),
            (runtime, 'current-map16-battle-runtime-source-manifest.json', {'manifest', 'sourceSha256'})):
        assert plan['manifest'] == official.version and plan['apk_sha256'] == official.apk_sha256
        for name, expected in plan['inputs'].items():
            assert sha((ROOT / name).read_bytes()) == expected, name
        for name, expected in plan['original_code'].items():
            assert sha((ROOT / name).read_bytes()) == expected, name
        output = plan['output']
        target = ROOT / output['path']
        original, replacement = target.read_bytes(), (folder / target.name).read_bytes()
        assert sha(original) == output['previous_sha256'] and sha(replacement) == output['sha256']
        meta = Path(str(target) + '.meta')
        assert sha(meta.read_bytes()) == output['meta_sha256']
        old, new = json.loads(original), json.loads(replacement)
        assert old['manifest'] == '884_156692' and new['manifest'] == official.version
        assert {k: v for k, v in old.items() if k not in exclusions} == {k: v for k, v in new.items() if k not in exclusions}, \
            'Only source identity changes are authorized for this unchanged-payload installation'
        proof = dict(plan, installed=True, format_changed=False,
            operation='Re-extract the installed stage, formation, scene, monster-property and skill closure from the selected latest APK and current resources. The entire installed JSON payload is identical except manifest and source digest; replace directly and retain resource metadata.',
            generator=dict(path=('scripts/stage_current_map16_battle_data.py' if plan is source else 'scripts/stage_current_map16_battle_runtime.py')),
            installer=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())))
        proof['generator']['sha256'] = sha((ROOT / proof['generator']['path']).read_bytes().replace(b'\r\n', b'\n'))
        proof['inputs'] = {name: digest for name, digest in plan['inputs'].items() if name != output['path']}
        proof['output'] = dict(path=output['path'], sha256=sha(replacement), size=len(replacement))
        proof['outputs'] = [dict(path=output['path'], sha256=sha(replacement)),
                            dict(path=output['path'] + '.meta', sha256=sha(meta.read_bytes()))]
        pending[output['path']] = replacement
        pending['assets/reference/official-map/' + receipt_name] = json_bytes(proof)
    current_source = pending[source['output']['path']]
    assert json.loads(pending[runtime['output']['path']])['sourceSha256'] == sha(current_source)
    profile_path = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapProfile.cs'
    editor_path = ROOT / 'unity/Assets/Game/Editor/MainlineMapModuleValidation.cs'
    profile, editor = profile_path.read_bytes(), editor_path.read_bytes()
    old = b'localChannelCount: 1, battleDataManifest: "884_156692", storyDataManifest: "911_156995"'
    assert profile.count(old) == 1
    updated_profile = profile.replace(old, old.replace(b'884_156692', b'911_156995'))
    match = re.search(rb'string\[\] battle = \{([^}]+)\}', editor)
    assert match and match[0].count(b'884_156692') == 1
    updated_editor = editor[:match.start()] + match[0].replace(b'884_156692', b'911_156995') + editor[match.end():]
    assert profile_path.read_bytes() == profile and editor_path.read_bytes() == editor
    for name, raw in pending.items():
        (ROOT / name).write_bytes(raw)
    profile_path.write_bytes(updated_profile)
    editor_path.write_bytes(updated_editor)
    for name, raw in pending.items():
        assert (ROOT / name).read_bytes() == raw
    print('Installed existing unchanged Map16 battle payloads and current version bindings.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work.resolve())
