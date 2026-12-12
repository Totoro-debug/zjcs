"""Record current protocol and shared local-wardrobe projection provenance."""
from official_source import current_version
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta

def record():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/common-source/Common'
    inputs=source.verify_code_files([code/(name+'.cs') for name in ('Player','PlayerAppearanceDataWrap','AppearanceData','SkinData','SkinDyeData','SkinType','DyeType','EquipPos','HonorType','Hsv')])
    folder=ROOT/'unity/Assets/Game/Runtime/Offline/World/MainlinePlayerState';p=folder/'MainlineSharedAppearanceProjection.cs';meta(p)
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in (p,Path(str(p)+'.meta'),folder/'MainlineSharedPlayerProjection.cs',folder/'Zjcs.Offline.World.MainlinePlayerState.asmdef')}
    for rel in ('scripts/record_current_shared_player_appearance.py','scripts/prepare_current_shared_player_appearance_validation.py','scripts/fixtures/shared_player_appearance_checks.cs','unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionAppearanceBindings.cs'):
        inputs[rel]=sha((ROOT/rel).read_bytes())
    p=ROOT/'assets/reference/official-map/current-shared-player-appearance-source-manifest.json'
    p.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,scope='Detached shared-player creation restores the existing local wardrobe projection into the original Common AppearanceData protocol, including base/worn skins, equipment skins, append items, dyes/HSV, title, wear times and appearance level. Original wrapper/dictionary identities remain intact; no live event, new transaction timestamp or unsupported save field is fabricated. Native appearance resources and complete character presentation remain separate integration requirements.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':record()
