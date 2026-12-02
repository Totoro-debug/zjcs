"""Replace existing partner-detail packets only when their complete data schemas match."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import uuid

from bind_current_monster_skeleton_packets import unpack
from bind_current_partner_detail_packets import bind
from official_apk import ROOT
from refresh_current_battle_bgm_assets import encode, sha


RECEIPT = 'assets/reference/current-partner-detail-updated-packets-source-manifest.json'
SELECTION = 'assets/reference/current-partner-detail-split-skeleton-packets-source-manifest.json'


def spine_schema(value):
    # Spine names identify data, while timeline and attachment field names
    # identify the serialized schema. Preserve the latter in the comparison.
    dynamic = {('animations',), ('events',), ('skins', '[]', 'attachments'),
        ('skins', '[]', 'attachments', '*')}
    for field in ('bones', 'slots', 'ik', 'transform', 'paths', 'physics', 'attachments', 'deform'):
        dynamic.add(('animations', '*', field))
    for field in ('attachments', 'deform'):
        dynamic.add(('animations', '*', field, '*'))
        dynamic.add(('animations', '*', field, '*', '*'))
    result = set()

    def walk(item, path=()):
        kind = ('dict' if isinstance(item, dict) else 'list' if isinstance(item, list)
            else 'bool' if isinstance(item, bool) else 'number' if isinstance(item, (int, float))
            else 'null' if item is None else type(item).__name__)
        result.add(('/'.join(path), kind))
        if isinstance(item, dict):
            if path == ('skins', '[]', 'attachments', '*', '*'):
                result.add(('/'.join(path) + '/attachmentType', item.get('type', 'region')))
            for key, child in item.items():
                walk(child, path + ('*' if path in dynamic else key,))
        elif isinstance(item, list):
            for child in item:
                walk(child, path + ('[]',))

    walk(value)
    return result


def packet_bytes(previous, skeleton, regions):
    version, length = struct.unpack_from('<II', previous, 8)
    assert previous[:8] == b'ZJCSPNUI' and version == 1
    header = previous[:24 + length]
    blocks = []
    for item in (skeleton, regions):
        raw = json.dumps(item, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
        compressed = gzip.compress(raw, mtime=0)
        blocks.append(struct.pack('<I', len(raw)) + hashlib.sha256(raw).digest()
            + struct.pack('<I', len(compressed)) + compressed)
    return header + b''.join(blocks)


def replace(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    selected_raw = (ROOT / SELECTION).read_bytes()
    selection = json.loads(selected_raw)
    selected = {r['actor'] for r in selection['pending']}
    wanted = {r['path'] for r in selection['pending']}
    plans, pending, visited = [], [], set()

    def observe(row):
        path = row['path']
        assert path in wanted and path not in visited
        visited.add(path)
        before_skeleton, before_regions = row['blocks']
        skeleton, regions = row['skeleton'], row['regions']
        before_schema, after_schema = spine_schema(before_skeleton), spine_schema(skeleton)
        before_atlas, after_atlas = spine_schema(before_regions), spine_schema(regions)
        before_version = before_skeleton['skeleton']['spine']
        after_version = skeleton['skeleton']['spine']
        page_names = {r['page'] for r in regions}
        bindings = {p['Name'] for p in row['wrapper']['pages']}
        reason = None
        if before_version != after_version:
            reason = 'Spine serialization version changed; validate the new format'
        elif before_schema != after_schema or before_atlas != after_atlas:
            reason = 'Spine fields or attachment types changed; validate the new format'
        elif page_names != bindings:
            reason = 'Resolve current atlas page bindings before replacing the packet'
        elif row['wrapper']['defaultMix'] != row['skeleton_data']['fields']['defaultMix']:
            reason = 'Synchronize the current default-mix binding before replacement'
        proof = dict(path=path, actor=row['actor_index'], npc_id=row['npc_id'],
            previous_sha256=sha(row['raw']), meta_sha256=sha(row['meta']), spine_version=after_version,
            skeleton_data=row['skeleton_data'], skeleton=row['skeleton_source'], atlas=row['atlas_source'],
            split_animations=row['split_animations'], wrapper_path=row['wrapper_path'],
            added_schema=sorted(after_schema - before_schema), removed_schema=sorted(before_schema - after_schema),
            missing_pages=sorted(page_names - bindings))
        if reason:
            pending.append(dict(proof, reason=reason))
            return
        payload = packet_bytes(row['raw'], skeleton, regions)
        manifest, npc_id, scale, decoded = unpack(payload, b'ZJCSPNUI')
        assert manifest == row['consumer_manifest'] and npc_id == row['npc_id'] and scale == row['scale']
        assert decoded == [skeleton, regions]
        assert before_schema == after_schema and before_atlas == after_atlas
        plans.append(dict(proof, sha256=sha(payload), payload=payload,
            format='Same version-1 packet header, Spine version, complete JSON field/type schemas, attachment types and existing atlas page bindings; retain GUID and consumer compatibility label'))

    basis_path = work / ('partner-detail-updated-basis-' + uuid.uuid4().hex + '.json')
    basis = bind(work, split_animations=True, actor_selection=selected, packet_observer=observe,
        receipt_override=basis_path.relative_to(ROOT).as_posix())
    assert visited == wanted and plans
    inputs = dict(basis['inputs'])
    inputs[SELECTION] = sha(selected_raw)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    for path in ('scripts/replace_current_partner_detail_packets.py',
            'unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeSkeletonData.PartnerUi.cs'):
        assert path not in dirty
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in plans:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for row in plans:
        (ROOT / row['path']).write_bytes(row.pop('payload'))
    result = dict(format=1, manifest=basis['manifest'], apk_sha256=basis['apk_sha256'], inputs=inputs,
        outputs=plans, pending=pending, sources=basis['sources'], schemas=basis['schemas'],
        validation_required=False,
        operation='Replace only existing selected partner-detail packets from complete actual current skeleton/atlas inputs and already-used split animations. Require equal packet and Spine versions, full data field/type schemas and attachment types, existing atlas-page bindings and default mix. Preserve header identity, scale, consumer compatibility label, GUID and metadata. Changed formats and unresolved bindings remain pending. Same-format replacement: no runtime validation and no conversion of new unused animation assets. Current input provenance is recorded separately from the retained consumer label.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Updated existing partner-detail packets:', len(plans), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    replace(parser.parse_args().work.resolve())
