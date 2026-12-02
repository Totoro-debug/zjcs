"""Recover current partner packets using the original NPC-prefixed split selection."""
import argparse
import json
from pathlib import Path
import subprocess
import uuid

from bind_current_monster_skeleton_packets import unpack
from bind_current_partner_detail_packets import bind
from official_apk import ROOT
from refresh_current_battle_bgm_assets import encode, sha
from replace_current_partner_detail_packets import packet_bytes, spine_schema


PRIOR = 'assets/reference/current-partner-detail-updated-packets-source-manifest.json'
RECEIPT = 'assets/reference/current-partner-detail-selected-packets-source-manifest.json'
BASELINE = '1b46481a9d877a15a3758e6402767ed64ef7690a'


def refresh(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    prior_raw = (ROOT / PRIOR).read_bytes()
    prior = json.loads(prior_raw)
    selected = prior['outputs'] + prior['pending']
    actors = {r['actor'] for r in selected}
    wanted = {r['path'] for r in selected}
    baselines, snapshots = {}, []
    for row in prior['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        raw = subprocess.check_output(['git', 'show', BASELINE + ':' + row['path']])
        assert sha(raw) == row['previous_sha256']
        baselines[row['path']] = raw
        snapshots.append(dict(path=row['path'], revision=BASELINE, sha256=sha(raw)))
    outputs, pending, payloads, visited = [], [], {}, set()

    def observe(row):
        path = row['path']
        assert path in wanted and path not in visited
        visited.add(path)
        current = row['current_raw']
        _, _, _, before = unpack(current, b'ZJCSPNUI')
        after = [row['skeleton'], row['regions']]
        old_s, new_s = spine_schema(before[0]), spine_schema(after[0])
        old_a, new_a = spine_schema(before[1]), spine_schema(after[1])
        if before == after:
            payload = current
        elif row['blocks'] == after:
            payload = row['raw']
        else:
            payload = packet_bytes(current, *after)
        manifest, npc_id, scale, decoded = unpack(payload, b'ZJCSPNUI')
        assert manifest == row['consumer_manifest'] and npc_id == row['npc_id'] and scale == row['scale']
        assert decoded == after
        proof = dict(path=path, actor=row['actor_index'], npc_id=npc_id,
            previous_sha256=sha(current), sha256=sha(payload), meta_sha256=sha(row['meta']),
            skeleton_data=row['skeleton_data'], skeleton=row['skeleton_source'], atlas=row['atlas_source'],
            split_animations=row['split_animations'], wrapper_path=row['wrapper_path'],
            actor_selection=row['actor'], consumer_manifest=manifest,
            added_schema=sorted(new_s - old_s), removed_schema=sorted(old_s - new_s),
            missing_master_pages=sorted({r['page'] for r in after[1]} - {p['Name'] for p in row['wrapper']['pages']}))
        same_format = (old_s == new_s and old_a == new_a
            and before[0]['skeleton']['spine'] == after[0]['skeleton']['spine'])
        if before != after and not same_format:
            target = work / 'partner-detail-corrected-staged' / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            pending.append(dict(proof, staged=target.relative_to(ROOT).as_posix(), validation_required=True))
        else:
            assert not proof['missing_master_pages']
            outputs.append(dict(proof, validation_required=False,
                format='Complete actual current base data plus only original selected NPC-prefixed split entries; unchanged contents or equal complete serialized schemas'))
            payloads[path] = payload

    basis_path = work / ('partner-detail-corrected-selection-basis-' + uuid.uuid4().hex + '.json')
    basis = bind(work, split_animations=True, actor_selection=actors, packet_observer=observe,
        receipt_override=basis_path.relative_to(ROOT).as_posix(), packet_baselines=baselines)
    assert visited == wanted
    inputs = dict(basis['inputs'])
    inputs[PRIOR] = sha(prior_raw)
    for path in ('scripts/refresh_current_partner_detail_selected_packets.py',
            'scripts/replace_current_partner_detail_packets.py', 'scripts/prepare_partner_detail_actor_data.py'):
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs + pending:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for row in outputs:
        (ROOT / row['path']).write_bytes(payloads[row['path']])
    result = dict(format=1, manifest=basis['manifest'], apk_sha256=basis['apk_sha256'],
        inputs=inputs, historical_packet_snapshots=snapshots, outputs=outputs, pending=pending,
        sources=basis['sources'], schemas=basis['schemas'],
        operation='Follow the original recovery selection exactly: merge only already-used NPC-prefixed split names for the original NPC selection. A shared split table can contain same-named base animations belonging to another rig; these never replace the individual current base skeleton animations. Compare and retain full current packet contents, or replace complete same-schema bytes. Correct the previously installed packet when required; stage genuinely changed layouts for actual runtime/visual validation. Preserve header identity, consumer labels, GUIDs and metadata. Newly unused split assets and atlas textures are not converted.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Current selected packets:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs),
        'genuine changed layouts pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work.resolve())
