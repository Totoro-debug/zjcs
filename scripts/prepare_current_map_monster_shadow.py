"""Recover the original monster shadow referenced by the current world monster view."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_current_island_npc_views import IslandNpcViewBinding
from home_native_assets import write_staged_assets, verify_staged_asset_references, install_staged_assets

RECEIPT = ROOT / 'assets/reference/official-map/current-map-monster-shadow-source-manifest.json'
DEST = ROOT / 'unity/Assets/Official/World/Shared/MonsterShadowCurrent'
RESOURCE = 'World/Monsters/MonsterShadow'


def sha(raw): return hashlib.sha256(raw).hexdigest()
def encoded(value): return json.dumps(value, ensure_ascii=False, indent=2) + '\n'


def workspace(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    return work


def prepare(work):
    work = workspace(work)
    recovery = PartnerNativeRecovery(bundle='defaultpackage_assets_prefabs_appearance_monster_0template.bundle', export_name='native-export')
    try:
        apk = recovery.apk
        if apk.version != current_version(): raise ValueError('Pinned current source required')
        rows = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        row, = [row for row in rows if row['path'] == 'Assets/Prefabs/Appearance/Monster/0template/MonsterShadow.prefab']
        native = recovery.native / row['path'].removeprefix('Assets/')
        consumer = recovery.native / 'Prefabs/EcEntity/MapWorld/WorldMonster/5001.prefab'
        reference = re.search(r'^  ShadowPrefab: \{fileID: (-?\d+), guid: ([a-f0-9]{32}), type: \d+\}', consumer.read_text('utf8'), re.M)
        assert reference and reference[2] == re.search(r'^guid: ([a-f0-9]{32})$', Path(str(native) + '.meta').read_text('utf8'), re.M)[1]
        binding = IslandNpcViewBinding(work, recovery=recovery, allow_checkpoint=True)
        selected = binding.bind_prefab(row); binding.resolve_all()
        index, = [index for index, (_, token, _) in enumerate(binding.queue) if token == selected['pointer']['guid']]
        _, token, data = binding.queue[index]
        binding.queue[index] = Path('Resources') / (RESOURCE + '.prefab'), token, data
        remap = {token: hashlib.md5(('zjcs:current-world-monster-shadow:' + current_version() + ':' + token).encode()).hexdigest()
            for _, token, _ in binding.queue}
        def rewrite(value):
            if isinstance(value, dict): return {key: remap.get(item, item) if key == 'guid' and isinstance(item, str) else rewrite(item) for key, item in value.items()}
            if isinstance(value, list): return [rewrite(item) for item in value]
            return value
        binding.queue = [(path, remap[token], rewrite(data)) for path, token, data in binding.queue]
        outputs = write_staged_assets(binding.queue, work / 'map-monster-shadow-assets')
        refs = verify_staged_asset_references(work / 'map-monster-shadow-assets', outputs, binding.script_sources)
        for path in (Path(__file__), consumer, Path(str(native) + '.meta'),
                *(ROOT / 'scripts' / name for name in ('native_spine_assets.py', 'prepare_current_island_npc_views.py', 'home_native_assets.py', 'home_native_prefab.py'))):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        proof = dict(manifest=apk.version, inputs=binding.inputs, native_scripts=binding.script_sources,
            selection=rewrite(selected), resource=RESOURCE, bindings=rewrite(binding.proof), recovery=recovery.proof,
            consumer=dict(path=consumer.relative_to(ROOT).as_posix(), shadow_native_guid=reference[2]),
            references=refs, staged_outputs=outputs,
            scope='Original shadow prefab, serialized follower, sprite, material and texture selected by the current monster loader reference.')
        (work / RECEIPT.name).write_text(encoded(proof), 'utf8', newline='\n')
        print('Staged current original monster shadow:', len(outputs), 'files', flush=True)
    finally: recovery.apk.close()


def verify(proof):
    assert proof['manifest'] == OfficialSource().version == current_version()
    for path, digest in proof['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in proof['native_scripts'].values():
        path = ROOT / row['path']
        assert sha(path.read_bytes()) == row['sha256'] and sha(Path(str(path) + '.meta').read_bytes()) == row['meta_sha256'], path


def install(work):
    work = workspace(work); proof = json.loads((work / RECEIPT.name).read_bytes()); verify(proof)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    proof['outputs'] = install_staged_assets(work, work / 'map-monster-shadow-assets', proof.pop('staged_outputs'), DEST,
        'current-map-monster-shadow', previous_outputs=previous)
    RECEIPT.write_text(encoded(proof), 'utf8', newline='\n')


def check():
    proof = json.loads(RECEIPT.read_bytes()); verify(proof)
    for path, digest in proof['outputs'].items(): assert sha((ROOT / path).read_bytes()) == digest, path
    print('Current original monster shadow verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--workspace', type=Path); parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    if args.workspace: (install if args.install else prepare)(args.workspace)
    elif args.install: parser.error('--install requires --workspace')
    else: check()
