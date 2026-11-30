"""Stage the exact current global color configuration consumed by native item icons."""
import argparse
import hashlib
import json
from pathlib import Path
from official_manifest import read_asset_manifest
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_route_resources import open_current_recovery


def stage(work):
    work=work_directory(work)
    folder=work/'current-npc-selection-colors'
    folder.mkdir(exist_ok=True)
    recovery,_=open_current_recovery(work)
    apk=recovery.apk
    try:
        manifest=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive))
        row,=[row for row in manifest if row['path'].endswith('/GlobalColors.asset')]
        obj=apk.asset(row['bundle'],row['path'])
        fields=recovery.fields(obj)
        target=folder/'colors.json'
        consumed={key:fields[key] for key in ('Green','White','TextColorConfig')}
        target.write_bytes((json.dumps(dict(manifest=apk.version,colors=consumed),ensure_ascii=False,indent=2)+'\n').encode())
        proof=dict(manifest=apk.version,apk_sha256=apk.source.apk_sha256,generator=identity(Path(__file__).resolve()),
            asset=row,source=apk.provenance(obj),object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
            output=identity(target),scope='Complete current native global color fields staged for the selected item-icon service; import and rendered binding remain pending.')
        (folder/'source-manifest.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
        print('Staged exact current native item-icon color fields.')
    finally:
        apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve())
