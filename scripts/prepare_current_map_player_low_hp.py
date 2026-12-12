"""Restore complete current low-HP visibility using the shared map UI lifecycle."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/HomePlayerPanelUI'
RECEIPT=ROOT/'assets/reference/official-map/current-map-player-low-hp-source-manifest.json'
def normalized(text):return re.sub(r'\s+','',re.sub(r'//[^\n]*','',text))

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code'
    originals=[code/'client-source'/f for f in ('MapMePlayerLowHpShowHpSlider.cs','MapMeCharacterUIBase.cs')]+[code/'common-source/Common/CharacterComponent.cs']
    inputs=source.verify_code_files(originals)
    original=(code/'client-source/MapMeCharacterUIBase.cs').read_text('utf-8-sig')
    expected=re.sub(r'\s*\[Inject\]\s*private IMapMyCharacterManagerProxy MapMyCharacterManager \{ get; set; \}',
        '\npublic ICameraMapCharacters MapMyCharacterManager { get; set; }',original).replace('IMyMapController','ICameraMapCharacter')
    shared=ROOT/'unity/Assets/Game/Runtime/Official/World/NativeCamera/MapMeCharacterUIBase.cs'
    expected=method(expected,'public class MapMeCharacterUIBase');actual=method(shared.read_text('utf8'),'public class MapMeCharacterUIBase')
    if normalized(expected)!=normalized(actual):raise ValueError('Shared full map-player UI lifecycle differs from current source')
    body=originals[0].read_text('utf-8-sig').replace('MeManager.MainPlayer','PlayerServices.MainPlayer').replace('Parsers.GameSettings.PlayerHpRedDotThreshold','PlayerServices.PlayerHpRedDotThreshold')
    anchor='public class MapMePlayerLowHpShowHpSlider : MapMeCharacterUIBase\n{'
    addition='''
    private IHomePlayerPanelBindings PlayerServices { get; set; }
    public void Configure(IHomePlayerPanelBindings services,ICameraMapCharacters characters)
    {
        if(gameObject.activeInHierarchy)throw new System.InvalidOperationException("Bind the inactive original map HP widget.");
        PlayerServices=services??throw new System.ArgumentNullException(nameof(services));
        MapMyCharacterManager=characters??throw new System.ArgumentNullException(nameof(characters));
    }
'''
    if body.count(anchor)!=1:raise ValueError('Review complete original low-HP class')
    body=body.replace(anchor,anchor+addition)
    header='''// Complete current original class; see map-player-low-hp receipt.
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.World.NativeCamera;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;
using StateSwitcherBool=Zjcs.Official.WorldUI.WorldStateSwitcher<bool>;
namespace Zjcs.Official.HomePlayerPanelUI
{
'''
    target=DEST/'MapMePlayerLowHpShowHpSlider.cs'
    target.write_text(header+body.replace('StateSwitcher<bool>','StateSwitcherBool').rstrip()+'\n}\n','utf8',newline='\n');meta(target)
    for p in (Path(__file__),shared,DEST/'Zjcs.Official.HomePlayerPanelUI.asmdef',
        ROOT/'unity/Assets/Game/Runtime/Official/EntityClientComponents/EntityClientComponentData.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeMap14ClientComponents/NativeMap14ClientComponentBindings.cs',
        ROOT/'scripts/fixtures/map_player_low_hp_checks.cs',ROOT/'scripts/prepare_current_map_player_low_hp_validation.py',
        ROOT/'unity/Assets/Game/Resources/Home/player-health-ui.json'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in (target,Path(str(target)+'.meta'))}
    proof=dict(manifest=source.version,inputs=inputs,outputs=outputs,shared_map_player_lifecycle_tokens_sha256=sha(normalized(expected).encode()),
        scope='Complete original low-HP widget, including source null/identity guards, current-player HP subscription, strict threshold comparison, state-switcher and base-call order. Reuses the verified full shared MapMeCharacterUIBase with its existing typed controller projection. PlayerId reads the original shared CharacterComponent property. Actual map/player service and complete 3001 hierarchy integration remain pending.')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
