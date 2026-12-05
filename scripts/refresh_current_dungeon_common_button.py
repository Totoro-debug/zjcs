"""Recover the installed legacy common-button graph and its actual current Normal clip."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

from current_native_apk import CurrentNativeApk
from home_bottom_bar_animator_binding import verify_controller
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents, identity, pointer
from bind_current_materials import pointers
from refresh_current_remaining_ui_controllers import PROVIDERS
from refresh_current_home_tip_source_objects import sha, encode
from replace_current_native_images import serialization_format

BASE = 'unity/Assets/Official/Dungeons/884/Animation/UI/Common/'
CONTROLLER = BASE + 'Btn_Base_Click_0.controller'
NORMAL = BASE + 'Normal_0.anim'
CANONICAL = 'unity/Assets/Official/Home/UI/CartWindows/Animation/UI/Common/Normal.anim'
RECEIPT = 'assets/reference/dungeon-ui/current-legacy-common-button-source-manifest.json'


def refresh(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, providers, payloads, outputs = {}, [], {}, []

    def read(path):
        assert path not in dirty, ('Concurrent common-button input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    for name in PROVIDERS:
        receipt = json.loads(read(name))
        assert receipt['manifest'] == source.version and receipt['apk_sha256'] == source.apk_sha256
        for index, row in enumerate(receipt['outputs']):
            if not row['path'].endswith('.anim'):
                continue
            for origin in row.get('native_inputs', [row]):
                native = origin.get('source', {})
                digest = origin.get('object_sha256', origin.get('original_sha256'))
                if native.get('bundle') and native.get('path_id') and digest:
                    providers.append(dict(row=row, source=native, object_sha256=digest, receipt=name, pointer='/outputs/' + str(index)))
    controller_before, controller_meta = read(CONTROLLER), read(CONTROLLER + '.meta')
    normal_before, normal_meta = read(NORMAL), read(NORMAL + '.meta')
    normal_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', normal_meta)[1].decode()
    docs = documents(controller_before.decode().replace('\r\n', '\n'))
    baseline = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        matches = []
        for obj in apk.objects('defaultpackage_assets_animation_ui_common.bundle'):
            if obj.type.name != 'AnimatorController':
                continue
            binding = SimpleNamespace(recovery=SimpleNamespace(fields=lambda value: value.read_typetree(check_read=True)), objects={})
            try:
                subassets = verify_controller(binding, obj, docs, 9100000)
                matches.append((obj, binding, subassets))
            except (ValueError, AssertionError, KeyError):
                continue
        assert len(matches) == 1, 'Recover a unique complete current button graph'
        controller, binding, subassets = matches[0]
        assert normal_guid in binding.objects and binding.objects[normal_guid].read().m_Name == 'Normal'
        current_normal = binding.objects[normal_guid]
        converted, = [p for p in providers if p['row']['path'] == CANONICAL
                      and p['source']['bundle'] == apk.provenance(current_normal)['bundle']
                      and str(p['source']['path_id']) == str(current_normal.path_id)
                      and p['object_sha256'] == sha(current_normal.get_raw_data())]
        current_payload = read(CANONICAL)
        assert sha(current_payload) == converted['row']['sha256']
        assert sha(read(CANONICAL + '.meta')) == converted['row']['meta_sha256']
        assert serialization_format(normal_before) == serialization_format(current_payload), 'Changed clip format needs validation'
        clip = documents(current_payload.decode().replace('\r\n', '\n'))
        assert list(clip) == [7400000] and clip[7400000]['AnimationClip']['m_Name'] == 'Normal'
        assert not list(pointers(current_normal.read_typetree(check_read=True))), 'Additional animation dependency needs binding'
        normal_payload = current_payload.replace(b'\r\n', b'\n')
        if b'\r\n' in normal_before:
            normal_payload = normal_payload.replace(b'\n', b'\r\n')
        payloads[NORMAL] = normal_payload
        aliases, dependencies = {}, []
        for old_guid, obj in binding.objects.items():
            origin, digest = apk.provenance(obj), sha(obj.get_raw_data())
            if old_guid == normal_guid:
                aliases[old_guid] = dict(fileID=7400000, guid=normal_guid, type=2)
                dependencies.append(dict(path=NORMAL, sha256=sha(normal_payload), source=origin, object_sha256=digest,
                                         current_conversion=converted))
                continue
            choices = []
            for provider in providers:
                candidate, native = provider['row'], provider['source']
                if (native['bundle'], str(native['path_id']), provider['object_sha256']) != (origin['bundle'], str(obj.path_id), digest):
                    continue
                path = candidate['path']
                if path in dirty or path + '.meta' in dirty:
                    continue
                raw, meta = read(path), read(path + '.meta')
                if sha(raw) != candidate['sha256'] or sha(meta) != candidate.get('meta_sha256'):
                    continue
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                if guid != old_guid and '/CartWindows/Animation/UI/Common/' not in path:
                    continue
                parsed = documents(raw.decode().replace('\r\n', '\n'))
                if list(parsed) != [7400000] or parsed[7400000]['AnimationClip']['m_Name'] != obj.read().m_Name:
                    continue
                choices.append((guid != old_guid, path, guid, provider))
            assert choices, ('Bind an already installed current button clip', obj.read().m_Name)
            _, path, guid, provider = min(choices, key=lambda value: value[:2])
            aliases[old_guid] = dict(fileID=7400000, guid=guid, type=2)
            dependencies.append(dict(path=path, sha256=provider['row']['sha256'], source=origin, object_sha256=digest,
                                     receipt=provider['receipt'], pointer=provider['pointer']))
        referenced = {identity(pointer(p, controller)) for p in pointers(controller.read_typetree(check_read=True))}
        assert referenced == {identity(obj) for obj in binding.objects.values()}
        expected = deepcopy(docs)
        for document in expected.values():
            if 'AnimatorState' in document and document['AnimatorState'].get('m_Motion', {}).get('guid'):
                state = document['AnimatorState']
                state['m_Motion'] = aliases[state['m_Motion']['guid']]

        def replace(match):
            ptr = aliases[match[1].decode()]
            return ('m_Motion: {fileID: ' + str(ptr['fileID']) + ', guid: ' + ptr['guid'] + ', type: 2}').encode()

        updated = re.sub(rb'm_Motion: \{fileID: -?\d+, guid: ([a-f0-9]{32}), type: \d+\}', replace, controller_before)
        assert documents(updated.decode().replace('\r\n', '\n')) == expected
        assert serialization_format(controller_before) == serialization_format(updated)
        payloads[CONTROLLER] = updated
        outputs.append(dict(path=CONTROLLER, previous_sha256=sha(controller_before), sha256=sha(updated), meta_sha256=sha(controller_meta),
                            source=apk.provenance(controller), object_sha256=sha(controller.get_raw_data()), format_change=False,
                            native_subassets=subassets, motion_bindings=dependencies, historical=dict(git_commit=baseline, sha256=sha(controller_before))))
        outputs.append(dict(path=NORMAL, previous_sha256=sha(normal_before), sha256=sha(normal_payload), meta_sha256=sha(normal_meta),
                            source=apk.provenance(current_normal), object_sha256=sha(current_normal.get_raw_data()), format_change=False,
                            current_conversion=converted, historical=dict(git_commit=baseline, sha256=sha(normal_before))))
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/home_bottom_bar_animator_binding.py',
                 'scripts/prepare_current_partner_native.py', 'scripts/bind_current_materials.py',
                 'scripts/refresh_current_remaining_ui_controllers.py', 'scripts/replace_current_native_images.py'):
        read(path)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    for path in payloads:
        inputs.pop(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
                 operation='Recover the exact installed button controller against the complete current native graph, including all ordered states/transitions/conditions and actual motion identities. Replace the existing Normal clip with the complete already authenticated current conversion and bind all other motions to existing current clips. Keep controller/clip serialized formats, object IDs, GUIDs and importers; same-format direct replacement without runtime validation or unused resource conversion.')
    (work / 'common-button-plan.json').write_bytes(encode(proof))
    for path, payload in payloads.items():
        (ROOT / path).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current common button and actual Normal clip; same formats', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    refresh(args.work.resolve())
