"""Migrate the selected client's batch response order; local scheduling is user-approved."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import OfficialSource, ROOT
from prepare_pet_score_chest_preview import original_method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/TreasureCultivation'
RECEIPT=ROOT/'assets/reference/treasure-batch-source-manifest.json'
TEMPLATE=ROOT/'scripts/templates/treasure_cultivation/TreasureBatchServices.cs'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    source=OfficialSource();code=source.prepared_path/'official-code/common-source'
    archive_path=source.prepared_path/'client-decompilation-manifest.json'
    archive=json.loads(archive_path.read_bytes());assert archive['manifest']==source.version
    expected={row['path']:row['sha256'] for project in archive['projects'] for row in project['files']}
    paths=[code/'PlayerServiceProxyImpl.cs',code/'Common/TreasureOperationType.cs',code/'Common/ItemType.cs']
    for path in paths:assert digest(path)==expected[path.relative_to(ROOT).as_posix()],path
    assert 'Treasure = 305,' in paths[2].read_text('utf-8-sig')
    callback=paths[0].read_text('utf-8-sig');methods=[]
    for name,response,argument in (
        ('OperPlayerTreasureFastActivateCallback','PlayerTreasureFastActiveResponse','List<int> TreasureList'),
        ('OperPlayerTreasureFastPromotionCallback','PlayerTreasureFastPromotionResponse','List<(int, int)> TreasureList')):
        body=original_method(callback,'protected override void '+name+'(')
        start=body.index('List<(PlayerItemDataWrap, int)> list')
        body=body[start:body.rfind('}')]
        body=body.replace('PlayerItemDataWrap','TreasureItem').replace('MeManager.MainPlayer.','player.').replace('rep.TreasureList','TreasureList')
        method='ApplyActivation' if 'Activate' in name else 'ApplyPromotion'
        methods.append('public static void '+method+'(ITreasureBatchResponsePlayer player, '+argument+')\n{\n'+body+'}\n')
    outputs={DEST/'OfficialTreasureBatchResponses.cs':('using System.Collections.Generic;\nnamespace Zjcs.Official.TreasureCultivation\n{\npublic static class OfficialTreasureBatchResponses\n{\n'+'\n'.join(methods)+'}\n}\n').encode(),
        DEST/TEMPLATE.name:TEMPLATE.read_bytes(),
        DEST/'TreasureOperationType.cs':('namespace Zjcs.Official.TreasureCultivation\n{\n'+original_method(paths[1].read_text('utf-8-sig'),'public enum TreasureOperationType')+'\n}\n').encode()}
    for path in list(outputs):
        outputs[Path(str(path)+'.meta')]=('fileFormatVersion: 2\nguid: '+hashlib.md5(('zjcs:treasure-batch:'+path.name).encode()).hexdigest()+'\nMonoImporter:\n  externalObjects: {}\n').encode()
    inputs={p.relative_to(ROOT).as_posix():digest(p) for p in paths+[TEMPLATE,Path(__file__),archive_path,
        ROOT/'scripts/fixtures/treasure_batch_validation.cs',ROOT/'scripts/test_treasure_batch.ps1',ROOT/'scripts/prepare_treasure_rules.py']}
    dependencies={}
    for name in ('treasure-panel-data','treasure-cultivation-checks'):
        receipt=ROOT/'assets/reference'/f'{name}-source-manifest.json'
        data=json.loads(receipt.read_bytes())
        for path,expected_hash in data['outputs'].items():assert digest(ROOT/path)==expected_hash,path
        dependencies[receipt.relative_to(ROOT).as_posix()]=digest(receipt)
    runtime=ROOT/'unity/Assets/Game/Runtime/Offline/Progression'
    bindings={p.relative_to(ROOT).as_posix():digest(p) for p in (
        runtime/'OfflineTreasureService.Batch.cs',runtime/'OfflineTreasureService.Batch.cs.meta',runtime/'OfflineTreasureService.Transactions.cs')}
    record=dict(manifest=source.version,inputs=inputs,dependencies=dependencies,runtime_bindings=bindings,
        outputs={p.relative_to(ROOT).as_posix():hashlib.sha256(raw).hexdigest() for p,raw in outputs.items()},
        adaptations=['Debit and grant the whole batch in one existing role transaction before delivering the original successful response.',
            'Original batch response bodies keep silent state changes, refresh order, tuple increment semantics and final list operation.',
            'User-approved local scheduler: current element in original item-table order; skip insufficient; no common fragments or material auto-merge; repeat promotion to ordinary maximum, excluding awakening.'])
    outputs[RECEIPT]=(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
    return outputs


def prepare(check=False):
    outputs=build();prior=json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    for path,raw in outputs.items():
        if path.exists() and path.read_bytes()==raw:continue
        if check:raise ValueError('Batch source differs: '+str(path))
        if path!=RECEIPT and path.exists() and digest(path)!=prior.get('outputs',{}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve concurrent batch edit: '+str(path))
    if not check:
        for path,raw in outputs.items():path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    print('Verified original treasure batch response bodies and local bindings',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true')
    prepare(parser.parse_args().check)
