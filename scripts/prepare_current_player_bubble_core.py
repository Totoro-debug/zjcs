"""Restore the complete current player bubble state and priority controller."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta

DEST=ROOT/'unity/Assets/Game/Runtime/Official/PlayerBubbles'
RECEIPT=ROOT/'assets/reference/official-map/current-player-bubble-core-source-manifest.json'
NAMES=('PlayerBubbleBase','PlayerBubbleController','PlayerBubblePriority','PlayerBubbleState','PlayerBubbleType')

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/client-source'
    inputs=source.verify_code_files([code/(n+'.cs') for n in NAMES])
    DEST.mkdir(parents=True,exist_ok=True);meta(DEST)
    assembly=DEST/'Zjcs.Official.PlayerBubbles.asmdef'
    assembly.write_text(json.dumps(dict(name='Zjcs.Official.PlayerBubbles',references=sorted(['Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Official.WorldToUI','Zjcs.Official.HomeCamera','Zjcs.Official.EntityLifecycle','Zjcs.Official.EntityClientComponents','Zjcs.Official.World.Map13EntityEvents','Zjcs.Official.ChatTips','Zjcs.Official.UiTips','Zjcs.Official.MapCharacterViews','Zjcs.Official.EntityTransformViews','Zjcs.Official.EntityViews','Zjcs.Official.World.NativeTerrain']),autoReferenced=False),indent=2)+'\n','utf8',newline='\n');meta(assembly)
    files=[Path(str(DEST)+'.meta'),assembly,Path(str(assembly)+'.meta')]
    for name in NAMES:
        text=(code/(name+'.cs')).read_text('utf-8-sig')
        target=DEST/(name+'.cs')
        target.write_text('// Complete current original source; see player-bubble-core receipt.\nusing Zjcs.Official.ProfessionUI;\nnamespace Zjcs.Official.PlayerBubbles\n{\n'+text.rstrip()+'\n}\n','utf8',newline='\n');meta(target)
        files.extend((target,Path(str(target)+'.meta')))
    for p in (Path(__file__),ROOT/'scripts/fixtures/player_bubble_core_checks.cs',ROOT/'scripts/prepare_current_player_bubble_core_validation.py'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in files},
        scope='Five complete original classes/enums without behavioral edits. Retains equal-priority preemption, lower-priority persistent queuing, duplicate entries/subscriptions, pause/stop distinction, synchronous callbacks and original queue ordering. Visual and pooling modules, handlers and the full player hierarchy have separate integration boundaries.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
