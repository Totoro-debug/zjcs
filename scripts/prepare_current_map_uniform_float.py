"""Migrate the complete original character float target view and support."""
from official_source import current_version
import json
import re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta

DEST=ROOT/'unity/Assets/Game/Runtime/Official/MapUniformFloat'
NATIVE=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeMapUniformFloat'
RECEIPT=ROOT/'assets/reference/official-map/current-map-uniform-float-source-manifest.json'
HEADER='''using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
namespace Zjcs.Official.MapUniformFloat
{
'''
PORTS='''// Read projections and platform subscription leases over the owning map.
public interface IUniformFloatEntity { bool Ended { get; } }
public abstract class UniformFloatCharacterData : IEntityComponentInfoSource
{
    public abstract object ComponentInfo { get; }
    public abstract long PlayerId { get; }
    public abstract IUniformFloatEntity Entity { get; }
}
public interface IUniformFloatPet
{ UnityEngine.Object Owner { get; } Transform PetSlot { get; } }
public interface IUniformFloatPetUpdates
{ IDisposable Subscribe(Action<MapPetManagerPetUpdateInfo> callback); }
// The reference owns no pet state, object or transform; its getter addresses
// the actual pet's slot and Unity identity supplied by the owning pet manager.
public sealed class UniformFloatPetReference : IUniformFloatPet
{
    private readonly Component owner;
    private readonly Func<Transform> slot;
    public UniformFloatPetReference(Component owner,Func<Transform> slot)
    { this.owner=owner??throw new ArgumentNullException(nameof(owner));this.slot=slot??throw new ArgumentNullException(nameof(slot)); }
    public UnityEngine.Object Owner=>owner;
    public Transform PetSlot=>slot();
}
'''

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/client-source'
    names=('MapCharacterUniformFloatMovementTargetSupport','ECCharacterUniformFloatMovementTargetView',
        'IEntityUniformFloatMovementTarget','IMapPetManager','MapPetManagerPetUpdateInfo')
    inputs=source.verify_code_files([code/(name+'.cs') for name in names]+[
        code/'MapPet.cs',source.prepared_path/'official-code/common-source/Common/CharacterComponent.cs',
        source.prepared_path/'official-code/common-source/Common/EcEntity.cs',
        source.prepared_path/'official-code/framework-source/PreviewTool.cs'])
    DEST.mkdir(exist_ok=True);meta(DEST)
    for name in names:
        text=(code/(name+'.cs')).read_text('utf-8-sig')
        text=re.sub(r'(?m)^using [^;]+;\n','',text)
        text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
        text=re.sub(r'\[Inject\]\n\tprivate ([\w<>]+) (\w+) \{ get; set; \}',r'public \1 \2 { get; set; }',text)
        text=re.sub(r'\bMapPet\b','IUniformFloatPet',text)
        if name=='ECCharacterUniformFloatMovementTargetView':
            text=text.replace('private EcEntity mEnt;','private IUniformFloatEntity mEnt;')
            text=text.replace('CharacterComponent component = GetComponent<CharacterComponent>();',
                'UniformFloatCharacterData component = GetComponent<UniformFloatCharacterData>();')
            text=text.replace('private DisposableBag mDisposableBag;',
                'private ProfessionResourceOperationBag mDisposableBag = new ProfessionResourceOperationBag();')
            text=text.replace('mDisposableBag = default;','mDisposableBag = new ProfessionResourceOperationBag();')
            text=text.replace('ISubscriber<MapPetManagerPetUpdateInfo>','IUniformFloatPetUpdates')
            text=text.replace('Disposable.AddTo<IDisposable>(SubscriberExtensions.Subscribe<MapPetManagerPetUpdateInfo>(MapPetManagerPetUpdateSubscriber, (Action<MapPetManagerPetUpdateInfo>)OnMapPetManagerPetUpdate, Array.Empty<MessageHandlerFilter<MapPetManagerPetUpdateInfo>>()), ref mDisposableBag);',
                'mDisposableBag.Add(MapPetManagerPetUpdateSubscriber.Subscribe(OnMapPetManagerPetUpdate));')
            text=text.replace('item.Deconstruct(ref val, ref val2);','val = item.Key; val2 = item.Value;')
            text=text.replace('Remove(mMapPet.PetSlot, ref localPosition)','Remove(mMapPet.PetSlot, out localPosition)')
            text=re.sub(r'\(Object\)\(object\)(mMapPet|mapPet)(?![\w.])',r'\1?.Owner',text)
        for token in ('[Inject]','Disposable.AddTo','SubscriberExtensions','Deconstruct(ref','using Common'):
            if token in text:raise ValueError('Unadapted current float dependency: '+token)
        target=DEST/(name+'.cs');target.write_text(HEADER+'\n'.join(line.rstrip() for line in text.splitlines())+'\n}\n','utf8',newline='\n');meta(target)
    target=DEST/'MapUniformFloatBindings.cs';target.write_text(HEADER+PORTS+'}\n','utf8',newline='\n');meta(target)
    target=DEST/'Zjcs.Official.MapUniformFloat.asmdef';target.write_text(json.dumps(dict(
        name='Zjcs.Official.MapUniformFloat',autoReferenced=False,references=[
            'Zjcs.Official.EntityViews','Zjcs.Official.EntityLifecycle','Zjcs.Official.MapCharacterViews',
            'Zjcs.Official.ProfessionUI']),indent=2)+'\n','utf8',newline='\n');meta(target)
    # This framework class is intentionally empty in the verified original.
    # Keep one shared marker instead of inventing runtime preview behavior.
    marker=ROOT/'unity/Assets/Game/Runtime/Official/EntityViews/PreviewTool.cs'
    original=(source.prepared_path/'official-code/framework-source/PreviewTool.cs').read_text('utf-8-sig')
    marker.write_text('using UnityEngine;\nnamespace Zjcs.Official.EntityViews\n{\n'+original.split('using UnityEngine;\n')[1].strip()+'\n}\n','utf8',newline='\n');meta(marker)
    meta(NATIVE)
    for path in NATIVE.iterdir():
        if path.suffix!='.meta':meta(path)
    for path in [Path(__file__),ROOT/'scripts/fixtures/map_uniform_float_checks.cs',
                 ROOT/'scripts/prepare_current_map_uniform_float_validation.py',
                 ROOT/'unity/Assets/Game/Runtime/Official/EntityViews/ECViewBase.cs',
                 ROOT/'unity/Assets/Game/Runtime/Official/EntityViews/ECViewDriver.cs',
                 ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/ProfessionImageResourceBridge.cs',
                 Path(str(NATIVE)+'.meta'),*NATIVE.iterdir()]:
        if path.is_file():inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in [Path(str(DEST)+'.meta'),*DEST.iterdir(),marker,Path(str(marker)+'.meta')] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,
        scope='Complete original float view/support, target contract, pet query interface and update payload. Preserves driver lookup, 0.3 interpolation, original default positions, pet Unity identity/change handling, subscription/disposal ordering and retained pet reference across reload. Character/entity reads project the owning shared component. Actual pet manager/subscriber and full 3001/formal rendering remain required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
