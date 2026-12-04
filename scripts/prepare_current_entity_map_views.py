"""Port current native map view movement, transform locking and shallow materials."""
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_unity_story_playable_runtime import logging_adapter

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/EntityMapViews'
RECEIPT = ROOT / 'assets/reference/official-map/current-entity-map-views-source-manifest.json'
NAMES = ('MovementSensor', 'SpineShallowController', 'ECSpineShallowEffectStaticView', 'ECTransformLockerView',
         'ECEntityOverrideGroundTypeByVisibility', 'MyWorldNpc', 'MyEntityLock', 'MyEntityExtraData', 'MyEntityFoucsController')

CONTRACTS = '''using System;
using UnityEngine;
using MyContainer = Zjcs.Official.EntityContainers.MyContainer;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.World.Map13GridVisibility;
namespace Zjcs.Official.EntityMapViews
{
    // Queries over the owning original map, with its actual coordinate transform.
    public interface IMapMovementGround
    {
        Pos2d PosToGrid(Vector3 position);
        int GetGridMask(Pos2d grid);
    }
    public interface IMapMovementContainer
    {
        MyContainer MyContainer { get; }
        IMapMovementGround GridGround { get; }
    }
    // The selected island prefab has a null MonsterLoader. Other original map
    // prefabs must bind the actual loader's pre-unload event through this port.
    public interface IMonsterModelLifetime { event Action OnMonsterPreUnload; }
    public interface IEntityGroundVisibilityData
    {
        void GetBodyRange();
        void OverrideBodyGridData(Pos2d position, GridTransformComponentBodyPosInfo value);
        void RevertBodyGridData(Pos2d position);
    }
    // These original root markers add no methods to MyComponent. Their generic
    // state/info parameters project the one owning original shared component.
    public interface IEntityMapClientData : IEntityComponentInfoSource { object Original { get; } }
    public abstract class WorldNpcComponentData : IEntityMapClientData
    { public abstract object Original { get; } public abstract object ComponentInfo { get; } }
    public abstract class EntityLockComponentData : IEntityMapClientData
    { public abstract object Original { get; } public abstract object ComponentInfo { get; } }
    public abstract class EntityExtraDataComponentData : IEntityMapClientData
    { public abstract object Original { get; } public abstract object ComponentInfo { get; } }
}
'''


def convert(text, name):
    text = re.sub(r'(?m)^using (?:AppearanceSystem|Common|Framework(?:\.[\w.]+)?);\n', '', text)
    text, _ = logging_adapter(text)
    text = text.replace('IMyContainerHandler', 'IMapMovementContainer')
    text = text.replace('GridGroundComponent gridGround', 'IMapMovementGround gridGround')
    text = text.replace('Vector2.op_Implicit(mAutoTransform ? mMyContainerHandler.MyContainer.ToLocalPos(mTransform.position) : mTransform.localPosition)',
        '(Vector2)(mAutoTransform ? mMyContainerHandler.MyContainer.ToLocalPos(mTransform.position) : mTransform.localPosition)')
    text = text.replace('Vector2.op_Implicit(val)', '(Vector3)val')
    text = text.replace('mMaterial.SetKeyword(ref val, isOn)', 'mMaterial.SetKeyword(val, isOn)')
    for component in ('WorldNpc', 'EntityLock', 'EntityExtraData'):
        text = text.replace(component + 'ComponentInfo', 'object').replace(component + 'Component,', component + 'ComponentData,')
    if name == 'ECEntityOverrideGroundTypeByVisibility':
        text = text.replace('private GridTransformComponent mGridTransformComponent;', 'private IEntityGroundVisibilityData mGridTransformComponent;')
        text = text.replace('GetComponent<GridTransformComponent>()', 'GetComponent<IEntityGroundVisibilityData>()')
    if name == 'ECSpineShallowEffectStaticView':
        text = text.replace('private MapMonsterLoader mMonsterLoader;', 'private Component mMonsterLoader;')
        text = text.replace('\t[Inject]\n\tprivate IMapMovementContainer MyContainerHandler', '\tpublic IMapMovementContainer MyContainerHandler')
        text = text.replace('mMonsterLoader.OnMonsterPreUnload', '((IMonsterModelLifetime)mMonsterLoader).OnMonsterPreUnload')
    start = re.search(r'(?m)^(?:\[DisallowMultipleComponent\]|public class )', text).start()
    return ('// Original current client body; see current-entity-map-views source receipt.\n'
        'using Object = UnityEngine.Object;\nusing Zjcs.Official.EntityLifecycle;\n'
        'using Zjcs.Official.EntityViews;\nusing Zjcs.Official.ProfessionUI;\n'
        'using Zjcs.Official.World.NativeTerrain.Common;\n' + text[:start]
        + 'using Zjcs.Official.World.Map13GridVisibility;\n'
        + 'namespace Zjcs.Official.EntityMapViews\n{\n' + text[start:] + '\n}\n')


