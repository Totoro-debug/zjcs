"""Migrate the original element page's complete list operations and UI comparison priorities."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_source import ROOT, OfficialSource
from prepare_pet_score_chest_preview import original_method

UI = ROOT / 'unity/Assets/Game/Runtime/Official/TreasurePanelUI'
DATA = ROOT / 'unity/Assets/Game/Runtime/Official/TreasurePanelData'
RECEIPT = ROOT / 'assets/reference/treasure-element-list-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(check=False):
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    names = dict(page='client-source/TreasureElementTab.cs', comparer='common-source/Common/TreasureComparer.cs',
        base='common-source/ItemComparerBase.cs', language='common-source/Common/LanguageUtils.cs',
        enum='common-source/Common/EnumExt.cs', prop='common-source/Common/PropType.cs')
    paths = {key: code / name for key, name in names.items()}
    inputs = source.verify_code_files(list(paths.values()))
    texts = {key: path.read_text('utf-8-sig') for key, path in paths.items()}
    # Property metadata and enum names are reused from their existing selected-source owners.
    property_path=ROOT/'unity/Assets/Game/Resources/Treasure/treasure-properties.json'
    if json.loads(property_path.read_bytes())['Manifest'] != source.version:
        raise ValueError('Element properties must use the selected official source')
    for path in (property_path,ROOT/'assets/reference/treasure-properties-source-manifest.json',
            ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/ProfessionPropertyType.cs',
            ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/Quality.cs',
            ROOT/'unity/Assets/Game/Runtime/Official/PartnersUI/Quality.cs'):
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    def values(text,name):
        body=original_method(text,'public enum '+name).split('{',1)[1].rsplit('}',1)[0]
        result={};current=0
        for token in body.split(','):
            token=token.strip()
            if not token:continue
            if '=' in token:key,raw=token.split('=',1);current=int(raw.strip(),0)
            else:key=token
            result[current]=key.strip();current+=1
        return result
    if values(texts['prop'],'PropType') != values((ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/ProfessionPropertyType.cs').read_text('utf-8-sig'),'ProfessionPropertyType'):
        raise ValueError('Original property enum values/names differ from the shared port')
    quality_path=code/'common-source/Common/Quality.cs'
    inputs.update(source.verify_code_files([quality_path]))
    qualities=values(quality_path.read_text('utf-8-sig'),'Quality')
    for name in ('ProfessionUI','PartnersUI'):
        if values((ROOT/f'unity/Assets/Game/Runtime/Official/{name}/Quality.cs').read_text('utf-8-sig'),'Quality')!=qualities:
            raise ValueError('Original boxed-quality bridge differs: '+name)
    outputs = {}
    for name, folder in (('ITreasureElementListServices', UI), ('ITreasureElementComparerSource', DATA)):
        path = ROOT / 'scripts/templates/treasure_panel' / (name + '.cs')
        outputs[folder / path.name] = path.read_bytes()
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())

    priorities = {}
    for name in ('TreasurePanelComparerPropPriorityList', 'AscTreasurePanelComparerPropPriorityList',
            'TreasurePanelComparerLevelPriorityList', 'AscTreasurePanelComparerLevelPriorityList',
            'TreasurePanelComparerQualityPriorityList', 'AscTreasurePanelComparerQualityPriorityList'):
        match, = re.findall(r'protected List<[^\n]+> ' + name + r' \{ get; set; \} = new List<[^\n]+>\s*\{(.*?)\};', texts['comparer'], re.S)
        priorities[name] = re.findall(r'\(ItemComparerType\.(\w+), ComparerOrderType\.(\w+)\)', match)
    fields = ['private static readonly List<(ItemComparerType comparerType,ComparerOrderType orderType)> ' + name +
        '=new List<(ItemComparerType,ComparerOrderType)>{' + ','.join('(ItemComparerType.' + key + ',ComparerOrderType.' + order + ')' for key, order in values) + '};'
        for name, values in priorities.items()]
    methods = []
    for label in ('Prop', 'Level', 'Quality'):
        for prefix in ('TreasurePanelComparer', 'AscTreasurePanelComparer'):
            methods.append(original_method(texts['comparer'], 'public int ' + prefix + label + 'Priority('))
        methods.append(original_method(texts['comparer'], 'public int TreasurePanelComparer' + label + 'PriorityByIsReverse('))
    score = original_method(texts['comparer'], 'protected override long GetScore(PlayerItemDataWrap itemData,')
    arms = dict(re.findall(r'ItemComparerType\.(\w+) => ([^\n]+?),\s*\n', score))
    selected = []
    used = set(key for values in priorities.values() for key, _ in values)
    for key in sorted(used):
        value = arms[key] if key in arms else re.search(r'case ItemComparerType\.' + key + r':\s*return ([^;]+);', texts['base'])[1]
        selected.append('ItemComparerType.' + key + ' => ' + value + ',')
    methods.append('''private long GetScore(PlayerItemDataWrap itemData,ItemComparerType comparerType)
    {
        if(itemData==null)return 0L;
        var param=itemData.State;
        return comparerType switch { ARMS _ => throw new InvalidOperationException("Unexpected original element comparison key.") };
    }'''.replace('ARMS', '\n'.join(selected)))
    prop = original_method(texts['comparer'], 'private long GetPropScore(')
    prop = re.sub(r'\t\t\t\tGLoggerErrorInterpolatedStringHandler.*?\n\t\t\t\treturn 0L;',
        '\t\t\t\tUnityEngine.Debug.LogError("Item:"+itemInfo.ClassId+" is not treasure or treasurePiece!");\n\t\t\t\treturn 0L;', prop, flags=re.S)
    prop = prop.replace('Formula.GetTreasureIdByPieceId(', 'Source.GetTreasureIdByPieceId(')
    prop = prop.replace('Parsers.Instance.TreasureInfoParser.Get(key).LevelPropTypes[0]', 'Source.GetFirstLevelProp(key)')
    methods.append(prop)
    for name in ('CanUpgradeTreasure', 'CanWakeUpTreasure'):
        methods.append(original_method(texts['comparer'], 'private bool ' + name + '('))
    comparison = '\n'.join(fields + methods).replace('PlayerItemDataWrap', 'PanelItem').replace('ItemInfo itemInfo', 'PanelItemInfo itemInfo')
    comparison = comparison.replace('itemData.GetItemParamTreasure()', 'itemData.State')
    comparison = comparison.replace('Comparer(x, y, ', 'OfficialTreasurePanelData.Compare(x, y, GetScore, ')
    outputs[DATA / 'OfficialTreasurePanelComparer.cs'] = ('''// Original element-page ordering; shared comparison loop and explicit live player callbacks.
using System;
using System.Collections.Generic;
namespace Zjcs.Official.TreasurePanelData
{
public sealed class OfficialTreasurePanelComparer
{
    private readonly ITreasureElementComparerSource Source;
    public Func<PanelItem,bool,bool> OnCheckUpgradeTreasure;
    public Func<PanelItem,bool,bool> OnCheckWakeUpTreasure;
    public OfficialTreasurePanelComparer(ITreasureElementComparerSource source)
    {Source=source??throw new ArgumentNullException(nameof(source));}
''' + comparison + '\n}\n}\n').encode()

    methods = []
    for signature in ('public List<ShowMultiLayerItemInfo> GetSources()', 'public List<ShowMultiLayerItemInfo> SortResult(',
            'public List<ShowMultiLayerItemInfo> SelectResult(', 'public ShowMultiLayerItemInfoResultInfo OnRefreshContent(',
            'private LanguageUtils.TextKeyArgWrap PropKeySelector(', 'private void SetupDataSources(', 'public void OnResetFilterSort()'):
        body = original_method(texts['page'], signature)
        body = body.replace('Player player = MeManager.Instance.Player;', '')
        body = body.replace('player.FindItemsByType(ItemType.Treasure)', 'Services.FindItemsByType(305)')
        body = body.replace('player.FindItemsByType(ItemType.TreasurePiece)', 'Services.FindItemsByType(306)')
        body = body.replace('it.Info.ElementType', 'Services.GetElement(it.Info.ClassId)')
        body = body.replace('TreasureHelper.PieceCanMerge(it.Info.ClassId, MeManager.MainPlayer)', 'Services.PieceCanMerge(it.Info.ClassId)')
        body = body.replace('MeManager.MainPlayer.IsTreasureInSlot(', 'Services.IsTreasureInSlot(')
        body = body.replace('TreasureInfoParser treasureInfoParser = Parsers.Instance.TreasureInfoParser;', '')
        body = body.replace('treasureInfoParser.Get(', 'Services.GetTreasure(')
        body = body.replace('Formula.GetTreasureIdByPieceId(', 'Services.GetTreasureIdByPieceId(')
        body = body.replace('Parsers.Instance.TreasureInfoParser.Get(', 'Services.GetTreasure(')
        body = body.replace('TreasureComparer comparer = GetTreasureComparer();', '')
        body = body.replace('comparer.TreasurePanelComparerQualityPriorityByIsReverse(', 'Services.CompareQuality(')
        body = body.replace('comparer.TreasurePanelComparerPropPriorityByIsReverse(', 'Services.CompareProp(')
        body = body.replace('filterInfo.Value.Contains(info.ItemInfo.Quality)', 'filterInfo.Value.Contains((Zjcs.Official.PartnersUI.Quality)(int)info.ItemInfo.Quality)')
        body = body.replace('((TreasureInfo)info.Data).LevelPropTypes[0]', '(ProfessionPropertyType)((TreasureInfo)info.Data).LevelPropTypes[0]')
        body = body.replace('itemInfo.ItemType != ItemType.TreasurePiece', 'Services.GetItemType(itemInfo.ClassId) != 306')
        body = body.replace('LanguageUtils.GetEnumKeyForTreasureCollect(Services.GetTreasure(key).LevelPropTypes[0])',
            'GetEnumKeyForTreasureCollect((ProfessionPropertyType)Services.GetTreasure(key).LevelPropTypes[0])')
        body = body.replace('LanguageUtils.GetEnumKeyForTreasureCollect(', 'GetEnumKeyForTreasureCollect(')
        body = body.replace('EnumExt.PropTypeToPropFilterType(', 'PropTypeToPropFilterType(')
        body = body.replace('MultiLayerItemPanel.FilterSortPanel.SwitchBtnText.SetKey(LanguageUtils.GetEnumKey(mSortType))', 'Services.SetSortLabel(GetEnumKey(mSortType))')
        body = re.sub(r'\t\t\tGLoggerWarnInterpolatedStringHandler.*?\n\t\t\tbreak;',
            '\t\t\tUnityEngine.Debug.LogWarning("未处理的排序类型："+mSortType);\n\t\t\tbreak;', body, flags=re.S)
        body = body.replace('PlayerItemDataWrap', 'IProfessionItemData').replace('ItemInfo itemInfo', 'IProfessionItemInfo itemInfo')
        methods.append(body)
    prop_filter = original_method(texts['enum'], 'public static PropFilterType PropTypeToPropFilterType(')
    prop_filter = re.sub(r'\t\t\tGLoggerWarnInterpolatedStringHandler.*?\n\t\t\treturn PropFilterType.Other;',
        '\t\t\tUnityEngine.Debug.LogWarning("没有配置 "+type+" 到 PropFilterType 的转换！");\n\t\t\treturn PropFilterType.Other;', prop_filter, flags=re.S)
    methods.append(prop_filter.replace('PropType type', 'ProfessionPropertyType type').replace('PropType.', 'ProfessionPropertyType.'))
    for signature in ('public static string GetEnumKeyForTreasureCollect<T>(', 'public static string GetEnumKeyAddSuffix<T>('):
        method = original_method(texts['language'], signature).replace('public static string', 'private string')
        method = method.replace('LanguageManager.Instance.ContainsKey(', 'Services.ContainsLanguageKey(')
        methods.append(method)
    # The shared property enum keeps source numeric values, under a ported type name.
    methods.append('private static string GetEnumKey(object obj)=>obj is ProfessionPropertyType?"PropType."+obj:$"{obj.GetType().Name}.{obj}";')
    body = '\n'.join(methods)
    for old, new in (('mCurrentElementType', 'CurrentElement'), ('mDefaultSortType', 'DefaultSortType'), ('mSortType', 'SortType'), ('mIsReverse', 'IsReverse')):
        body = body.replace(old, new)
    if any(key in body + comparison for key in ('MeManager.', 'Parsers.', 'Formula.', 'GLogger', 'GetTreasureComparer()', 'ItemInfoParser')):
        raise ValueError('Unbound original element list dependency')
    outputs[UI / 'TreasureElementList.cs'] = ('''// Original TreasureElementTab list operations, composed by the enclosing native page.
using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Official.ItemFilterListUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureProperties;
using LanguageUtils=Zjcs.Official.ItemFilterListUI.ItemFilterListLanguage;
namespace Zjcs.Official.TreasurePanelUI
{
public sealed class TreasureElementList:IShowMultiLayerSourceOperation
{
    private readonly ITreasureElementListServices Services;
    public int CurrentElement;
    public TreasureSortType SortType,DefaultSortType;
    public bool IsReverse;
    public TreasureElementList(ITreasureElementListServices services)
    {Services=services??throw new ArgumentNullException(nameof(services));}
''' + body + '\n}\n}\n').encode()
    for path in list(outputs):
        outputs[Path(str(path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:treasure-element-list:' + path.name).encode()).hexdigest() + '\nMonoImporter:\n  externalObjects: {}\n').encode()
    for path in (Path(__file__), ROOT / 'scripts/prepare_treasure_panel_data.py', ROOT / 'scripts/prepare_treasure_panel_controls.py'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    record = dict(manifest=source.version, inputs=inputs, priorities=priorities,
        outputs={path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in outputs.items()},
        adaptations=['Complete element list source/filter/sort/group bodies composed separately from the page lifecycle.',
            'Preserve primary-only reversal, callback order, absent item score, language-suffix fallback and input-list aliasing.',
            'Bridge the existing shared quality enum by numeric value; retain original property enum names in language keys.',
            'Reuse the original common comparison loop and existing property/configuration/player owners.'])
    record['runtime_bindings']={path.relative_to(ROOT).as_posix():sha(path.read_bytes()) for path in (
        ROOT/'unity/Assets/Game/Runtime/Offline/TreasureUI/OfflineTreasureElementListServices.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/TreasureUI/OfflineTreasureElementListServices.cs.meta')}
    prior = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    outputs[RECEIPT] = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    for path, raw in outputs.items():
        if path.is_file() and path.read_bytes() == raw:
            continue
        if check:
            raise ValueError('Original element list differs: ' + str(path))
        if path != RECEIPT and path.exists() and sha(path.read_bytes()) != prior.get('outputs', {}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve concurrent element-list edit: ' + str(path))
    if not check:
        work = ROOT / 'output/validation' / ('treasure-element-list-write-' + uuid.uuid4().hex)
        work.mkdir(parents=True)
        (work / '.zjcs-validation.json').write_text(json.dumps(dict(format=1, repository=str(ROOT))), 'utf8')
        for path, raw in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    print('Verified original element list, property filtering, language groups and comparison priorities', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    prepare(parser.parse_args().check)
