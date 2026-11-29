"""Recover the fixed source's complete shared confirmation dialog."""
import argparse
from pathlib import Path
from official_apk import Apk
from official_manifest import read_asset_manifest
from recover_current_dungeon_result_window import recover


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);args=parser.parse_args()
    apk=Apk.current()
    try:
        table=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive))
        entry,=[row for row in table if row['path'].lower()=='assets/prefabs/ui/confirmdialog/confirmdialog.prefab']
    finally:apk.close()
    recover(args.work.resolve(),roots=(('ConfirmDialog',entry['bundle'],'Prefabs/UI/ConfirmDialog/ConfirmDialog.prefab'),),folder_name='current-shared-confirm-native')
