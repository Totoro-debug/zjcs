"""Stage existing partner-detail packets with changed layouts for isolated validation."""
import argparse
import json
from pathlib import Path
import uuid

from bind_current_monster_skeleton_packets import unpack
from bind_current_partner_detail_packets import bind
from official_apk import ROOT
from refresh_current_battle_bgm_assets import encode, sha
from replace_current_partner_detail_packets import packet_bytes, spine_schema


SELECTION = 'assets/reference/current-partner-detail-selected-packets-source-manifest.json'


def stage(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    previous = (ROOT / SELECTION).read_bytes()
    selection = json.loads(previous)
    wanted = {r['path']: r for r in selection['pending']}
    actors = {r['actor'] for r in wanted.values()}
    outputs = []

    def observe(row):
        path = row['path']
        prior = wanted[path]
        assert sha(row['raw']) == prior['previous_sha256'] and sha(row['meta']) == prior['meta_sha256']
        old_skeleton, old_regions = row['blocks']
        skeleton, regions = row['skeleton'], row['regions']
        before, after = spine_schema(old_skeleton), spine_schema(skeleton)
        assert before != after or spine_schema(old_regions) != spine_schema(regions)
        payload = packet_bytes(row['raw'], skeleton, regions)
        manifest, npc_id, scale, decoded = unpack(payload, b'ZJCSPNUI')
        assert manifest == row['consumer_manifest'] and npc_id == row['npc_id'] and scale == row['scale']
        assert decoded == [skeleton, regions]
        target = work / 'partner-detail-changed-staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        outputs.append(dict(path=path, previous_sha256=sha(row['raw']), sha256=sha(payload),
            meta_sha256=sha(row['meta']), staged=target.relative_to(ROOT).as_posix(),
            actor_index=row['actor_index'], actor=row['actor'], wrapper_path=row['wrapper_path'],
            wrapper_sha256=sha((ROOT / row['wrapper_path']).read_bytes()),
            npc_id=npc_id, consumer_manifest=manifest,
            spine_version=skeleton['skeleton']['spine'],
            added_schema=sorted(after - before), removed_schema=sorted(before - after),
            atlas_schema_changed=spine_schema(old_regions) != spine_schema(regions),
            additional_master_atlas_pages=sorted({r['page'] for r in regions} - {p['Name'] for p in row['wrapper']['pages']}),
            skeleton_data=row['skeleton_data'], skeleton=row['skeleton_source'], atlas=row['atlas_source'],
            split_animations=row['split_animations']))

    basis_path = work / ('partner-detail-format-change-basis-' + uuid.uuid4().hex + '.json')
    basis = bind(work, split_animations=True, actor_selection=actors, packet_observer=observe,
        receipt_override=basis_path.relative_to(ROOT).as_posix())
    assert {r['path'] for r in outputs} == set(wanted)
    inputs = dict(basis['inputs'])
    inputs[SELECTION] = sha(previous)
    for path in ('scripts/stage_current_partner_detail_format_changes.py',
            'scripts/replace_current_partner_detail_packets.py'):
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((ROOT / row['staged']).read_bytes()) == row['sha256']
    result = dict(format=1, manifest=basis['manifest'], apk_sha256=basis['apk_sha256'],
        inputs=inputs, outputs=outputs, sources=basis['sources'], schemas=basis['schemas'],
        validation_required=True, installed=False,
        operation='Stage only existing packets with changed Spine layouts. Reconstruct full current base skeleton and atlas data plus the existing used split animations. Keep all original master-file data, recording additional atlas pages without converting new unused textures. Validate the affected existing actor selections and actual page dependencies before installing. Preserve packet header identity, consumer label, scale, GUID and metadata; staged bytes do not certify runtime compatibility.')
    (work / 'current-partner-detail-format-change-plan.json').write_bytes(encode(result))
    print('Staged changed-format partner-detail packets:', len(outputs), 'not installed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work.resolve())
