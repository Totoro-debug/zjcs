"""Verify the current shared view base and retain native managed-reference fields."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_unity_story_playable_requests import method
from prepare_unity_story_playable_runtime import logging_adapter

RECEIPT=ROOT/'assets/reference/official-map/current-ec-view-serialization-source-manifest.json'

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    original=source.prepared_path/'official-code/client-source/ECViewBase.cs';inputs=source.verify_code_files([original])
    expected,_=logging_adapter(original.read_text('utf-8-sig'))
    expected=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',expected);expected=re.sub(r'\bEcEntity\b','ECViewEntityData',expected)
    expected=expected.replace('Action<Unit>','Action<ECViewFrameUnit>').replace('Proxy(Unit _)','Proxy(ECViewFrameUnit _)')
    expected=expected.replace('ObservableSubscribeExtensions.Subscribe<Unit>(Observable.EveryUpdate(), (Action<ECViewFrameUnit>)UpdateProxy)','ECViewServices.Frames(mServiceProvider).SubscribeUpdate(UpdateProxy)')
    expected=expected.replace('ObservableSubscribeExtensions.Subscribe<Unit>(Observable.EveryUpdate(UnityFrameProvider.PreLateUpdate), (Action<ECViewFrameUnit>)LateUpdateProxy)','ECViewServices.Frames(mServiceProvider).SubscribePreLateUpdate(LateUpdateProxy)')
    path=ROOT/'unity/Assets/Game/Runtime/Official/EntityViews/ECViewBase.cs';text=path.read_text('utf8');norm=lambda s:re.sub(r'\s+','',s)
    if norm(method(expected,'public abstract class ECViewBase'))!=norm(method(text,'public abstract class ECViewBase')):raise ValueError('Current complete shared view base differs from the existing explicit data/frame ports')
    declaration='public abstract class ECViewBase'
    if '[System.Serializable]\n'+declaration not in text:text=text.replace(declaration,'[System.Serializable]\n'+declaration);path.write_text(text,'utf8',newline='\n')
    outputs={path.relative_to(ROOT).as_posix():sha(path.read_bytes())}
    for relative in ('scripts/prepare_current_map_character_views.py','scripts/prepare_current_map_character_effects.py','scripts/prepare_unity_entity_view_runtime.py','scripts/fixtures/island_player_managed_serialization_probe.cs','scripts/fixtures/island_player_managed_serialization_validation.cs','scripts/fixtures/native_map_character_validation.cs','scripts/prepare_current_island_player_managed_validation.py'):
        p=ROOT/relative;inputs[relative]=sha(p.read_bytes())
    inputs[Path(__file__).relative_to(ROOT).as_posix()]=sha(Path(__file__).read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,scope='Complete current ECViewBase checked against the reused entity and frame-stream ports. Explicit serializable metadata allows concrete-base managed-reference fields to persist in native prefab serialization; current player view producers retain the same metadata on their types. No lifecycle, frame scheduling or game rule changes.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
    print('Verified current shared EC view base and enabled native serialization')

if __name__=='__main__':prepare()
