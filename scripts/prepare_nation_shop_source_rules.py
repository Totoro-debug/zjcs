"""Port original merchant source visibility, cache and stock branches."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid
from official_source import ROOT, OfficialSource
from prepare_pet_score_chest_preview import original_method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/ItemSources/NationShopSourceData.cs'
RECEIPT = ROOT / 'assets/reference/nation-shop-source-rules-source-manifest.json'


def build():
    source = OfficialSource(); code = source.prepared_path / 'official-code/common-source/Common'
    original = (code / 'NationShopItemSourceData.cs').read_text('utf-8-sig')
    signatures = ('public override bool IsHide(', 'private static void EnsureVisibleBuffer(',
                  'private bool IsMapAccessible(', 'private bool IsSoldOut(', 'private static bool IsShopGoodsInfoSoldOut(')
    methods = {signature: original_method(original, signature) for signature in signatures}
    base = original_method((code / 'ItemSourceData.cs').read_text('utf-8-sig'), 'public virtual bool IsHide(')
    if ''.join(base.split()) != 'publicvirtualboolIsHide(Playerplayer){returnfalse;}':
        raise ValueError('Review original base-source visibility')
    hide = methods[signatures[0]].replace('public override bool IsHide(Player player)', 'public bool IsHide(INationShopSourcePlayer player)')
    hide = hide.replace('EnsureVisibleBuffer(player, ItemId)', 'Scope.EnsureVisibleBuffer(player, ItemId)').replace('sVisibleBuffer.Contains(this)', 'Scope.Visible.Contains(this)').replace('base.IsHide(player)', 'false')
    accessible = methods[signatures[2]].replace('private bool IsMapAccessible(Player player)', 'internal bool IsMapAccessible(INationShopSourcePlayer player)')
    sold = methods[signatures[3]].replace('private bool IsSoldOut(Player player)', 'internal bool IsSoldOut(INationShopSourcePlayer player)')
    sold = sold.replace('ShopLevelGroupInfo', 'NationShopSourceLevel').replace('ShopGoodsInfo', 'NationShopSourceGoods').replace('ShopInfoParser shopInfoParser = Parsers.Instance.ShopInfoParser;', '')
    sold = sold.replace('NationShopSourceGoodsParser shopGoodsInfoParser = Parsers.Instance.NationShopSourceGoodsParser;', '')
    sold = sold.replace('Parsers.Instance.NationShopSourceLevelParser.GetLevelInfos(', 'Scope.Tables.GetLevelInfos(')
    sold = sold.replace('ShopInfo shopInfo = shopInfoParser.Get(', 'NationShopSourceShop shopInfo = Scope.Tables.GetShop(')
    sold = sold.replace('shopGoodsInfoParser.Get(', 'Scope.Tables.GetGoods(').replace('IsNationShopSourceGoodsSoldOut(', 'IsShopGoodsInfoSoldOut(')
    stock = methods[signatures[4]].replace('Player player', 'INationShopSourcePlayer player').replace('ShopGoodsInfo goodsInfo', 'NationShopSourceGoods goodsInfo')
    cache = methods[signatures[1]].replace('private static void EnsureVisibleBuffer(Player player', 'internal void EnsureVisibleBuffer(INationShopSourcePlayer player')
    cache = cache.replace('Time.frameCount', 'Frame()').replace('sVisibleBuffer', 'Visible')
    cache = cache.replace('!ItemSourceDataManager.Instance.TryGetAgent(ItemSourceType.NationShop, out IItemSourceNationShopAgent agent) || !agent.TryGetOrderedSources(itemId, out var sources)', '!TryGetOrderedSources(itemId, out var sources)')
    cache = cache.replace('Parsers.GameSettings.NationShopItemSourceMaxShowCount', 'MaxShowCount').replace('NationShopItemSourceData', 'NationShopSourceData')
    stock_path = code / 'PlayerShopExt.cs'
    runtime_stock = original_method(stock_path.read_text('utf-8-sig'), 'public static bool IsShopGoodsSoldOut(')
    methods['public static bool IsShopGoodsSoldOut('] = runtime_stock
    runtime_stock = runtime_stock.replace('public static bool IsShopGoodsSoldOut(this Player player, PlayerShopGoodsDataWrap shopData)',
        'public static bool IsSoldOut(INationShopSourcePlayer player, NationShopSourceRuntimeGoods shopData)')
    runtime_stock = runtime_stock.replace('player.GetShopGoodsTotalBuyCount(shopData)', 'player.PlayerShop.GetShopGoodsTotalBuyCount(shopData)')
    body = '''using System; using System.Collections.Generic;
namespace Zjcs.Official.ItemSources {
public sealed class NationShopSourceData {
    public readonly int ItemId, MapClass, LoEntityId, ShopLevelGroupId;
    internal readonly NationShopSourceScope Scope;
    public NationShopSourceData(int itemId,int map,int entity,int group,NationShopSourceScope scope) {
        ItemId=itemId; MapClass=map; LoEntityId=entity; ShopLevelGroupId=group;
        Scope=scope??throw new ArgumentNullException(nameof(scope));
    }
'''+ '\n'.join((hide, accessible, sold, stock)) + '''
}
public sealed class NationShopSourceScope {
    internal readonly INationShopSourceTables Tables;
    internal readonly HashSet<NationShopSourceData> Visible=new HashSet<NationShopSourceData>();
    readonly Func<int> Frame;
    readonly int MaxShowCount;
    readonly Func<int,IReadOnlyList<NationShopSourceData>> Ordered;
    int sVisibleCacheFrame=-1, sVisibleCacheItemId=int.MinValue;
    public NationShopSourceScope(INationShopSourceTables tables,int max,Func<int> frame,Func<int,IReadOnlyList<NationShopSourceData>> ordered) {
        Tables=tables??throw new ArgumentNullException(nameof(tables)); MaxShowCount=max;
        Frame=frame??throw new ArgumentNullException(nameof(frame)); Ordered=ordered??throw new ArgumentNullException(nameof(ordered));
    }
    bool TryGetOrderedSources(int item,out IReadOnlyList<NationShopSourceData> sources) {
        sources=Ordered(item); return sources!=null&&sources.Count>0;
    }
'''+cache+'\n}\npublic static class NationShopSourceStock {\n'+runtime_stock+'\n}\n}\n'
    if any(token in body for token in ('Parsers.', 'Time.', 'ItemSourceDataManager.', 'ShopInfoParser', 'NationShopSourceGoodsParser')):
        raise ValueError('Unbound original merchant-source owner')
    inputs = source.verify_code_files([code / 'NationShopItemSourceData.cs', code / 'ItemSourceData.cs', stock_path])
    for path in (Path(__file__), DEST.with_name('NationShopSourcePorts.cs'), DEST.with_name('NationShopSourcePorts.cs.meta'),
        ROOT / 'scripts/fixtures/cooking_merchant_sources_validation.cs',
        ROOT / 'unity/Assets/Game/Runtime/Offline/CookingUI/OfflineCookingMerchantSources.cs',
        ROOT / 'unity/Assets/Game/Runtime/Offline/Commerce/OfflineCommerceSession.cs',
        ROOT / 'unity/Assets/Game/Runtime/Offline/Commerce/OfflineNationShopService.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    raw = body.encode(); meta = ('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:nation-shop-source-data').hex+'\n').encode()
    outputs = {DEST:raw, Path(str(DEST)+'.meta'):meta}
    record = dict(manifest=source.version, inputs=inputs,
        methods={key:hashlib.sha256(value.encode()).hexdigest() for key,value in methods.items()},
        outputs={path.relative_to(ROOT).as_posix():hashlib.sha256(value).hexdigest() for path,value in outputs.items()},
        adaptations=['Explicit parser/player/frame owners replace original globals; original stock precedence, query ordering, short circuits and per-frame/per-item visibility cache remain.',
                     'The source owner scopes the shared visible buffer to one role lifecycle; row identity is preserved across repeated native detail queries.'],
        scope='Original merchant source visibility and stock rules; actual saved-player adapter and native source navigation are separate owners.')
    outputs[RECEIPT]=(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
    return outputs


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    prior=json.loads(RECEIPT.read_bytes()).get('outputs',{}) if RECEIPT.is_file() else {}
    for path,raw in build().items():
        if args.check:
            if not path.is_file() or path.read_bytes()!=raw:raise ValueError('Original merchant source rules differ: '+str(path))
        else:
            if path!=RECEIPT and path.is_file() and path.read_bytes()!=raw and hashlib.sha256(path.read_bytes()).hexdigest()!=prior.get(path.relative_to(ROOT).as_posix()):raise ValueError('Preserve another merchant source change: '+str(path))
            path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    print('Verified original merchant source visibility rules',flush=True)