def build():
    source = OfficialSource()
    originals = [source.prepared_path / 'official-code/client-source' / (name + '.cs') for name in NAMES]
    inputs = source.verify_code_files(originals)
    files = {p.name: convert(p.read_text('utf-8-sig'), p.stem).encode() for p in originals}
    files['EntityMapViewBindings.cs'] = CONTRACTS.encode()
    definition = dict(name='Zjcs.Official.EntityMapViews', autoReferenced=False, references=[
        'Zjcs.Official.EntityContainers', 'Zjcs.Official.EntityLifecycle', 'Zjcs.Official.EntityViews',
        'Zjcs.Official.StoryPlayables',
        'Zjcs.Official.ProfessionUI', 'Zjcs.Official.World.NativeTerrain', 'Zjcs.Official.World.Map13GridVisibility'])
    files['Zjcs.Official.EntityMapViews.asmdef'] = (json.dumps(definition, indent=2) + '\n').encode()
    sha = lambda raw: hashlib.sha256(raw).hexdigest()
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs = {}
    DEST.mkdir(exist_ok=True)
    for name, raw in files.items():
        path = DEST / name
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve modified entity map view: ' + str(path))
        path.write_bytes(raw)
        metadata = Path(str(path) + '.meta')
        if not metadata.exists():
            importer = 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
            metadata.write_text('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:entity-map-views:' + name).encode()).hexdigest()
                + '\n' + importer + ':\n  externalObjects: {}\n', 'utf8', newline='\n')
        for item in (path, metadata): outputs[item.relative_to(ROOT).as_posix()] = sha(item.read_bytes())
    metadata = Path(str(DEST) + '.meta')
    if not metadata.exists():
        metadata.write_text('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:entity-map-views:folder').hexdigest()
            + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n', 'utf8', newline='\n')
    outputs[metadata.relative_to(ROOT).as_posix()] = sha(metadata.read_bytes())
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    shared_sources = [source.prepared_path / 'official-code/common-source/Common' / (name + '.cs')
        for name in ('GridGroundComponent', 'GridTransformComponent', 'GridTransformComponentBodyPosInfo')]
    inputs.update(source.verify_code_files(shared_sources))
    bindings = [ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeMap14SharedViews' / name for name in (
        'SharedMapMovementGround.cs', 'NativeMap14NpcComponentBindings.cs', 'NativeMap14SharedViewEntity.cs',
        'Zjcs.Offline.World.NativeMap14SharedViews.asmdef')]
    bindings.append(ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeMap14ClientViewBindings/NativeMap14ClientViewBindings.cs')
    bindings.append(ROOT / 'assets/reference/official-map/current-shared-map-resources-source-manifest.json')
    for path in bindings: inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    original_console = source.prepared_path / 'official-code/managed/decoded/Console.dll'
    runtime_console = ROOT / 'unity/Assets/Official/World/Map/14/SharedRuntime/Console.bytes'
    if sha(original_console.read_bytes()) != sha(runtime_console.read_bytes()):
        raise ValueError('Delegated map methods must use the selected current original Console assembly')
    for path in (original_console, runtime_console): inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    proof = dict(manifest=source.version, inputs=inputs, outputs=outputs,
        adaptations=['Explicit original container/grid coordinate and mask queries',
            'Existing original MyTransform and application material ports',
            'Unity implicit vector and LocalKeyword API syntax',
            'Nullable original monster-loader reference with an explicit pre-unload event interface',
            'Original empty root marker generics bound to the original component and live info',
            'Diagnostic logger and namespace adaptation'],
        shared_calls={'GridGroundComponent': ['PosToGrid', 'GetGridMask'],
            'GridTransformComponent': ['GetBodyRange', 'OverrideBodyGridData', 'RevertBodyGridData']},
        scope='Original movement sensor, transform locking, shallow materials, visible ground override and NPC root markers; '
            'native entity prefab/service binding and full island playthrough remain required.')
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Ported current original entity map view bodies:', len(NAMES), flush=True)


if __name__ == '__main__': build()
