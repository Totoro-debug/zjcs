"""Prepare the shared condition adapter and native-window validation overlay."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT

CATALOG = 'unity/Assets/Game/Runtime/Offline/HomeUI/OfficialCurrentHomeRuleAssetCatalog.cs'
HUD = 'unity/Assets/Game/Runtime/Presentation/Home/HomeHudView.NativeCurrency.cs'
FIXTURE = 'scripts/fixtures/home_currency_windows_native_validation.cs'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def replace_once(text, before, after):
    assert text.count(before) == 1, before
    return text.replace(before, after)


def prepare(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    plan = json.loads((work / 'home-currency-plan.json').read_bytes())
    for path, expected in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == expected, path
    source = {path: (ROOT / path).read_bytes() for path in (CATALOG, HUD, FIXTURE)}
    catalog = source[CATALOG].decode('utf8').replace('\r\n', '\n')
    catalog = replace_once(catalog,
        '        private static object Value(JToken token)',
        '        public static Dictionary<string,object> ParseCondition(JObject node)\n'
        '            => Value(node ?? throw new ArgumentNullException(nameof(node))) as Dictionary<string,object>\n'
        '                ?? throw new FormatException("Home condition must be an object.");\n\n'
        '        private static object Value(JToken token)')
    hud = source[HUD].decode('utf8').replace('\r\n', '\n')
    hud = replace_once(hud, '(node, save) => conditions.IsMet(node.ToObject<Dictionary<string, object>>(),',
        '(node, save) => rules.IsMet(OfficialCurrentHomeRuleAssetCatalog.ParseCondition(node),')
    hud = replace_once(hud, 'node => conditions.IsMet(node.ToObject<Dictionary<string, object>>(), conditionPlayer),',
        'node => rules.IsMet(OfficialCurrentHomeRuleAssetCatalog.ParseCondition(node), conditionPlayer),')
    fixture = source[FIXTURE].decode('utf8').replace('\r\n', '\n')
    fixture = replace_once(fixture,
        '        moneyQuickBuy=new OfflineHomeMoneyQuickBuy(profile,assets,assets.CreateLocalQuickBuyCalendar(),\n'
        '            (node,save)=>conditions.IsMet(node.ToObject<Dictionary<string,object>>(),new OfflineHomeConditionPlayer(configuration,()=>save,_=>false)),',
        '        var rules=configuration.CreateConditions(conditions);\n'
        '        moneyQuickBuy=new OfflineHomeMoneyQuickBuy(profile,assets,assets.CreateLocalQuickBuyCalendar(),\n'
        '            (node,save)=>rules.IsMet(OfficialCurrentHomeRuleAssetCatalog.ParseCondition(node),new OfflineHomeConditionPlayer(configuration,()=>save,_=>false)),')
    fixture = replace_once(fixture,
        '        quickCounterTime=new DateTime(2026,11,9,0,0,0,DateTimeKind.Utc);\n'
        '        long money=profile.InventoryCount(1),diamonds=profile.InventoryCount(2);',
        '        before=File.ReadAllText(path);Require(!moneyQuickBuy.Buy("map-not-met",1).IsApplied&&File.ReadAllText(path)==before,"current composite condition rejects level-ten purchase without map 11");\n'
        '        foreach(int id in new[]{1,100,101,102,103})Require(!rules.IsMet(OfficialCurrentHomeRuleAssetCatalog.ParseCondition((JObject)assets.QuickBuyRow(id)["Condition"]),new OfflineHomeConditionPlayer(configuration,()=>profile.Save,_=>false)),"each changed quick-buy entry remains locked without map 11: "+id);\n'
        '        Require(profile.ApplyInventoryTransaction("quick-buy-fixture-map:"+Guid.NewGuid().ToString("N"),save=>save.Player.UnlockedMapClassIds.Add(11)).IsApplied,"unlock map 11 for current composite purchase condition");\n'
        '        foreach(int id in new[]{1,100,101,102,103})Require(rules.IsMet(OfficialCurrentHomeRuleAssetCatalog.ParseCondition((JObject)assets.QuickBuyRow(id)["Condition"]),new OfflineHomeConditionPlayer(configuration,()=>profile.Save,_=>false)),"each changed quick-buy entry unlocks with map 11 and level 10: "+id);\n'
        '        quickCounterTime=new DateTime(2026,11,9,0,0,0,DateTimeKind.Utc);\n'
        '        long money=profile.InventoryCount(1),diamonds=profile.InventoryCount(2);')
    fixture = replace_once(fixture,
        'node=>partnerConditions.IsMet(node.ToObject<Dictionary<string,object>>(),conditionPlayer),',
        'node=>homeConditions.IsMet(OfficialCurrentHomeRuleAssetCatalog.ParseCondition(node),conditionPlayer),')
    # Seed the overflow boundary directly in the isolated profile: an enormous
    # Grant would itself overflow the independently maintained acquisition total.
    fixture = replace_once(fixture,
        'long heldMoney=profile.InventoryCount(1);SetBalance(1,long.MaxValue);committed=File.ReadAllText(path);',
        'long heldMoney=profile.InventoryCount(1);Require(profile.ApplyInventoryTransaction("overflow-boundary:"+Guid.NewGuid().ToString("N"),save=>save.Player.Inventory.Single(row=>row.ItemId==1).Count=long.MaxValue).IsApplied,"seed isolated balance boundary");committed=File.ReadAllText(path);')
    fixture = replace_once(fixture,
        'SetBalance(1,heldMoney);SetBalance(1,money);SetBalance(2,diamonds);',
        'Require(profile.ApplyInventoryTransaction("overflow-boundary-restore:"+Guid.NewGuid().ToString("N"),save=>save.Player.Inventory.Single(row=>row.ItemId==1).Count=heldMoney).IsApplied,"restore isolated balance boundary");SetBalance(1,money);SetBalance(2,diamonds);')
    # MePlayerItemUI.UpdateCount renders current count first and limit second.
    fixture = replace_once(fixture, '.Contains("300/"),"original stamina handler',
        '.EndsWith("/300"),"original stamina handler')
    # The purchase exercise now opens map 11. Restore the locked-map state before
    # the existing native top-bar visibility test, then use its own unlock step.
    fixture = replace_once(fixture,
        '        topBar.Root.SetActive(true);yield return null;var homeItems=topBar.Root.GetComponentsInChildren<MePlayerItemUI>();',
        '        Require(profile.ApplyInventoryTransaction("home-actions-lock-map:"+Guid.NewGuid().ToString("N"),save=>save.Player.UnlockedMapClassIds.Remove(11)).IsApplied,"prepare locked map for native currency controls");\n'
        '        topBar.Root.SetActive(true);yield return null;var homeItems=topBar.Root.GetComponentsInChildren<MePlayerItemUI>();')
    fixture = replace_once(fixture,
        'homeItems.Length==3&&Field<Button>(homeItems[0],"mAddBtn").gameObject.activeSelf',
        'homeItems.Length==3&&!Field<Button>(homeItems[0],"mAddBtn").gameObject.activeSelf')
    fixture = replace_once(fixture,
        '"actual level-ten money condition and locked-map payment condition control original home plus buttons"',
        '"current composite money condition and locked-map payment condition hide original home plus buttons"')
    out = work / 'candidate-code'
    assert not out.exists()
    outputs = {}
    for name, text in ((CATALOG, catalog), (HUD, hud), (FIXTURE, fixture)):
        raw = text.encode('utf8')
        if b'\r\n' in source[name]: raw = raw.replace(b'\n', b'\r\n')
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        outputs[name] = dict(before=sha(source[name]), sha256=sha(raw))
    receipt = dict(plan_sha256=sha((work / 'home-currency-plan.json').read_bytes()), outputs=outputs,
        note='Candidate only; native Unity purchase, original pointer controls and isolated profile restoration must pass before installation.')
    (work / 'home-currency-code-overlay.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf8')
    print('Prepared the current-condition adapter and native purchase fixture without changing the shared project.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work)
