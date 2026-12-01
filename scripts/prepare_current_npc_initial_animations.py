"""Extract current native NPC initial-animation overrides and pin the shared runtime."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT
from prepare_current_partner_native import PartnerNativeRecovery

RUNTIME = ROOT / 'unity/Assets/Game/Runtime/Offline/PartnersUI/OfflinePartnerNpcInitialAnimations.cs'
CONFIGURATION = ROOT / 'unity/Assets/Game/Runtime/Offline/PartnersUI/OfflinePartnerDetailConfiguration.cs'
DATA = ROOT / 'unity/Assets/Game/Resources/Partners/npc-initial-animations.json'
RECEIPT = ROOT / 'assets/reference/current-npc-initial-animations-source-manifest.json'
BUNDLE = 'defaultpackage_assets_scriptableconfig_modules_npc.bundle'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    recovery = PartnerNativeRecovery(bundle=BUNDLE)
    obj, = [pointer.deref() for name, pointer in recovery.apk.container(BUNDLE)
        if name.casefold().endswith('/npcmodeloverrideinitanimconfig.asset')]
    fields = recovery.fields(obj)
    if fields['m_Name'] != 'NpcModelOverrideInitAnimConfig':
        raise ValueError('Original NPC animation configuration changed type')
    rows = fields['mNpcInitAnimDict']['mSerializeBuffer']
    ids = [row['Key'] for row in rows]
    if len(set(ids)) != len(ids): raise ValueError('Review duplicate original NPC animation overrides')
    payload = dict(manifest=recovery.apk.version,
        overrides=[dict(npcId=row['Key'], animation=row['Value']) for row in rows])
    source = recovery.apk.source
    code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([code / name for name in (
        'NpcModelOverrideInitAnimConfig.cs', 'NpcUtils.cs', 'AppearanceSystem.Runtime/AppearanceUtils.cs')])
    fallback = (code / 'AppearanceSystem.Runtime/AppearanceUtils.cs').read_text('utf-8-sig')
    if 'return $"npc_{npcId}/idle_01";' not in fallback:
        raise ValueError('Review the original default NPC animation name')
    for path in (Path(__file__), ROOT / 'scripts/prepare_current_partner_native.py', ROOT / 'scripts/official_source.py'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    outputs = {DATA: (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode('utf8')}
    # Preserve the existing partner-data projection and replace only the shared
    # starting-name query with the current original NpcUtils override branch.
    configuration = CONFIGURATION.read_bytes()
    old = b'return $"npc_{npcId}/idle_01";'
    new = b'return OfflinePartnerNpcInitialAnimations.LoadDefault().GetStartingAnimName(npcId);'
    if configuration.count(old) == 1:
        configuration = configuration.replace(old, new)
    elif configuration.count(new) != 1:
        raise ValueError('Review the shared partner initial-animation query before replacement')
    outputs[CONFIGURATION] = configuration
    for path in (DATA, RUNTIME):
        relative = path.relative_to(ROOT).as_posix()
        outputs[Path(str(path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' +
            hashlib.md5(('zjcs:current-npc-initial-animations:' + relative).encode()).hexdigest() + '\n').encode('utf8')
    output_hashes = {path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in outputs.items()}
    output_hashes[RUNTIME.relative_to(ROOT).as_posix()] = sha(RUNTIME.read_bytes())
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        source=recovery.apk.provenance(obj), original_object_sha256=sha(obj.get_raw_data()),
        original_fields=fields, outputs=output_hashes,
        scope='Original NPC initial-animation override configuration, default naming and proxy/graphic checks. '
              'The shared native actor plays the original named animation. Model/window binding and visual acceptance remain required.')
    return outputs, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    if args.check:
        for path, raw in outputs.items():
            if path.read_bytes() != raw: raise ValueError('NPC initial animation output changed: ' + str(path))
        if RECEIPT.read_bytes() != receipt: raise ValueError('NPC initial animation provenance changed')
    else:
        for path, raw in outputs.items(): path.write_bytes(raw)
        RECEIPT.write_bytes(receipt)
    print('CURRENT_NPC_INITIAL_ANIMATIONS_VERIFIED')
