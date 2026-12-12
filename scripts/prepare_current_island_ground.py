"""Recover the selected original island ground with shared native prefab and Spine bindings."""
from official_source import current_version
import argparse
import json
from pathlib import Path

from official_apk import ROOT
from official_manifest import read_asset_manifest
from home_native_assets import install_staged_assets, verify_staged_asset_references
from native_spine_assets import NativeSpineBinding
from home_native_prefab import load_controller
from prepare_mainline_map15_native_ground import GroundBinding, GroundSource, sha
from official_map_codec import entities, ground
from official_tables import Constructors
from npc_travel_language import language
from prepare_current_partner_native import documents

DEST = ROOT / 'unity/Assets/Official/World/Map/10/NativeGroundCurrent'
RECEIPT = ROOT / 'assets/reference/official-map/current-island-ground-source-manifest.json'


def owned(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    return work


class IslandGroundBinding(GroundBinding, NativeSpineBinding):
    def load(self, source_guid):
        if source_guid not in self.redirects:
            obj = self.objects.get(source_guid)
            if obj is not None and obj.type.name == 'AnimatorController':
                result = load_controller(self, source_guid, obj)
                self.script_guids.add(result['guid'])
                return result
        return super().load(source_guid)

    def register_scripts(self):
        NativeSpineBinding.register_scripts(self)
        name = 'Spine.Unity.SkeletonAnimation'
        sdk = self.scripts[name], self.script_sources[name]
        GroundBinding.register_scripts(self)
        self.scripts[name], self.script_sources[name] = sdk
        from prepare_partner_card_native import script_id
        self.class_ids[script_id('Spine.Unity', 'SkeletonAnimation')] = sdk[0]
        self.script_guids.add(sdk[0]['guid'])

    def native_path(self, source_guid, obj):
        return NativeSpineBinding.native_path(self, source_guid, obj)

    def skeleton(self, source_guid, obj):
        # Keep the actual SDK skeleton and complete binary/atlas payloads.
        return NativeSpineBinding.load(self, source_guid)


def label_data(binder):
    apk = binder.recovery.apk
    code = apk.source.prepared_path / 'official-code'
    constructors = Constructors(code)
    sources = {}

    def raw(bundle, suffix):
        obj = apk.asset(bundle, suffix)
        payload = obj.read().m_Script.encode('utf8', 'surrogateescape')
        sources[suffix] = dict(source=apk.provenance(obj), payload_sha256=sha(payload))
        return payload

    regions = [row for row in constructors.table(raw('config_luban_map', '/map_region.g.bytes'), 'TbMapRegionInfo')
        if row['ClassId'] == 10]
    settings = constructors.table(raw('config_luban', '/game_settings.g.bytes'), 'TbGameSettings')
    settings = settings[0] if isinstance(settings, list) else settings
    nav = ground(raw('config_ec_maprootentitylite', '/10.g.bytes'))
    placement = entities(raw('config_mapinfowrap', '/mapinfowrap_10.g.bytes'))
    if len(regions) != 5 or {row['Region'] for row in regions} != set(range(5)) or nav['id'] != 10:
        raise ValueError('Review the current original island region identities')
    definition_path = 'unity/Assets/Official/World/Map/10/map10.json'
    definition_raw = (ROOT / definition_path).read_bytes()
    definition = json.loads(definition_raw)
    runtime_regions = [json.loads(row['Json']) for row in definition['Configs'] if row['TableName'] == 'TbMapRegionInfo']
    if sorted(runtime_regions, key=lambda row: row['Region']) != sorted(json.loads(json.dumps(regions)), key=lambda row: row['Region']):
        raise ValueError('Migrate changed island region rules before mounting the current labels')
    binder.inputs[definition_path] = sha(definition_raw)
    shared_path = 'unity/Assets/Official/World/Map/14/Resources/Map14/Native/region-label-data.json'
    shared_proof = 'assets/reference/official-map/current-mainline-region-label-data-source-manifest.json'
    receipt = json.loads((ROOT / shared_proof).read_bytes())
    shared_raw = (ROOT / shared_path).read_bytes()
    if receipt['manifest'] != apk.version or receipt['outputs'][shared_path] != sha(shared_raw):
        raise ValueError('Reverify the current common rank/color label inputs')
    shared = json.loads(shared_raw)
    if shared['suppressUnlockRank'] != settings['SuppressUnlockRank']:
        raise ValueError('Original shared label settings differ')
    for relative in (shared_path, shared_proof):
        binder.inputs[relative] = sha((ROOT / relative).read_bytes())
    for row in regions:
        row['RecommendCombatRatingIndex'] = settings['RecommendCombatRatingIndex']
        row['HasCombatRatingLevelValues'] = row['CombatRatingLevelValues'] is not None
        if row['LimitServerRank'] or row['ReleaseTimeId']:
            raise ValueError('Bind the original timed-region clock for changed island region requirements')
    keys = {f'region_10_{region}' for region in range(5)}

    def visit(value):
        if isinstance(value, dict):
            if value.get('myKey'): keys.add(value['myKey'])
            for child in value.values(): visit(child)
        elif isinstance(value, list):
            for child in value: visit(child)

    for _, _, value in binder.queue:
        visit(value)
    texts, language_sources = language(keys, apk.source)
    if set(texts) != keys:
        raise ValueError('Resolve original island label keys: ' + repr(keys - texts.keys()))
    areas = {area: row['Region'] for row in regions for area in row['Areas'] or []}
    data = dict(manifest=apk.version, mapClassId=10, width=nav['size'][0], height=nav['size'][1], origin=nav['origin'],
        regions=regions, regionGrid=[areas.get(cell[0], -1) for row in nav['cells'] for cell in row],
        maxProgress=[placement['progress'].get(region, placement['progress'].get(str(region), 0)) for region in range(5)],
        texts=[dict(key=key, value=texts[key]) for key in sorted(texts)],
        **{key: shared[key] for key in ('suppressUnlockRank', 'subRankToRank', 'combatRatingColors')})
    paths = []
    for name in constructors.sources:
        if constructors.sources[name]:
            paths.append(next(path for folder in ('common-source/Common', 'common-source/Common.LubanGen')
                if (path := code / folder / (name + '.cs')).is_file()))
    binder.inputs.update(apk.source.verify_code_files(sorted(set(paths))))
    target = Path('Resources/Map10/Native/region-label-data.json')
    binder.queue.append((target, binder.native_guid('island-region-label-data'),
        (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()))
    return dict(sources=sources, language_inputs=language_sources, regions=len(regions),
        runtime_region_rules=dict(path=definition_path, complete_rows_identical=True))


def shared_environment(binder):
    source = binder.recovery.apk.asset('defaultpackage_assets_scriptableconfig_modules_mapenv.bundle', '/MapEnvData.asset')
    current = binder.recovery.fields(source)
    relative = 'unity/Assets/Game/Resources/Map13/Native/map-env-data.asset'
    raw = (ROOT / relative).read_bytes()
    installed = next(iter(documents(raw.decode('utf8')).values()))['MonoBehaviour']
    names = ('DisappearDelayTime', 'DisappearTime', 'FadeTime')
    if any(current[name] != installed[name] for name in names):
        raise ValueError('Migrate changed original shared environment parameters')
    binder.inputs[relative] = sha(raw)
    original = binder.recovery.apk.source.prepared_path / 'official-code/client-source/MapEnvData.cs'
    binder.inputs.update(binder.recovery.apk.source.verify_code_files([original]))
    return dict(source=binder.recovery.apk.provenance(source), object_sha256=sha(source.get_raw_data()),
        shared=relative, fields={name: current[name] for name in names})


def prepare(work):
    work = owned(work)
    source = GroundSource(10, 'Assets/Prefabs/Map/Map_10/MapGround_10.prefab',
        'defaultpackage_assets_prefabs_map_map_10.bundle')
    binder = IslandGroundBinding(work, source, allow_checkpoint=True)
    try:
        apk = binder.recovery.apk
        if apk.version != current_version():
            raise ValueError('Use the selected current island source')
        row, = [row for row in read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
            if row['path'] == source.prefab_address]
        if row['bundle'] != source.bundle:
            raise ValueError('Review the original island ground bundle')
        binder.destination = work / 'island-ground-assets'
        binder.receipt_path = work / 'island-ground-generation.json'
        previous = work / RECEIPT.name
        if not binder.receipt_path.exists() and previous.is_file():
            generated = json.loads(previous.read_bytes())
            generated['outputs'] = {(binder.destination / relative).relative_to(ROOT).as_posix(): digest
                for relative, digest in generated['staged_outputs'].items()}
            binder.receipt_path.write_text(json.dumps(generated, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        binder.add_texture_cache(binder.cache)
        binder.inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
        binder.inputs['scripts/native_spine_assets.py'] = sha((ROOT / 'scripts/native_spine_assets.py').read_bytes())
        binder.inputs['scripts/home_native_prefab.py'] = sha((ROOT / 'scripts/home_native_prefab.py').read_bytes())
        pointer, record = binder.bind_prefab(source, Path('Resources/Map10/Native/current-ground.prefab'))
        labels = label_data(binder)
        environment = shared_environment(binder)
        binder.write_outputs(record, pointer, region_data=labels, environment_data=environment)
        proof = json.loads(binder.receipt_path.read_bytes())
        proof['staged_outputs'] = {(ROOT / relative).relative_to(binder.destination).as_posix(): digest
            for relative, digest in proof.pop('outputs').items() if (ROOT / relative).is_relative_to(binder.destination)}
        proof['references'] = verify_staged_asset_references(binder.destination, proof['staged_outputs'], binder.script_sources)
        proof['selection'] = row
        proof['operation'] = 'Complete current original ground hierarchy, fields and dependencies; actual native Spine SDK and original binary/atlas animations. Runtime mounting remains separate.'
        (work / RECEIPT.name).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    finally:
        binder.recovery.apk.close()


def install(work):
    work = owned(work)
    proof = json.loads((work / RECEIPT.name).read_bytes())
    if proof['manifest'] != current_version():
        raise ValueError('Use the selected original island source')
    for relative, digest in {**proof['input_receipts'], **proof['tools']}.items():
        if sha((ROOT / relative).read_bytes()) != digest:
            raise ValueError('Island ground input changed: ' + relative)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.is_file() else {}
    staged = proof.pop('staged_outputs')
    expected = {(DEST / relative).relative_to(ROOT).as_posix(): digest
        for relative, digest in staged.items() if not relative.endswith('.meta')}
    unchanged = (set(expected) == {path for path in previous if not path.endswith('.meta')}
        and all((ROOT / path).is_file() and sha((ROOT / path).read_bytes()) == digest for path, digest in previous.items())
        and all(previous[path] == digest and previous[path + '.meta'] == staged[Path(path).relative_to(DEST.relative_to(ROOT)).as_posix() + '.meta']
            for path, digest in expected.items()))
    proof['outputs'] = previous if unchanged else install_staged_assets(work, work / 'island-ground-assets', staged,
        DEST, 'current-island-ground', previous_outputs=previous)
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else prepare)(args.workspace)
