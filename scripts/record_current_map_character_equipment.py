"""Record the current original MyEquipAgent body and explicit equipment boundary."""
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha

OUT=ROOT/'assets/reference/official-map/current-map-character-equipment-source-manifest.json'
def main():
    source=OfficialSource()
    if source.version!='911_156995': raise ValueError('Pinned current source required')
    original=source.prepared_path/'official-code/client-source/MyEquipAgent.cs'
    inputs=source.verify_code_files([original])
    own=[
        'scripts/record_current_map_character_equipment.py',
        'scripts/prepare_current_island_player_prefab.py',
        'unity/Assets/Game/Runtime/Official/MapCharacterEquipment/MapCharacterEquipmentBindings.cs',
        'unity/Assets/Game/Runtime/Official/MapCharacterEquipment/MapCharacterEquipmentParts.cs',
        'unity/Assets/Game/Runtime/Official/MapCharacterEquipment/MyEquipAgent.cs',
        'unity/Assets/Game/Runtime/Official/MapCharacterEquipment/Zjcs.Official.MapCharacterEquipment.asmdef',
    ]
    inputs.update({p:sha((ROOT/p).read_bytes()) for p in own})
    folder=ROOT/'unity/Assets/Game/Runtime/Official/MapCharacterEquipment'
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in [Path(str(folder)+'.meta'),*folder.iterdir()] if p.is_file()}
    OUT.write_text(json.dumps(dict(manifest=source.version,original=inputs.pop(original.relative_to(ROOT).as_posix()),inputs=inputs,outputs=outputs,
        scope='Complete original MyEquipAgent equipment view-part selection, parser CanEquip branch, weapon sprites, prefab part mounting, takeoff and SkinnedMeshRenderer combine order. The host supplies original equipment state/parser/resource services.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
if __name__=='__main__':main()
