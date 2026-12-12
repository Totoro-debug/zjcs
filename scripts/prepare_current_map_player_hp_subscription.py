"""Restore current self-icon HP subscription on the shared player UI lifecycle."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/HomePlayerPanelUI'
RECEIPT=ROOT/'assets/reference/official-map/current-map-player-hp-subscription-source-manifest.json'

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/client-source'
    inputs=source.verify_code_files([code/(n+'.cs') for n in ('PlayerIconMeHpSliderEffect','PlayerIconMeHpSlider','PlayerUIBase')]+[code.parent/'framework-firstpass-source/UIBase.cs'])
    def normalized(text):return re.sub(r'\s+','',re.sub(r'//[^\n]*','',text))
    base=(code/'PlayerUIBase.cs').read_text('utf-8-sig')
    base=base.replace('MeManager.MainPlayer','Bindings.MainPlayer').replace('MeManager.Instance != null','Bindings != null && Bindings.ManagerAvailable').replace('MeManager.Instance.OnPlayerUpdate','Bindings.OnPlayerUpdate')
    installed=method((ROOT/'unity/Assets/Game/Runtime/Official/HomeHudUI/HomeExperiencePlayerUIBase.cs').read_text('utf8'),'public class HomeExperiencePlayerUIBase')
    signature='protected override void Start()'
    if normalized(base[base.index(signature):])!=normalized(installed[installed.index(signature):]):raise ValueError('Shared full player lifecycle differs from current source')
    parent=(code/'PlayerIconMeHpSlider.cs').read_text('utf-8-sig');shared=method((DEST/'PlayerIconMeHpSlider.cs').read_text('utf8'),'public abstract class PlayerIconMeHpSlider')
    if normalized(parent[parent.index('{'):])!=normalized(shared[shared.index('{'):]):raise ValueError('Shared full HP slider base differs from current source')
    body=(code/'PlayerIconMeHpSliderEffect.cs').read_text('utf-8-sig').replace('MeManager.MainPlayer','PanelBindings.MainPlayer')
    header='// Complete current original class; see map-player-hp-subscription receipt.\nusing Zjcs.Official.BattleUnitUI;\nnamespace Zjcs.Official.HomePlayerPanelUI\n{\n'
    target=DEST/'PlayerIconMeHpSliderEffect.cs';target.write_text(header+body.rstrip()+'\n}\n','utf8',newline='\n');meta(target)
    files=[target,Path(str(target)+'.meta')]
    for p in (Path(__file__),ROOT/'scripts/fixtures/map_player_hp_subscription_checks.cs',ROOT/'scripts/prepare_current_map_player_hp_subscription_validation.py',
        DEST/'PlayerIconMeHpSlider.cs',DEST/'HomePlayerPanelScope.cs',DEST/'Zjcs.Official.HomePlayerPanelUI.asmdef',
        ROOT/'unity/Assets/Game/Runtime/Official/HomePlayerInfoUI/HomePlayerInfoUIBase.cs',
        ROOT/'unity/Assets/Game/Runtime/Official/HomeHudUI/HomeExperiencePlayerUIBase.cs',ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/UIBase.cs'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    proof=dict(manifest=source.version,inputs=inputs,outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in files},
        shared_player_lifecycle_tokens_sha256=sha(normalized(base[base.index(signature):]).encode()),
        shared_slider_base_tokens_sha256=sha(normalized(parent[parent.index('{'):]).encode()),
        scope='Complete original self-icon HP effect subscriber. Reuses the existing shared PlayerIconMeHpSlider and original PlayerUIBase/UIBase lifecycle. Only MeManager.MainPlayer is routed to the shared typed player-panel service. Retains explicit initialization, event-driven HP, null-player unsubscribe guard and base-call order. Complete map player service binding and hierarchy integration remain pending.')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
