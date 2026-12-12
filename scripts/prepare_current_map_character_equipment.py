"""Migrate full selected original equipment view classes, preserving their bodies."""
from official_source import current_version
import json
import re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta
from prepare_unity_story_playable_runtime import logging_adapter

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/MapCharacterEquipment'
RECEIPT = ROOT / 'assets/reference/official-map/current-map-character-equipment-source-manifest.json'
NAMES = ('MyEquipAgent', 'Equip', 'EquipPart', 'EquipPartAttach', 'EquipPartCombine')

def convert(name, text):
    if name == 'MyEquipAgent':
        # Only the ILSpy-expanded diagnostic is adapted; preserve its continue.
        start = text.index('\t\t\t\t\tILogger logger = Logger;')
        end = text.index('\n\t\t\t\t\tcontinue;', start)
        text = text[:start] + '\t\t\t\t\tDebug.LogError("equip prefab not equip:" + item2.Value.myInfo.ClassId);' + text[end:]
        text = text.replace('\t\tbool flag = default;\n', '')
    text, _ = logging_adapter(text)
    text = re.sub(r'(?m)^using (?:Common|Framework[^;]*|GFrameCore[^;]*|Microsoft.Extensions.Logging|R3|ZLogger);\n', '', text)
    text = re.sub(r'(?m)^\s*//IL_[^\n]*\n', '', text)
    text = text.replace('MyComponent<EquipAgentComponent>', 'MyComponent<MapEquipAgentData>')
    text = text.replace('PlayerItemDataWrap', 'MapEquipItem').replace('EquipInfo ', 'MapEquipInfo ')
    text = re.sub(r'\bDisposableBag\b', 'ProfessionResourceOperationBag', text)
    text = text.replace('mDisposableBag = default;', 'mDisposableBag = new ProfessionResourceOperationBag();')
    text = text.replace('[Inject]\n\tprivate IResourceLoader ResourceLoader { get; set; }',
        'public IMapEquipResources ResourceLoader { get; set; }\n\tpublic IMapEquipParsers ParsersContext { get; set; }')
    text = text.replace('Profession profession = myEntity.Entity.GetComponent<CharacterComponent>().Profession;', 'int profession = ParsersContext.GetProfession(myEntity.Entity);')
    text = text.replace('EquipPos equipPos, Profession profession', 'EquipPos equipPos, int profession')
    text = text.replace('EquipTypeInfoParser equipTypeInfoParser = Parsers.Instance.EquipTypeInfoParser;', 'IMapEquipParsers equipTypeInfoParser = ParsersContext;')
    text = text.replace('Parsers.Instance.EquipInfoParser.Get(', 'ParsersContext.GetEquipInfo(')
    text = text.replace('Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(equipItem.Info.Icon), ref mDisposableBag)', 'mDisposableBag.Add(ResourceLoader.LoadSprite(equipItem.Info.Icon))')
    text = text.replace('Disposable.AddTo<AssetOperationHandle<GameObject>>(ResourceLoader.LoadPrefab($"Equip/{item2.Value.myInfo.ClassId}.prefab"), ref mDisposableBag)', 'mDisposableBag.Add(ResourceLoader.LoadPrefab($"Equip/{item2.Value.myInfo.ClassId}.prefab"))')
    imports = '''using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryAttachment;
'''
    return imports + '\nnamespace Zjcs.Official.MapCharacterEquipment\n{\nusing Object = UnityEngine.Object;\n' + '\n'.join(l.rstrip() for l in text.splitlines()) + '\n}\n'

PORTS = '''using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ProfessionUI;
namespace Zjcs.Official.MapCharacterEquipment
{
    // Consumed projections of the original shared state and parser rows.
    public abstract class MapEquipAgentData : IEntityComponentInfoSource
    {
        public abstract object ComponentInfo { get; }
        public abstract object Equips { get; }
        public abstract MapEquipItem GetEquipItem(EquipPos position);
    }
    public abstract class MapEquipItem
    {
        public abstract ulong ItemIndex { get; }
        public abstract int Id { get; }
        public abstract MapEquipItemInfo Info { get; }
    }
    public abstract class MapEquipItemInfo
    { public abstract int ItemType { get; } public abstract string Icon { get; } }
    public abstract class MapEquipInfo
    { public abstract int ClassId { get; } public abstract IReadOnlyList<PlayerViewPart> ViewParts { get; } }
    public interface IMapEquipParsers
    {
        int GetProfession(ECViewEntityData entity);
        int CanEquip(int profession, int itemType, EquipPos position);
        MapEquipInfo GetEquipInfo(int itemId);
    }
    public interface IMapEquipResources
    {
        IProfessionAssetOperation<Sprite> LoadSprite(string originalIcon);
        IProfessionAssetOperation<GameObject> LoadPrefab(string originalPath);
    }
}
'''

def prepare():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Pinned current source required')
    code = source.prepared_path / 'official-code/client-source'
    common = source.prepared_path / 'official-code/common-source/Common'
    inputs = source.verify_code_files([code/(n+'.cs') for n in NAMES] + [common/(n+'.cs') for n in ('EquipPos','PlayerViewPart')])
    DEST.mkdir(exist_ok=True); meta(DEST)
    for name in NAMES:
        target = DEST/(name+'.cs'); target.write_text(convert(name,(code/(name+'.cs')).read_text('utf-8-sig')),'utf8',newline='\n'); meta(target)
    for name in ('EquipPos','PlayerViewPart'):
        target=DEST/(name+'.cs'); text=(common/(name+'.cs')).read_text('utf-8-sig').split('namespace Common;')[1].strip()
        target.write_text('namespace Zjcs.Official.MapCharacterEquipment\n{\n'+text+'\n}\n','utf8',newline='\n');meta(target)
    target=DEST/'MapCharacterEquipmentBindings.cs';target.write_text(PORTS,'utf8',newline='\n');meta(target)
    definition=dict(name='Zjcs.Official.MapCharacterEquipment',autoReferenced=False,references=[
        'Zjcs.Official.StoryAttachment','Zjcs.Official.EntityLifecycle','Zjcs.Official.EntityViews','Zjcs.Official.ProfessionUI'])
    target=DEST/'Zjcs.Official.MapCharacterEquipment.asmdef';target.write_text(json.dumps(definition,indent=2)+'\n','utf8',newline='\n');meta(target)
    for p in (Path(__file__),ROOT/'scripts/record_current_map_character_equipment.py',
            ROOT/'scripts/fixtures/map_character_equipment_checks.cs',
            ROOT/'scripts/prepare_current_map_character_equipment_validation.py',
            ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/ProfessionImageResourceBridge.cs'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in [Path(str(DEST)+'.meta'),*DEST.iterdir()] if p.is_file()}
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,
        scope='Full original MyEquipAgent, Equip and three EquipPart classes with preserved serialized fields, slot enumeration, retained part identity, resource lease ownership, native lifecycle and mesh combine order. Shared equipment state/parsers and source resource loading remain required host projections; full 3001 binding/playthrough is incomplete.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__ == '__main__': prepare()
