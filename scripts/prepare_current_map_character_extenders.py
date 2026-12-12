"""Port the complete current character extension view and sliding arrows."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta

DEST=ROOT/'unity/Assets/Game/Runtime/Official/MapCharacterExtenders'
RECEIPT=ROOT/'assets/reference/official-map/current-map-character-extenders-source-manifest.json'
NAMESPACE='Zjcs.Official.MapCharacterExtenders'
NAMES=('ECMapCharacterExtendSupporterView','MapCharacterExtendSupporterForSlideArrow','MapCharacterExtendSupporterType','IMapCharacterExtendSupporter')
HEAD='''// Complete selected source with explicit existing-world boundaries.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityTransformViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.MapCharacterEffects;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;
'''

def convert(name,raw):
    text=re.sub(r'(?m)^using (?:Common|Framework[^;]*|R3);\n','',raw)
    text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
    text=text.replace('[Inject]\n\tprivate ','public ').replace(', IEventReceiver','')
    text=text.replace('IResourceLoader','IProfessionImageResourceLoader').replace('AssetOperationHandle<GameObject>','IProfessionAssetOperation<GameObject>')
    text=text.replace('private DisposableBag mDisposableBag;','private ProfessionResourceOperationBag mDisposableBag = new ProfessionResourceOperationBag();')
    text=text.replace('mDisposableBag = default;','mDisposableBag = new ProfessionResourceOperationBag();')
    text=text.replace('UIUtils.Instantiate(assetOperationHandle.Result, mSlot)','MapCharacterExtendInstantiation.Instantiate(Scene, assetOperationHandle.Result, mSlot)')
    if name=='ECMapCharacterExtendSupporterView':
        text=text.replace('public class ECMapCharacterExtendSupporterView','[System.Serializable]\npublic class ECMapCharacterExtendSupporterView')
        text=text.replace('private Transform mSlot;','private Transform mSlot;\n\n\tpublic IMapCharacterExtendScene Scene { get; set; }')
    text=text.replace('IMapMeCharacterMoveHandler','IMapCharacterExtendMovement').replace('IMapMyCharacterManagerProxy','IMapCharacterExtendPlayer')
    text=text.replace('IMapEntityLockForSlideAreaHandler','IMapCharacterSlideArea')
    text=text.replace('GridTransformComponent','ECGridTransformData').replace('GridMoverComponent','GridMoverComponentData')
    text=text.replace('mGridTransform.PosUpdatedEvent += (IGridTransformPosUpdatedEventReceiver)this;','mGridTransform.AddPosUpdatedReceiver(this);')
    text=text.replace('mGridTransform.PosUpdatedEvent -= (IGridTransformPosUpdatedEventReceiver)this;','mGridTransform.RemovePosUpdatedReceiver(this);')
    text=text.replace('gridMover.CanStand(pos2)','MapCharacterExtendMovementFacts.CanStand(gridMover, pos2)')
    text=text.replace('item.Deconstruct(ref direction, ref val);','direction = item.Key; val = item.Value;')
    return 'namespace '+NAMESPACE+'\n{\n'+HEAD+text+'\n}\n'

PORTS='''using System;
using UnityEngine;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;
namespace Zjcs.Official.MapCharacterExtenders
{
    public interface IMapCharacterExtendScene
    { GameObject Instantiate(GameObject prefab, Transform parent, bool worldPositionStays); }
    public interface IMapCharacterExtendPlayer
    { IMyMapController MyMeUiCharacter { get; } }
    public interface IMapCharacterExtendMovement
    {
        GAction<IMapCharacterExtendMovement> OnMoveStatusUpdate { get; set; }
        bool IsMoving { get; }
    }
    // UIUtils.Instantiate: scene injection precedes ResetUI and activation.
    public static class MapCharacterExtendInstantiation
    {
        public static GameObject Instantiate(IMapCharacterExtendScene scene,GameObject prefab,Transform parent)
        {
            var value=scene.Instantiate(prefab,parent,false);
            ProfessionUiInstantiation.ResetUI(value);
            return value;
        }
    }
    public static class MapCharacterExtendMovementFacts
    {
        // Execute the unchanged owning Console component, including its default whitelist.
        public static bool CanStand(GridMoverComponentData mover,Pos2d position)
        {
            var original=mover.Original;
            var method=original.GetType().GetMethod("CanStand");
            var point=Activator.CreateInstance(method.GetParameters()[0].ParameterType,position.X,position.Y);
            return (bool)method.Invoke(original,new object[]{point,null});
        }
    }
}
'''

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/client-source'
    inputs=source.verify_code_files([code/(name+'.cs') for name in NAMES]+[code/'UIUtils.cs',code/'IMapMeCharacterMoveHandler.cs',code/'IMapMyCharacterManagerProxy.cs',code.parent/'common-source/Common/GridMoverComponent.cs'])
    DEST.mkdir(parents=True,exist_ok=True);meta(DEST)
    for name in NAMES:
        p=DEST/(name+'.cs');p.write_text(convert(name,(code/(name+'.cs')).read_text('utf-8-sig')),'utf8',newline='\n');meta(p)
    p=DEST/'MapCharacterExtendBindings.cs';p.write_text(PORTS,'utf8',newline='\n');meta(p)
    p=DEST/(NAMESPACE+'.asmdef');p.write_text(json.dumps(dict(name=NAMESPACE,autoReferenced=False,references=['Zjcs.Official.EntityViews','Zjcs.Official.EntityTransformViews','Zjcs.Official.EntityClientComponents','Zjcs.Official.EntityLifecycle','Zjcs.Official.MapCharacterViews','Zjcs.Official.MapCharacterEffects','Zjcs.Official.ProfessionUI','Zjcs.Official.StoryPlayables','Zjcs.Official.World.Map13EntityEvents','Zjcs.Official.World.NativeTerrain']),indent=2)+'\n','utf8',newline='\n');meta(p)
    inputs[Path(__file__).relative_to(ROOT).as_posix()]=sha(Path(__file__).read_bytes())
    for relative in ('scripts/fixtures/map_character_extender_checks.cs','scripts/prepare_current_map_character_extender_validation.py'):
        inputs[relative]=sha((ROOT/relative).read_bytes())
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in [Path(str(DEST)+'.meta'),*DEST.iterdir()] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,scope='Complete original cached extension view and sliding-arrow component. Original GUID selection, resource retention, scene injection/reset order, grid/move subscriptions and neighbor/stand/moving short-circuit order are preserved. Owning map supplies the actual player, original mover queries and movement notifications; full player construction remains required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
