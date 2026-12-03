"""Stage current portrait geometry validation in an owned imported Unity cache."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from validation_workspace import require_temporary_unity_project, validation_directory, validation_root

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--project', required=True, type=Path)
    project = require_temporary_unity_project(parser.parse_args().project)
    work = validation_directory()
    if work == validation_root() or not (work/'.zjcs-validation.json').is_file():
        raise ValueError('Use an owned ZJCS_VALIDATION_DIR session before staging portrait data')
    for relative in (
        'Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeSkeletonData.PartnerPortrait.cs',
        'Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeSkeletonData.PartnerPortrait.cs.meta',
        'Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeIdleTransform.cs',
        'Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeIdleIk.cs',
        'Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeBonePose.cs',
        'Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeSkeletonData.cs',
        'Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeAnimationChannels.cs',
        'Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeDeformAnimation.cs',
        'Assets/Game/Runtime/Offline/PartnersUI/PartnerNativePortraitPose.cs',
        'Assets/Game/Runtime/Offline/PartnersUI/PartnerNativePortraitPose.cs.meta',
        'Assets/Game/Runtime/Offline/PartnersUI/PartnerNativePortraitIk.cs',
        'Assets/Game/Runtime/Offline/PartnersUI/PartnerNativePortraitIk.cs.meta',
        'Assets/Game/Runtime/Offline/PartnersUI/OfficialPartnerPortraitAsset.cs',
        'Assets/Game/Runtime/Offline/PartnersUI/OfficialPartnerPortraitAsset.cs.meta',
    ):
        target = project/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT/'unity'/relative, target)
    editor = project/'Assets/PartnerCurrentValidation/Editor'
    if not (editor/'PartnerCurrentValidation.asmdef').is_file():
        raise ValueError('Reuse the owned current partner validation cache')
    shutil.copy2(ROOT/'scripts/fixtures/partner_native_portraits_validation.cs',editor/'PartnerNativePortraitsValidation.cs')
    if (project/'Assets/PartnerCurrentValidation/Portrait/SkeletonGraphicDefault.mat').is_file():
        shutil.copy2(ROOT/'scripts/fixtures/partner_portrait_graphics_validation.cs',editor/'PartnerPortraitGraphicsValidation.cs')
    receipt=ROOT/'assets/reference/current-partner-portrait-resources-source-manifest.json'
    proof=json.loads(receipt.read_bytes())
    if proof['manifest']!=json.loads((ROOT/'official-source.json').read_bytes())['active']:
        raise ValueError('Portrait verification must use the installed current source')
    for row in proof['outputs']+proof['runtime_adapters']:
        relative=row.get('path',row.get('installed_path'))
        expected=row.get('sha256',row.get('installed_sha256'))
        for name,digest in ((relative,expected),(relative+'.meta',row['meta_sha256'])):
            raw=(ROOT/name).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('Installed portrait changed: '+name)
            target=project/Path(name).relative_to('unity')
            target.parent.mkdir(parents=True,exist_ok=True)
            if not target.is_file() or target.read_bytes()!=raw:target.write_bytes(raw)
    for portrait in proof['portraits']:
        target=work/'native-portraits'/str(portrait['npc_id'])/'portrait.bytes'
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/portrait['package']).read_bytes())
    print('Prepared original portrait packages/native geometry validation in',project)


if __name__ == '__main__':
    main()
