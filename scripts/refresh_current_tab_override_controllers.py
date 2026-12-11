"""Refresh installed tab overrides against actual current base-controller motions."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

from current_native_apk import CurrentNativeApk
from home_bottom_bar_animator_binding import verify_controller
from inventory_resource_source_versions import records
from official_source import OfficialSource, ROOT
from prepare_current_partner_native import documents, identity, pointer
from refresh_current_battle_bgm_assets import sha, encode
from replace_current_native_images import serialization_format

RECEIPT = 'assets/reference/current-tab-override-controllers-source-manifest.json'
BASES = ('unity/Assets/Official/Combat/BattleReport/Animation/UI/',
         'unity/Assets/Official/Dungeons/Animation/UI/',
         'unity/Assets/Official/ProfessionUI/Native/Animation/UI/')
TARGETS = tuple(base + 'Public/' + name + '.overrideController' for base, name in (
    (BASES[0], 'TabBottomBarCellController'), (BASES[0], 'TabBottomBarCellController 3'),
    (BASES[1], 'TabBottomBarCellController'), (BASES[1], 'TabBottomBarCellController 15'),
    (BASES[2], 'TabBottomBarCellController')))
PROVIDERS = ('assets/reference/current-recovered-flat-ui-controllers-source-manifest.json',
    'assets/reference/current-native-animation-assets-source-manifest.json',
    'assets/reference/current-existing-tab-motion-clips-source-manifest.json',
    'assets/reference/battle-hud/current-report-tab-animations-source-manifest.json',
    'assets/reference/dungeon-ui/current-884-ui-motion-clips-source-manifest.json')


def refresh(work, selection_path):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, providers, history, replacements, outputs = {}, {}, {}, {}, []

    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    selection = json.loads(read(selection_path.relative_to(ROOT).as_posix()))
    assert selection['manifest'] == source.version
    selected = {r['path']: r for r in selection['remaining']}
    for name in PROVIDERS:
        document = json.loads(read(name))
        assert document['manifest'] == source.version and document['apk_sha256'] == source.apk_sha256
        for row in document['outputs']:
            if row.get('source'):
                providers.setdefault(row['path'], []).append(dict(row, receipt=name))

    def verified(path):
        payload, meta = read(path), read(path + '.meta')
        choices = [r for r in providers.get(path, []) if r['sha256'] in {sha(payload), sha(payload.replace(b'\r\n', b'\n'))}
                   and r['meta_sha256'] == sha(meta)]
        assert choices, ('No current dependency projection', path)
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
        return payload, meta, guid, choices[0]

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        objects = list(apk.objects('defaultpackage_assets_animation_ui_public.bundle'))
        for path in TARGETS:
            raw, meta = read(path), read(path + '.meta')
            assert selected[path]['sha256'] == sha(raw)
            historical = []
            for h in selected[path]['historical']:
                name = h['receipt']
                if name in dirty:
                    continue
                if name not in history:
                    value = read(name)
                    assert sha(value) == selection['receipts'][name]
                    history[name] = json.loads(value)
                if any(p == path and digest in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
                       for p, digest, _, _, _ in records(history[name])):
                    historical.append(h)
            assert historical, ('Installed historical projection changed', path)
            docs = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
            oid, = docs
            before = docs[oid]['AnimatorOverrideController']
            native, = [o for o in objects if o.type.name == 'AnimatorOverrideController' and o.read().m_Name == before['m_Name']]
            fields = native.read_typetree(check_read=True)
            assert fields['m_Name'] == before['m_Name'] and before['m_ObjectHideFlags'] == 0
            assert all(before[k] == dict(fileID=0) for k in ('m_CorrespondingSourceObject', 'm_PrefabInstance', 'm_PrefabAsset'))
            base = next(b for b in BASES if path.startswith(b))
            controller_path = base + 'ToggleAnimatorController.controller'
            payload, controller_meta, controller_guid, controller_proof = verified(controller_path)
            assert before['m_Controller'] == dict(fileID=9100000, guid=controller_guid, type=2)
            controller = pointer(fields['m_Controller'], native)
            assert apk.provenance(controller) == controller_proof['source']
            assert sha(controller.get_raw_data()) == controller_proof['object_sha256']
            controller_docs = documents(payload.decode('utf-8-sig').replace('\r\n', '\n'))
            controller_id, = [i for i, d in controller_docs.items() if 'AnimatorController' in d]
            binding = SimpleNamespace(recovery=SimpleNamespace(fields=lambda o: o.read_typetree(check_read=True)), objects={})
            verify_controller(binding, controller, controller_docs, controller_id)
            motions = {}
            for guid, clip in binding.objects.items():
                motion, = [r for r in controller_proof['motion_bindings'] if r['current_pointer']['guid'] == guid]
                _, _, actual_guid, proof = verified(motion['path'])
                assert actual_guid == guid and apk.provenance(clip) == proof['source']
                assert sha(clip.get_raw_data()) == proof.get('object_sha256', proof.get('original_sha256'))
                motions[identity(clip)] = dict(pointer=motion['current_pointer'], proof=proof)
            expected = deepcopy(docs)
            target = expected[oid]['AnimatorOverrideController']
            assert len(before['m_Clips']) == len(fields['m_Clips'])
            mapping, dependencies = {}, []
            for old, new, installed in zip(before['m_Clips'], fields['m_Clips'], target['m_Clips']):
                original, override = pointer(new['m_OriginalClip'], native), pointer(new['m_OverrideClip'], native)
                current_motion = motions[identity(original)]
                guid = old['m_OverrideClip']['guid']
                candidates = []
                for candidate, proofs in providers.items():
                    if not candidate.startswith(base + 'Public/') or not candidate.endswith('.anim'):
                        continue
                    for proof in proofs:
                        if proof['source'] == apk.provenance(override) and sha(override.get_raw_data()) == proof.get('object_sha256', proof.get('original_sha256')):
                            clip_raw, clip_meta, clip_guid, checked = verified(candidate)
                            if clip_guid == guid:
                                candidates.append((candidate, checked))
                candidate, proof = candidates[0]
                assert len(candidates) == 1
                assert old['m_OverrideClip']['fileID'] == 7400000 and old['m_OverrideClip']['type'] == 2
                installed['m_OriginalClip'] = current_motion['pointer']
                mapping[old['m_OriginalClip']['guid']] = current_motion['pointer']
                dependencies.append(dict(original_motion=current_motion, override_projection=proof))
            pattern = rb'm_OriginalClip: \{fileID: -?\d+, guid: ([a-f0-9]{32}), type: \d+\}'
            def replace(match):
                p = mapping[match[1].decode()]
                return ('m_OriginalClip: {fileID: ' + str(p['fileID']) + ', guid: ' + p['guid'] + ', type: ' + str(p['type']) + '}').encode()
            updated = re.sub(pattern, replace, raw)
            assert documents(updated.decode('utf-8-sig').replace('\r\n', '\n')) == expected
            assert serialization_format(raw) == serialization_format(updated)
            replacements[path] = updated
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(updated), meta_sha256=sha(meta),
                source=apk.provenance(native), object_sha256=sha(native.get_raw_data()),
                historical_receipts=historical, base_controller=controller_proof, clip_bindings=dependencies,
                original_motion_remap=mapping, format_change=False))
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    for path, payload in replacements.items():
        backup = work / 'preimages' / path
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes((ROOT / path).read_bytes())
        assert sha(backup.read_bytes()) == inputs[path]
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        generator_sha256=sha(Path(__file__).read_bytes()), outputs=outputs,
        operation='Replace only the five existing tab override controller projections from complete current native override objects. Preserve official override order and actual current override clips; bind original motion keys to the exact AnimationClip objects referenced by each current base controller. Earlier base-controller migration reused shared current clips, so old duplicate clip GUID keys no longer address those motions. Retain serialized schema, local IDs, override asset GUIDs, metadata and loading paths. No unused conversion or same-format runtime validation.')
    for path, payload in replacements.items():
        (ROOT / path).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Replaced five existing tab override controllers with current base-motion keys.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--selection', required=True, type=Path)
    args = parser.parse_args()
    refresh(args.work.resolve(), args.selection.resolve())
