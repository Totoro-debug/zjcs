"""Migrate original player list grouping, element catalog and default sorting."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_source import OfficialSource, ROOT
from prepare_pet_score_chest_preview import original_method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/TreasurePanelData'
RECEIPT = ROOT / 'assets/reference/treasure-panel-data-source-manifest.json'
TEMPLATE = ROOT / 'scripts/templates/treasure_panel/TreasurePanelDataSource.cs'
CATALOG = ROOT / 'unity/Assets/Game/Resources/Treasure/treasure-panel-catalog.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def priority(text):
    match, = re.findall(r'DefaultComparerPriorityList \{ get; set; \} = new List<[^;]+?>\s*\{(.*?)\};', text, re.S)
    values = re.findall(r'\(ItemComparerType\.(\w+), ComparerOrderType\.(\w+)\)', match)
    if not values or any(order != 'Desc' for _, order in values):
        raise ValueError('Review changed original default ordering')
    return values


def catalog(source):
    from official_apk import Apk
    from official_tables import Constructors
    decoders=Constructors(source.prepared_path/'official-code');tables={};proof={}
    with Apk(source.version) as apk:
        for name,kind in (('item','TbItemInfo'),('treasure_suit','TbTreasureSuitInfo'),
                ('treasure','TbTreasureInfo'),('treasure_upgrade_material','TbTreasureUpgradeInfo')):
            obj=apk.asset('defaultpackage_assets_config_luban.bundle','/'+name+'.g.bytes')
            raw=obj.read().m_Script.encode('utf8','surrogateescape')
            tables[name]=decoders.table(raw,kind)
            proof[name]=dict(source=apk.provenance(obj),sha256=sha(raw),object_sha256=sha(obj.get_raw_data()))
    prior_path=ROOT/'unity/Assets/Game/Resources/Treasure/treasure-rules.json'
    prior=json.loads(prior_path.read_bytes())
    suits=[dict(ClassId=row['ClassId'],Treasures=row['Treasures']) for row in tables['treasure_suit']]
    assert suits==[{key:row[key] for key in ('ClassId','Treasures')} for row in prior['Suits']], 'Review current suit membership/order changes'
    assert [{key:row[key] for key in ('ClassId','TreasurePieceId','StarMax')} for row in tables['treasure']]==[
        {key:row[key] for key in ('ClassId','TreasurePieceId','StarMax')} for row in prior['Treasures']], 'Review current piece/maximum-star mapping'
    upgrades=[dict(Quality=row['Quality'],Star=row['Star'],PieceCount=row['PieceCount'],SpecialPieceCount=row['SpecialPieceCount'],
        Materials=[dict(ItemId=int(key),Count=value) for key,value in row['Materials'].items()]) for row in tables['treasure_upgrade_material']]
    assert upgrades==prior['UpgradeMaterials'], 'Review current upgrade costs before reusing cumulative cost queries'
    payload=dict(Manifest=source.version,Suits=suits,Items=[{key:row[key] for key in ('ClassId','Quality','ElementType','ItemType')}
        for row in tables['item'] if row['ItemType'] in (305,306,307)])
    paths=[]
    for name,text in decoders.sources.items():
        if not text:continue
        path=decoders.source_root/(name+'.cs')
        if not path.is_file():path=decoders.source_root.parent/'Common.LubanGen'/(name+'.cs')
        paths.append(path)
    inputs=source.verify_code_files(paths)
    inputs[prior_path.relative_to(ROOT).as_posix()]=sha(prior_path.read_bytes())
    for name in ('official_tables.py','official_apk.py'):
        path=ROOT/'scripts'/name;inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    return payload,proof,inputs


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/common-source'
    archive_path = source.prepared_path / 'client-decompilation-manifest.json'
    archive = json.loads(archive_path.read_bytes())
    assert archive['manifest'] == source.version
    archived = {row['path']: row['sha256'] for project in archive['projects'] for row in project['files']}
    consumed = [archive_path, TEMPLATE, Path(__file__)]

    def read(name):
        path = code / name
        assert sha(path.read_bytes()) == archived[path.relative_to(ROOT).as_posix()], name
        consumed.append(path)
        return path.read_text('utf-8-sig')

    player = read('Common/Player.cs')
    base = read('ItemComparerBase.cs')
    treasure = read('Common/TreasureComparer.cs')
    piece = read('Common/TreasurePieceComparer.cs')
    suit = read('Common/TreasureSuitComparer.cs')
    enum_utils = read('Common/EnumUtils.cs')
    read('Common/TreasureStarConfigHelp.cs')
    read('Common/TreasureUpgradeInfoParser.cs')
    defaults = dict(treasure=priority(treasure), piece=priority(piece), suit=priority(suit))
    assert [key for key, _ in defaults['treasure']] == ['Owned', 'Active', 'Quality', 'Star', 'ClassId']
    assert [key for key, _ in defaults['piece']] == ['Owned', 'Quality', 'Progress']
    assert [key for key, _ in defaults['suit']] == ['Quality']
    outputs = {}
    for name in ('ElementType', 'Quality', 'ItemType'):
        text = read('Common/' + name + '.cs')
        body = original_method(text, 'public enum ' + name)
        outputs[DEST / (name + '.cs')] = ('namespace Zjcs.Official.TreasurePanelData\n{\n' + body + '\n}\n').encode()
    outputs[DEST / TEMPLATE.name] = TEMPLATE.read_bytes()
    methods = []
    for signature in ('private void InitTreasureSummary()', 'public void RefreshTreasures()',
            'private void DoRefreshTreasureSummary()', 'private void RefreshTreasureSummarySuit()',
            'private void RefreshTreasureSummaryNonSuit()', 'private void RefreshTreasurePieces()',
            'private void AppendTreasure(', 'private void Player_OnTreasureRefresh1('):
        body = original_method(player, signature)
        body = body.replace('Parsers.Instance.ItemInfoParser.GetItemsByType(', 'Source.GetItemsByType(')
        body = body.replace('Parsers.Instance.TreasureSuitInfoParser.GetSuitClassIdByTreasure(', 'Source.GetSuitClassIdByTreasure(')
        body = body.replace('Parsers.Instance.TreasureSuitInfoParser.GetAll()', 'Source.GetSuits()')
        body = body.replace('TreasureSuitComparer.sDefault.DefaultComparer', 'CompareSuit')
        body = body.replace('mTreasureComparer.DefaultComparer', 'CompareTreasure').replace('mTreasurePieceComparer.DefaultComparer', 'ComparePiece')
        body = body.replace('LanguageUtils.GetItemNameKey(', 'Source.GetItemNameKey(')
        body = body.replace('this.HasItem(', 'HasItem(').replace('this.FindItemsByType(', 'Source.FindItemsByType(')
        body = body.replace('PlayerItemDataWrap', 'PanelItem').replace('TreasureSuitInfo', 'PanelSuitInfo')
        body = re.sub(r'\bItemInfo\b(?= item in)', 'PanelItemInfo', body)
        body = body.replace('private void Player_OnTreasureRefresh1(', 'public void TreasureRefresh(')
        methods.append(body)
    # The plan-removal branch belongs to its saved-player owner. This module consumes only the source's piece invalidation branch.
    update = original_method(player, 'private void Player_OnItemCountUpdate1(')
    branch = original_method(update, 'else if (itemData.Info.ItemType == ItemType.TreasurePiece)')
    methods.append('public void ItemCountUpdate(PanelItem itemData, long preCount)\n{\n' + branch.replace('else if', 'if', 1) + '\n}')
    init = original_method(player, 'private void InitTreasureElement()')
    init = init[:init.index('\n\t\tOnTreasureRefresh +=')] + '\n\t}'
    init = init.replace('PlayerItemDataWrap', 'PanelItem').replace('this.FindItemsByType(', 'Source.FindItemsByType(')
    init = init.replace('mTreasureComparer.DefaultComparer', 'CompareTreasure')
    methods.append(init)
    score = original_method(treasure, 'protected override long GetScore(PlayerItemDataWrap itemData,')
    arms = dict(re.findall(r'ItemComparerType\.(\w+) => ([^\n]+?),\s*\n', score))
    selected = []
    for key, _ in defaults['treasure']:
        value = arms[key] if key in arms else re.search(r'case ItemComparerType\.' + key + r':\s*return ([^;]+);', base)[1]
        selected.append('ItemComparerType.' + key + ' => ' + value + ',')
    scores = '''private long TreasureScore(PanelItem itemData,ItemComparerType comparerType)
    {
        if(itemData==null)return 0L;
        var param=itemData.State;
        return comparerType switch { ARMS _ => throw new InvalidOperationException("Unexpected original default treasure key.") };
    }
'''.replace('ARMS', '\n'.join(selected))
    piece_score = original_method(piece, 'protected override long GetScore(ItemInfo itemInfo,')
    piece_score = piece_score.replace('protected override long GetScore(ItemInfo itemInfo,', 'private long PieceScore(PanelItemInfo itemInfo,')
    piece_score = piece_score.replace('mPlayer.GetItemById(', 'Source.GetItemById(')
    piece_score = piece_score.replace('mPlayer.GetItemAmount(', 'Source.GetItemAmount(')
    piece_score = piece_score.replace('mPlayer.GetOwnedTreasurePieceAmount(', 'Source.GetItemAmount(')
    piece_score = piece_score.replace('Parsers.Instance.TreasureUpgradeInfoParser.GetNeedPieceAmountFromTreasurePiece(', 'Source.GetTotalPieceRequirement(')
    piece_score = piece_score.replace('base.GetScore(itemInfo, comparerType)', 'InfoScore(itemInfo, comparerType)')
    scores += piece_score + '''
    private static long InfoScore(PanelItemInfo itemInfo,ItemComparerType comparerType)
        =>comparerType==ItemComparerType.Quality?(long)itemInfo.Quality:throw new InvalidOperationException("Unexpected original default info key.");
'''
    # Keep the source's comparison loop, subtraction and sign conversion, including null-item scoring.
    loop = original_method(base, 'protected int Comparer(PlayerItemDataWrap x, PlayerItemDataWrap y,')
    loop = loop.replace('protected int Comparer(PlayerItemDataWrap x, PlayerItemDataWrap y,',
        'internal static int Compare<T>(T x,T y,Func<T,ItemComparerType,long> GetScore,')
    result = original_method(base, 'public static int ComparerResult(')
    result = re.sub(r'\t\tdefault:\s*\{.*?\n\t\t\}',
        '\t\tdefault: UnityEngine.Debug.LogError("unsupport comparerOrderType : " + type); return 0;', result, flags=re.S)
    scores += loop + '\n' + result + '\n' + original_method(base, 'public static int ConvertLong2IntForSort(')
    priorities = []
    for name, values in defaults.items():
        priorities.append('private static readonly List<(ItemComparerType comparerType,ComparerOrderType orderType)> ' + name + 'Priority=new List<(ItemComparerType,ComparerOrderType)>{' +
            ','.join('(ItemComparerType.' + key + ',ComparerOrderType.' + order + ')' for key, order in values) + '};')
    for name in ('ItemComparerType', 'ComparerOrderType'):
        text = read(name + '.cs')
        outputs[DEST / (name + '.cs')] = ('namespace Zjcs.Official.TreasurePanelData\n{\n' + original_method(text, 'public enum ' + name) + '\n}\n').encode()
    text = '''// Original player list methods and selected default comparisons; source receipt records API substitutions.
using System;
using System.Collections.Generic;
using System.Linq;
using TreasureRowData=Zjcs.Official.TreasurePanelUI.TreasureRowData;
namespace Zjcs.Official.TreasurePanelData
{
public sealed class OfficialTreasurePanelData
{
    private readonly ITreasurePanelDataSource Source;
    private List<int> mTreasures;
    private readonly List<int> mNonSuitTreasures=new List<int>();
    private List<PanelItemInfo> mOrderedSuit;
    public bool TreasureSummaryIsDirty {get;private set;}=true;
    public bool TreasurePieceTabIsDirty {get;private set;}=true;
    public readonly List<TreasureRowData> TreasureSummaryDatum=new List<TreasureRowData>();
    public readonly List<int> TreasurePiecesDatum=new List<int>();
    public readonly Dictionary<ElementType,Dictionary<Quality,List<int>>> TreasureElementCatalog=new Dictionary<ElementType,Dictionary<Quality,List<int>>>();
    public readonly Dictionary<ElementType,int> TreasureElementCount=new Dictionary<ElementType,int>();
    private static readonly IEnumerable<ElementType> sElementTypes=PanelEnumValues.GetEnumValuesExceptSomeValues<ElementType>(ElementType.None,ElementType.Abyss);
    private static readonly IEnumerable<Quality> sQualityWithOrder=PanelEnumValues.GetEnumReverseValuesExceptSomeValues<Quality>(default(Quality));
    public event Action<PanelItem> OnTreasureAdd;
    public event Action<PanelItem,bool> OnTreasurePiecesRefresh;
    public OfficialTreasurePanelData(ITreasurePanelDataSource source)
    {Source=source??throw new ArgumentNullException(nameof(source));InitTreasureSummary();InitTreasureElement();}
    private bool HasItem(int id,long count)=>Source.GetItemAmount(id)>=count;
    public int CompareTreasure(int x,int y)=>Compare(Source.GetItemById(x),Source.GetItemById(y),TreasureScore,treasurePriority);
    public int ComparePiece(int x,int y)=>Compare(Source.GetItemInfo(x),Source.GetItemInfo(y),PieceScore,piecePriority);
    private int CompareSuit(PanelItemInfo x,PanelItemInfo y)=>Compare(x,y,InfoScore,suitPriority);
'''+ '\n'.join(priorities + methods) + '\n' + scores + '\n}\n'
    text += 'internal static class PanelEnumValues\n{\n' + '\n'.join(original_method(enum_utils, signature) for signature in (
        'public static T[] GetEnumValues<T>()', 'public static IEnumerable<T> GetEnumValuesExceptSomeValues<T>(',
        'public static IEnumerable<T> GetEnumReverseValuesExceptSomeValues<T>(')) + '\n}\n}\n'
    assert not any(token in text for token in ('Parsers.', 'PlayerItemDataWrap', 'TreasureSuitInfo', 'mTreasureComparer', 'mTreasurePieceComparer'))
    outputs[DEST / 'OfficialTreasurePanelData.cs'] = text.encode()
    outputs[DEST / 'Zjcs.Official.TreasurePanelData.asmdef'] = (json.dumps(dict(name='Zjcs.Official.TreasurePanelData', references=['Zjcs.Official.TreasurePanelUI','Zjcs.Official.TreasureCultivation']), indent=2)+'\n').encode()
    for path in list(outputs):
        importer = 'AssemblyDefinitionImporter' if path.suffix=='.asmdef' else 'MonoImporter'
        outputs[Path(str(path)+'.meta')] = ('fileFormatVersion: 2\nguid: '+hashlib.md5(('zjcs:treasure-panel-data:'+path.name).encode()).hexdigest()+'\n'+importer+':\n  externalObjects: {}\n').encode()
    outputs[Path(str(DEST)+'.meta')] = ('fileFormatVersion: 2\nguid: '+hashlib.md5(b'zjcs:treasure-panel-data:folder').hexdigest()+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    payload,table_proof,table_inputs=catalog(source)
    outputs[CATALOG]=(json.dumps(payload,ensure_ascii=False,indent=2)+'\n').encode()
    outputs[Path(str(CATALOG)+'.meta')]=('fileFormatVersion: 2\nguid: '+hashlib.md5(b'zjcs:treasure-panel-data:catalog').hexdigest()+'\nTextScriptImporter:\n  externalObjects: {}\n').encode()
    inputs={path.relative_to(ROOT).as_posix():sha(path.read_bytes()) for path in consumed};inputs.update(table_inputs)
    record = dict(manifest=source.version,inputs=inputs,tables=table_proof,
        outputs={path.relative_to(ROOT).as_posix():sha(raw) for path,raw in outputs.items()},default_priorities=defaults,
        adaptations=['Explicit saved-player/catalog ports and owned mutable suit metadata; no second inventory or persisted list.',
            'Original summary/non-suit/fragment and element-catalog method bodies; the original summary does not invoke the non-suit method.',
            'Default comparison priorities and score expressions extracted from the original; wider UI sorting is separate.',
            'Only fragment invalidation is consumed here; plan removal and automatic slot assignment remain with their existing player owners.'])
    record['runtime_bindings']={path.relative_to(ROOT).as_posix():sha(path.read_bytes()) for path in (
        ROOT/'unity/Assets/Game/Runtime/Offline/TreasureUI/OfflineTreasurePanelServices.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/TreasureUI/OfflineTreasurePanelServices.cs.meta',
        ROOT/'unity/Assets/Game/Runtime/Offline/TreasureUI/Zjcs.Offline.TreasureUI.asmdef')}
    outputs[RECEIPT] = (json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
    return outputs


def prepare(check=False):
    outputs=build();prior=json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    for path,raw in outputs.items():
        if path.is_file() and path.read_bytes()==raw:continue
        if check:raise ValueError('Original list data differs: '+str(path))
        if path!=RECEIPT and path.exists() and sha(path.read_bytes())!=prior.get('outputs',{}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve concurrent data edit: '+str(path))
    if not check:
        work=ROOT/'output/validation'/('treasure-panel-data-write-'+uuid.uuid4().hex);work.mkdir(parents=True)
        (work/'.zjcs-validation.json').write_text(json.dumps(dict(format=1,repository=str(ROOT))),'utf8')
        for path,raw in outputs.items():
            path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    print('Verified original treasure grouping, element catalog and default comparers',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true')
    prepare(parser.parse_args().check)
