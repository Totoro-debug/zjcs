"""Pin confirmed cumulative task synchronization and its actual transaction boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
from official_source import ROOT, OfficialSource

RECEIPT=ROOT/'assets/reference/treasure-task-progress-source-manifest.json'


def build():
    source=OfficialSource();code=source.prepared_path/'official-code'
    inputs=source.verify_code_files([code/name for name in (
        'common-source/Common/Player.cs','common-source/Common/BlackboardDataWrap.cs',
        'common-source/Common/BlackboardDataKeyGetItem.cs','common-source/Common/BlackboardDataKeyCostItem.cs',
        'common-source/Common/TreasureInfo.cs','common-source/MsgPlayerTreasureHitcoutUpdate.cs',
        'client-source/TreasureDummyPropProvider.cs')])
    for path in (Path(__file__),ROOT/'assets/reference/treasure-task-queries-source-manifest.json',
        ROOT/'scripts/fixtures/treasure_task_counters_validation.cs',ROOT/'scripts/test_treasure_tasks.ps1'):
        inputs[path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    logic={}
    for name in ('OfflineCumulativeCounters','OfflineTreasureTaskProgress','OfflineCharacterPropertyProgress',
        'OfflineInventoryOperations','OfflineMainlineProgressSession','OfflineFruitTreeService'):
        path=ROOT/'unity/Assets/Game/Runtime/Offline/Progression'/(name+'.cs')
        # Shared files may have unrelated CRLF-only work; record executable text independently of checkout EOL.
        logic[path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
    return (json.dumps(dict(manifest=source.version,inputs=inputs,runtime_lf_sha256=logic,
        offline_policy='Confirmed full-history producer records: synchronize on acquisition and in each successful cloned save transaction; save failures and request replays cannot duplicate progress.',
        producers=['Existing full fruit-tree TotalCollected is queried directly, including historical saves.',
            'Shared inventory grants and costs record original category/ParamsKey identities. Explicit source APIs preserve source-filtered queries; no event-ID or net-balance inference.'],
        remaining='Other producers, direct inventory mutations, formal workbench owner and rendered task updates still require integration and gameplay verification.'),ensure_ascii=False,indent=2)+'\n').encode('utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args();raw=build()
    if args.check:
        if RECEIPT.read_bytes()!=raw:raise ValueError('Treasure task transaction provenance differs')
    else:RECEIPT.write_bytes(raw)
    print('TREASURE_TASK_PROGRESS_SOURCE_VERIFIED')
