"""Restore the current FightMainPanel's authored StoryNodeRegister bindings."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path

from official_source import OfficialSource, ROOT

PROOF = ROOT / 'assets/reference/battle-hud/current-panel-source-manifest.json'
OUTPUT = ROOT / 'unity/Assets/Game/Resources/Combat/current-hud-story-nodes.json'
RECEIPT = ROOT / 'assets/reference/battle-hud/current-story-nodes-source-manifest.json'
BINDING = ROOT / 'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleHudView.StoryNodes.cs'


def identity(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def prepare(write=False):
    source = OfficialSource()
    proof = json.loads(PROOF.read_bytes())
    if proof['manifest'] != source.version or source.version != current_version():
        raise ValueError('Use the selected current battle HUD source')
    panel, = [row for row in proof['prefabs'] if row['name'] == 'FightMainPanel']
    # The historical selection_basis is a runtime catalog that is subsequently
    # updated by other HUD migrations. Bindings consume the immutable recovered
    # prefab and its original APK/export inputs, rather than that selector.
    for row in (proof['input_manifest'], proof['native_export']):
        if identity(ROOT / row['path']) != row:
            raise ValueError('The current HUD original input receipt changed')
    cache = (ROOT / proof['input_manifest']['path']).parent
    inputs = json.loads((cache / 'source-manifest.json').read_bytes())
    export = json.loads((cache / 'native-export-source-manifest.json').read_bytes())
    code_raw = (source.prepared_path / 'code-manifest.json').read_bytes()
    # Cache relocation retained the export receipt's original byte identity.
    old_code = code_raw.replace(
        b'.tools/source-packages/current/',
        b'.tools/source-packages/current/' + source.version.encode() + b'/',
    )
    if (inputs['manifest'] != source.version or export['manifest'] != source.version or not export['completed']
            or export['input_manifest_sha256'] != identity(cache / 'source-manifest.json')['sha256']
            or export['code_manifest_sha256'] not in (hashlib.sha256(code_raw).hexdigest(), hashlib.sha256(old_code).hexdigest())):
        raise ValueError('The selected original HUD export identity differs')
    for row in inputs['inputs']:
        if identity(cache / row['output'])['sha256'] != row['decoded_sha256']:
            raise ValueError('The original HUD bundle changed')
    for row in proof['managed_inputs']:
        if identity(ROOT / row['path']) != row:
            # The code manifest alone permits the verified reversible relocation.
            if (ROOT / row['path']) != source.prepared_path / 'code-manifest.json' or row['sha256'] != hashlib.sha256(old_code).hexdigest():
                raise ValueError('The original HUD managed descriptor changed')
    native_path = ROOT / panel['output']
    for path, expected in ((native_path, panel['output_sha256']),
                           (ROOT / panel['nativeSource'], panel['native_sha256']),
                           (ROOT / (panel['nativeSource'] + '.meta'), panel['nativeMeta_sha256'])):
        if identity(path)['sha256'] != expected:
            raise ValueError('The original current FightMainPanel recovery changed')
    data = json.loads(native_path.read_bytes())
    documents = data['documents']

    def game_path(file_id):
        game = documents[str(file_id)]['GameObject']
        transform = next(iter(documents[str(game['m_Component'][0]['component']['fileID'])].values()))
        parent = transform['m_Father']['fileID']
        prefix = game_path(next(iter(documents[str(parent)].values()))['m_GameObject']['fileID']) if parent else ''
        return prefix + '/' + game['m_Name']

    registrations = []
    for script in data['scripts']:
        if script['type'] != 'StoryNodeRegister':
            continue
        fields = documents[str(script['nativeFileID'])]['MonoBehaviour']
        if len(fields['StoryNodeKeys']) != len(fields['StoryNodes']):
            raise ValueError('Recover the complete original story registration arrays')
        registrations.append(dict(owner=game_path(fields['m_GameObject']['fileID']),
                                  enabled=bool(fields['m_Enabled']), keys=fields['StoryNodeKeys'],
                                  paths=[game_path(row['fileID']) for row in fields['StoryNodes']]))
    if not registrations or 'FightMainPanel.StartBtn' not in [key for row in registrations for key in row['keys']]:
        raise ValueError('The original FightMainPanel start button is unbound')
    code = source.prepared_path / 'official-code/client-source'
    code_inputs = source.verify_code_files([code / 'StoryNodeRegister.cs', code / 'FightMainPanel.cs'])
    raw = (json.dumps(dict(manifest=source.version, registrations=registrations), ensure_ascii=False, indent=2)+'\n').encode()
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, source=identity(PROOF),
                   native=identity(native_path), code_inputs=code_inputs, generator=identity(Path(__file__).resolve()),
                   binding=identity(BINDING), output=dict(path=OUTPUT.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(raw).hexdigest()))
    receipt_raw = (json.dumps(receipt, ensure_ascii=False, indent=2)+'\n').encode()
    if write:
        OUTPUT.write_bytes(raw)
        RECEIPT.write_bytes(receipt_raw)
    elif OUTPUT.read_bytes() != raw or RECEIPT.read_bytes() != receipt_raw:
        raise ValueError('Battle HUD story node bindings differ from the current source')
    print('Current battle HUD story registrations verified:', sum(len(row['keys']) for row in registrations))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    prepare(parser.parse_args().write)
