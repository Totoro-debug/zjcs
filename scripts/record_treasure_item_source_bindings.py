"""Record the native source-row projection of the selected original client handlers."""
import argparse
import hashlib
import json
from pathlib import Path
from official_source import ROOT,OfficialSource
from prepare_pet_item_detail_native import enum_names
from prepare_treasure_item_sources import write_output

RECEIPT=ROOT/'assets/reference/treasure-item-source-bindings-source-manifest.json'


def build():
    source=OfficialSource();code=source.prepared_path/'official-code'
    names=('PreciousChestGacha','ElementChestGacha','WorldExploreTreasure','ArenaSeasonLimitedTreasure','Navigate')
    consumed=[code/('client-source/ClientItemSource'+name+'Handler.cs') for name in names]
    consumed += [code/relative for relative in ('client-source/ItemSourceItem.cs','client-source/NavigateUtils.cs',
        'common-source/Common/ENavigateType.cs','common-source/Common/ItemSourceDataWrap.cs',
        'common-source/Common/JsonUtils.cs','common-source/Common/TreasureGachaInfoParser.cs')]
    identities=enum_names(code/'common-source/Common/ENavigateType.cs')
    for value,name in {0:'None',1:'Exception',3:'NavigateKey',13:'ChestGachaPanel',103:'MapRegion'}.items():
        if identities.get(value)!=name:raise ValueError('Original navigation identities changed')
    inputs=source.verify_code_files(consumed)
    for relative in ('scripts/record_treasure_item_source_bindings.py','scripts/prepare_treasure_source_ui_reference.py',
        'scripts/fixtures/treasure_source_ui_reference_ports.cs','scripts/fixtures/treasure_source_ui_validation.cs',
        'scripts/test_treasure_item_source_bindings.ps1','docs/character/inventory.md'):
        inputs[relative]=hashlib.sha256((ROOT/relative).read_bytes()).hexdigest()
    outputs={}
    for name in ('OfflineTreasureItemSourceBindings.cs','OfflineTreasureItemSourceBindings.cs.meta','Zjcs.Offline.TreasureUI.asmdef'):
        relative='unity/Assets/Game/Runtime/Offline/TreasureUI/'+name
        outputs[relative]=hashlib.sha256((ROOT/relative).read_bytes()).hexdigest()
    return (json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,
        scope='Native row data, client descriptions, captured limit feedback and original navigation requests. The scene must bind live state and execute actual destinations before the feature is complete.',
        adaptations=['Reuse the original common source limit handlers and season cache.',
            'Project the five selected client handlers into existing ItemDetailSource callbacks; preserve sort iteration, condition-before-membership evaluation, piece conversion, element, region, key checks and operator identity.',
            'Agent lookups are resolved by the verified immutable source catalog. Unsupported source types reject instead of inventing fallback routes.',
            'Native item-source rows receive translated region/season arguments; navigation reads live pools on click, while limit feedback retains the original initialization snapshot.']),ensure_ascii=False,indent=2)+'\n').encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');args=p.parse_args();raw=build()
    if args.check:
        if not RECEIPT.is_file() or RECEIPT.read_bytes()!=raw:raise ValueError('Native item-source binding receipt differs')
    else:write_output(RECEIPT,raw)
    print('TREASURE_ITEM_SOURCE_BINDINGS_VERIFIED')
