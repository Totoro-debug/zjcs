"""Restore the current full player bubble manager and shared type-set pools."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_current_world_to_ui_followers import verify_pool_base

RECEIPT=ROOT/'assets/reference/official-map/current-player-bubble-manager-source-manifest.json'

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code';runtime=ROOT/'unity/Assets/Game/Runtime/Official'
    originals=[code/'client-source/PlayerBubbleManager.cs',code/'framework-source/GameObjectTypeSetPools.cs',code/'framework-source/GameObjectPoolBase.cs']
    inputs=source.verify_code_files(originals);pool=verify_pool_base(code);outputs={}
    for original,folder,namespace in ((originals[0],runtime/'PlayerBubbles','Zjcs.Official.PlayerBubbles'),(originals[1],runtime/'ProfessionUI','Zjcs.Official.ProfessionUI')):
        text=original.read_text('utf-8-sig');text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
        target=folder/original.name
        target.write_text('// Complete current original class; see player-bubble-manager receipt.\nnamespace '+namespace+'\n{\nusing Object=UnityEngine.Object;\nusing Zjcs.Official.ProfessionUI;\n'+text.rstrip()+'\n}\n','utf8',newline='\n');meta(target)
        for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    for p in (Path(__file__),ROOT/'scripts/fixtures/player_bubble_behaviour_checks.cs',runtime/'ProfessionUI/GameObjectPool.cs',runtime/'ProfessionUI/GameObjectPoolBase.cs',runtime/'ProfessionUI/IGameObjectPoolItem.cs',runtime/'ProfessionUI/ProfessionGameObjectPoolBridge.cs'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,shared_pool_base_tokens_sha256=pool,
        scope='Complete original PlayerBubbleManager and generic GameObjectTypeSetPools, retaining singleton enable/disable ownership, lazy pool creation, key selection, first configuration match, borrow/reset/return/clear and explicit release behavior. Reuses the current full shared GameObjectPoolBase through the existing scene-injection boundary. Native manager scene configuration and player status/chat handlers are separate integration boundaries.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
