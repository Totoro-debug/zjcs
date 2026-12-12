"""Port the fixed original visitor state machine behind its view service boundary."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource


DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeVisitorMotion'
RECEIPT = ROOT / 'assets/reference/home-visitor-motion-source-manifest.json'
NAMES = ('HomeVisitorController', 'HomeVisitorState', 'IStateContext', 'IStateBehavior',
         'StartStateBehavior', 'FreeMoveStateBehavior', 'GoToSpotStateBehavior',
         'EnterSpotStateBehavior', 'WaitStateBehavior', 'ExitSpotStateBehavior',
         'TeleportAppearStateBehavior', 'TeleportDisappearStateBehavior')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original visitor source')
    code = source.prepared_path / 'official-code/client-source'
    originals = [code / (name + '.cs') for name in NAMES]
    inputs = source.verify_code_files(originals + [code / 'HomeVisitorView.cs'])
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs = {}

    def write(path, raw):
        key = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(key):
            raise ValueError('Preserve another visitor-motion edit: ' + key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        outputs[key] = sha(raw)

    def meta(path, folder=False):
        token = hashlib.md5(('zjcs:home-visitor-motion:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        kind = 'DefaultImporter' if folder else 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
        write(Path(str(path) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token + '\n' +
            ('folderAsset: yes\n' if folder else '') + kind + ':\n  externalObjects: {}\n').encode())

    meta(DEST, True)
    for path in originals:
        text = path.read_text('utf-8-sig')
        text = re.sub(r'(?m)^using [^\n]+;\n|^\s*//IL_[^\n]*\n', '', text)
        # The original controller consumes only these view operations. The actual native
        # visitor view implements the boundary; rule checks need no resource/service host.
        text = re.sub(r'\bHomeVisitorView\b', 'IHomeVisitorMotionView', text)
        raw = ('// Selected official visitor state machine; see its source receipt.\n'
            'using System;\nusing System.Collections.Generic;\nusing UnityEngine;\n'
            'using Zjcs.Official.HomeVisitorSpots;\nusing Object = UnityEngine.Object;\n'
            'namespace Zjcs.Official.HomeVisitorMotion\n{\n' + text.strip() + '\n}\n').encode()
        target = DEST / path.name
        write(target, raw); meta(target)
    boundary = DEST / 'IHomeVisitorMotionView.cs'
    write(boundary, (ROOT / 'scripts/templates/home_visitor_motion/IHomeVisitorMotionView.cs').read_bytes())
    meta(boundary)
    definition = DEST / 'Zjcs.Official.HomeVisitorMotion.asmdef'
    write(definition, (json.dumps(dict(name='Zjcs.Official.HomeVisitorMotion', references=['Zjcs.Official.HomeVisitorSpots']), indent=2) + '\n').encode())
    meta(definition)
    for path in (Path(__file__), ROOT / 'scripts/templates/home_visitor_motion/IHomeVisitorMotionView.cs',
                 ROOT / 'assets/reference/home-visitor-spots-source-manifest.json'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    validations = [ROOT / path for path in ('scripts/fixtures/home_visitor_motion_validation.cs',
        'scripts/test_home_visitor_motion.ps1', 'scripts/unity_isolated_desktop.ps1',
        'scripts/unity_internal_display.ps1', 'scripts/validation_workspace.ps1', 'scripts/assert_home_validation_project.ps1')]
    result = dict(manifest=source.version, inputs=inputs, outputs=outputs,
        validation_inputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in validations if p.exists()},
        adaptations=['Only imports, namespace and decompiler annotations are lowered.',
            'The original HomeVisitorView type is replaced by its motion-only service interface; state branches, callbacks and update order are unchanged.'],
        scope='Original visitor motion rules. Native visitor views, Ground binding and complete scene verification remain separate.')
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Prepared original visitor state machine:', len(outputs), 'outputs')


if __name__ == '__main__':
    prepare()
