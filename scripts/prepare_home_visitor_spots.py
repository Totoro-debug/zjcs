"""Port the fixed original visitor road and stand-point controls."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource


DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeVisitorSpots'
RECEIPT = ROOT / 'assets/reference/home-visitor-spots-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original visitor source')
    code = source.prepared_path / 'official-code'
    originals = [code / 'client-source' / (name + '.cs') for name in ('HomeVisitorSpotManager', 'HomeVisitorSpotData')]
    inputs = source.verify_code_files(originals + [code / 'common-source/Common/RandomUtils.cs'])
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs = {}

    def write(path, raw):
        key = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(key):
            raise ValueError('Preserve another visitor-spot edit: ' + key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        outputs[key] = sha(raw)

    def meta(path, folder=False):
        token = hashlib.md5(('zjcs:home-visitor-spots:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        kind = 'DefaultImporter' if folder else 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
        write(Path(str(path) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token + '\n' +
            ('folderAsset: yes\n' if folder else '') + kind + ':\n  externalObjects: {}\n').encode())

    meta(DEST, True)
    for path in originals:
        text = path.read_text('utf-8-sig')
        text = re.sub(r'(?m)^using [^\n]+;\n|^\s*//IL_[^\n]*\n|^\s*\[Rename\([^\n]+\)\]\n', '', text)
        if path.stem == 'HomeVisitorSpotManager':
            anchor = 'public class HomeVisitorSpotManager : MonoBehaviour\n{'
            if text.count(anchor) != 1 or text.count('RandomUtils.Range(') != 2:
                raise ValueError('Verify original visitor manager entry points')
            text = text.replace(anchor, anchor + '\n    public Func<int, int, int> RandomRange { get; set; }\n')
            text = text.replace('RandomUtils.Range(0, list.Count)', 'HomeScheduleRandom.Range(0, list.Count, RandomRange)')
            text = text.replace('RandomUtils.Range(0f, 1f)', 'HomeScheduleRandom.Range(0f, 1f, RandomRange)')
        raw = ('// Selected official visitor road/stand-point control; see its source receipt.\n'
            'using System;\nusing System.Collections.Generic;\nusing UnityEngine;\nusing UnityEngine.Pool;\n'
            'using Zjcs.Official.HomeActorSchedule;\nusing Object = UnityEngine.Object;\n'
            'namespace Zjcs.Official.HomeVisitorSpots\n{\n' + text.strip() + '\n}\n').encode()
        target = DEST / path.name
        write(target, raw); meta(target)
    definition = DEST / 'Zjcs.Official.HomeVisitorSpots.asmdef'
    write(definition, (json.dumps(dict(name='Zjcs.Official.HomeVisitorSpots', references=['Zjcs.Official.HomeActorSchedule']), indent=2) + '\n').encode())
    meta(definition)
    for path in (Path(__file__), ROOT / 'unity/Assets/Game/Runtime/Official/HomeActorSchedule/HomeSchedulePorts.cs',
                 ROOT / 'assets/reference/home-actor-schedule-source-manifest.json'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    validations = [ROOT / path for path in ('scripts/fixtures/home_visitor_spots_validation.cs',
        'scripts/test_home_visitor_spots.ps1','scripts/unity_isolated_desktop.ps1',
        'scripts/unity_internal_display.ps1','scripts/validation_workspace.ps1','scripts/assert_home_validation_project.ps1')]
    result = dict(manifest=source.version, inputs=inputs, outputs=outputs,
        validation_inputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in validations if p.exists()},
        adaptations=['Original curve construction, local stand coordinates, occupation and previous-spot exclusion are retained.',
            'Random range crosses the shared official validation/quantization helper with a mandatory host random source.',
            'Only decompiler annotations, editor-only Rename labels and namespace imports are lowered.'],
        scope='Original visitor road/stand-point control components. Native Ground resources, visitor hosts and formal scene verification remain separate.')
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Prepared original visitor road and stand points:', len(outputs), 'outputs')


if __name__ == '__main__':
    prepare()
