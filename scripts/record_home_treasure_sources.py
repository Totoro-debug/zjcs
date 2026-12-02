"""Pin real-home state bindings for the original treasure source pipeline."""
import argparse
import hashlib
import json
from official_source import ROOT,OfficialSource
from prepare_treasure_item_sources import write_output
from prepare_pet_item_detail_native import enum_names

RECEIPT=ROOT/'assets/reference/home-treasure-source-runtime-source-manifest.json'


def build():
    source=OfficialSource();function=source.prepared_path/'official-code/common-source/Common/FunctionType.cs'
    if enum_names(function).get(58)!='Arena':raise ValueError('Review original arena function identity')
    inputs=source.verify_code_files([function])
    for name in ('assets/reference/treasure-item-sources-source-manifest.json','assets/reference/treasure-source-rules-source-manifest.json',
        'assets/reference/treasure-item-source-bindings-source-manifest.json','assets/reference/home-rules-current-source-manifest.json',
        'assets/reference/home-experience-environment-source-manifest.json','assets/reference/home-experience-growth-source-manifest.json',
        'unity/Assets/Game/Runtime/Offline/HomeUI/OfflineCurrentHomeFurniture.cs',
        'unity/Assets/Game/Runtime/Offline/HomeUI/OfflineHomeFunctionLimits.cs',
        'scripts/record_home_treasure_sources.py','scripts/fixtures/home_treasure_source_runtime_validation.cs',
        'scripts/fixtures/treasure_gacha_condition_reference.cs',
        'scripts/fixtures/treasure_detail_native_validation.cs','scripts/test_treasure_detail_native.ps1',
        'scripts/test_treasure_slot_levels.ps1','docs/character/inventory.md'):
        inputs[name]=hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
    outputs={}
    for name in ('HomeFeatureRuntime.TreasureSources.cs','HomeFeatureRuntime.TreasureSources.cs.meta','Zjcs.Presentation.Home.asmdef'):
        relative='unity/Assets/Game/Runtime/Presentation/Home/'+name
        outputs[relative]=hashlib.sha256((ROOT/relative).read_bytes()).hexdigest()
    for name in ('OfficialTreasureGachaCatalog.cs','OfflineTreasureGachaPoolConditions.cs','OfflineTreasureGachaPoolConditions.cs.meta','OfflineTreasureSlotService.Levels.cs'):
        relative='unity/Assets/Game/Runtime/Offline/Progression/'+name
        outputs[relative]=hashlib.sha256((ROOT/relative).read_bytes()).hexdigest()
    return (json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,
        local_predicate_reference=dict(git_blob='ffbb7e0c0602dc10248db03a03951ccdaae9b1b4',scope='Unchanged pre-extraction local pool methods; explicit local rank-day policy, not a replacement official server implementation.'),
        scope='Read-only real-home state owner for treasure item sources. Native whole-workbench composition and destination execution remain separate.',
        adaptations=['Read the current committed profile, the shared furniture ledger and actual goddess-region activations; source reads never reload or write the save.',
            'Use the current original function-limit service for Arena and the shared original personal-season mapper. A supplied local-season controller takes priority; OfflineArenaSession currently has no such controller.',
            'Read current source pool/condition records independently of historical gacha data. Both use the extracted existing local pool predicate after proving its extra map gate redundant; reject unsupported conditions and unbound merge-activity boosts.',
            'Keep the original slot-update precondition at the offline boundary when manual world rank trails personal rank; query snapshots do not advance world rank or change saved blessing history.',
            'Keep the current original chest setting, whole/fragment pairs, selected navigation records and condition closure in the source catalog. Forward navigation requests and captured messages to required enclosing-scene callbacks.']),ensure_ascii=False,indent=2)+'\n').encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');args=p.parse_args();raw=build()
    if args.check:
        if not RECEIPT.is_file() or RECEIPT.read_bytes()!=raw:raise ValueError('Real-home treasure source receipt differs')
    else:write_output(RECEIPT,raw)
    print('HOME_TREASURE_SOURCE_RUNTIME_VERIFIED')
