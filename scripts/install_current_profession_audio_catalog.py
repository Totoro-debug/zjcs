"""Rebuild the existing profession event directory from current audio bindings."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

import yaml

from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_weapon_prefabs import schemas
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper


TARGET = 'unity/Assets/Official/ProfessionAudio/ProfessionAudio.asset'
RECEIPT = 'assets/reference/profession-ui/current-audio-catalog-source-manifest.json'
AUDIO = 'assets/reference/current-standalone-ui-audio-source-manifest.json'
SCRIPT = 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionAudioCatalog.cs'


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert not (ROOT / TARGET).exists() and not (ROOT / (TARGET + '.meta')).exists() and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    row, = [r for r in removal['removal'] if r['path'] == TARGET and r['kind'] == 'obsolete_payload']
    old = historical(removal['head'], TARGET)
    if sha(old) != row['sha256']:
        old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    assert sha(old) == row['sha256']
    docs = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
    local_id, = docs
    value = deepcopy(docs[local_id]['MonoBehaviour'])
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    script, script_meta = read(SCRIPT), read(SCRIPT + '.meta')
    assert b'class OfflineProfessionAudioCatalog : ScriptableObject' in script
    assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', script_meta)[1].decode() == value['m_Script']['guid']
    audio = json.loads(read(AUDIO))
    assert audio['manifest'] == source.version and audio['apk_sha256'] == source.apk_sha256
    events = [r for module in audio['modules'] for r in module['bindings']
              if r['output'].startswith('unity/Assets/Official/ProfessionAudio/')]
    assert len(events) == len(value['Events']) == 5
    outputs = {r['path']: r['sha256'] for r in audio['outputs']}
    bindings = []
    for entry in value['Events']:
        event, = [r for r in events if r['event_id'] == entry['EventId']]
        path = event['output']
        raw, meta = read(path), read(path + '.meta')
        assert sha(raw) == outputs[path] == event['playback']['sha256']
        assert outputs[path + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
        token = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
        assert entry['Clip'] == dict(fileID=8300000, guid=token, type=3)
        bindings.append(dict(event_id=event['event_id'], path=path, sha256=sha(raw), meta_sha256=sha(meta),
            current_event=event, current_package=audio['packages'][event['package']]))
    payload = clean_yaml((f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
        yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode())
    assert schemas(old) == schemas(payload)
    meta = clean_yaml(historical(removal['head'], TARGET + '.meta'))
    staged = {TARGET: payload, TARGET + '.meta': meta, RECEIPT: encode(dict(
        manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], bindings=bindings,
        outputs=[dict(path=TARGET, sha256=sha(payload), meta_sha256=sha(meta),
            format='Same five-event AudioClip directory layout; direct replacement')],
        operation='Rebuild only the existing profession audio event directory from authenticated current native event/media bindings and their already-installed PCM clips; preserve event order, AudioClip GUIDs and serialized layout'))}
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs,
        outputs={p: sha(raw) for p, raw in staged.items()})))
    print('Staged current profession event directory:', len(bindings))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve())
    else:
        install(args.work.resolve())
