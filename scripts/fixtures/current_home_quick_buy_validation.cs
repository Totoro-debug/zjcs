using System;
using System.Collections;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeCurrencyWindowsUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.Progression;

public static partial class HomeCurrencyWindowsNativeValidation
{
    static partial void AdditionalResult(ref string message) => message="CURRENT_HOME_QUICK_BUY_PASSED";
}
public sealed partial class HomeCurrencyWindowsNativeRunner
{
    partial void SelectAdditionalExercise(ref IEnumerator exercise) => exercise=CheckCurrentQuickBuy();
    IEnumerator CheckCurrentQuickBuy()
    {
        InitializeExchangeProfile();
        quickCounterTime=DateTime.UtcNow;
        var calendar=assets.CreateLocalQuickBuyCalendar();
        profileQuickCounters=new OfflineHomeQuickBuyCounters(calendar);
        windowPlayer=new OfflineHomeCurrencyWindowPlayer(profile,profilePlayer,profileQuickCounters,
            (id,count)=>new ItemData(id,new IconInfo(assets.ItemRow(id)),count),IsBanCostItem,()=>quickCounterTime);
        var configuration=OfficialCurrentHomeRuleAssetCatalog.LoadDefault();
        var rules=configuration.CreateConditions(OfficialPartnerAssetCatalog.LoadDefault().Conditions);
        moneyQuickBuy=new OfflineHomeMoneyQuickBuy(profile,assets,calendar,
            (node,save)=>rules.IsMet(OfficialCurrentHomeRuleAssetCatalog.ParseCondition(node),new OfflineHomeConditionPlayer(configuration,()=>save,_=>false)),(_,id)=>banCost,()=>quickCounterTime);
        var nativeServices=new OfflineHomeCurrencyWindowServices(assets,windowPlayer,profilePlayer,moneyQuickBuy,exchange,this,kind=>kind+":"+Guid.NewGuid().ToString("N"));
        windows.Dispose();
        windows=new OfflineHomeCurrencyWindows(new OfflineHomeCurrencyWindowBindings{Canvas=canvas,CoroutineHost=this,TopBar=topBar.Manager,BlurMaskPrefab=OfficialPartnerFriendshipWindowAssetCatalog.LoadDefault().BlurMaskPrefab,BlurManager=this,Fonts=fonts,Screen=screen,Icons=this,PostSound=Post},new OfflineHomeCurrencyImageServices(nativeServices,assets.images),assets);
        nativeServices.AttachWindows(windows);windows.WindowClosed+=root=>{if(root==active)active=null;};
        Require(OfflineQuickBuyProgress.IsValid(JsonUtility.FromJson<OfflineQuickBuyProgress>("{\"Counters\":[]}")),"historical save without unlocked groups remains readable");
        var group=assets.QuickBuyGroups.GetGroup(110);
        Require(group!=null&&group.NormalItemId==110&&group.EnhancedItemId==105&&group.UnlockBuyCount==500&&group.DailyMaxBuyCount==900,"current native group loaded");
        string path=slots.GetProgressPath(profileSlot),initial=File.ReadAllText(path);
        Require(!moneyQuickBuy.BuyItem("locked",105,1).IsApplied&&File.ReadAllText(path)==initial,"locked enhanced purchase writes nothing");
        Require(profile.ApplyInventoryTransaction("current-quick-buy-fixture",save=>{
            save.Player.Level=10;save.Player.UnlockedMapClassIds.Add(11);
            Require(OfflineInventoryOperations.Grant(save.Player,4004,1,0).IsApplied,"original group item condition seed");
            Require(OfflineInventoryOperations.Grant(save.Player,2,2000000,0).IsApplied,"isolated purchase funding");
        }).IsApplied,"prepare isolated current purchase state");profilePlayer.SynchronizeCommittedPlayer();
        yield return Open(windows.ShowQuickBuy(1).gameObject);
        var dialog=active.GetComponent<QuickBuyDialog>();
        var options=Field<QuickBuyItemOptions>(dialog,"mItemOptions");
        Require(!Field<GameObject>(options,"mEnhancedItemGo").activeSelf,"ungrouped money window keeps one icon");
        var cost=Field<PlayerCostMoneyContent>(dialog,"mCostMoneyContent");long money=profile.InventoryCount(1),diamonds=profile.InventoryCount(2);
        long award=assets.QuickBuy(1).GetAwardItemCount(Level,SubRank),price=cost.CostItemCount;
        Click(cost.Btn);yield return WaitClosed();Require(profile.InventoryCount(1)==money+award&&profile.InventoryCount(2)==diamonds-price,"existing native money flow commits original price and award");
        yield return Open(windows.ShowQuickBuy(110).gameObject);dialog=active.GetComponent<QuickBuyDialog>();options=Field<QuickBuyItemOptions>(dialog,"mItemOptions");
        Require(!Field<GameObject>(options,"mEnhancedItemGo").activeSelf&&Field<Zjcs.Official.HomeCountControlsUI.SetCountSlider>(dialog,"mSetCountSlider").Slider.maxValue==500,"locked group exposes normal option with unlock threshold cap");
        Capture("current-quick-buy-locked.png");Click(Field<Button>(dialog,"mCancelBtn"));yield return WaitClosed();
        Require(moneyQuickBuy.BuyItem("normal-497",110,497).IsApplied,"shared formal normal purchase");
        var wishes=WishRuntimeCatalog.Parse(UnityEditor.AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Game/Resources/Wishes/wishes-runtime.json").text);
        var wish=new OfflineWishService(profile,wishes){QuickBuyOperations=new OfflineWishQuickBuyOperations(profile,assets)};
        long funded=profile.InventoryCount(2);SetBalance(2,0);
        var unfunded=wish.QuickBuy(110,1,new DateTimeOffset(quickCounterTime).ToUnixTimeSeconds(),"wish-no-currency");
        Require(unfunded.Code==WishResultCode.InsufficientItems&&unfunded.Message=="货币不足","wish entry preserves its existing Chinese insufficient-currency prompt");SetBalance(2,funded);
        long unix=new DateTimeOffset(quickCounterTime).ToUnixTimeSeconds();
        Require(wish.QuickBuy(110,2,unix,"current-wish-buy").IsApplied,"wish entry uses common purchase transaction");
        string committed=File.ReadAllText(path);Require(wish.QuickBuy(110,2,unix,"current-wish-buy").Code==WishResultCode.Unchanged&&File.ReadAllText(path)==committed,"wish receipt remains idempotent without namespace changes");
        profilePlayer.SynchronizeCommittedPlayer();
        yield return Open(windows.ShowQuickBuy(110).gameObject);dialog=active.GetComponent<QuickBuyDialog>();
        Click(Field<PlayerCostMoneyContent>(dialog,"mCostMoneyContent").Btn);yield return WaitClosed();
        Require(profile.Save.Player.QuickBuy.UnlockedGroups.Contains(group.Id)&&profileQuickCounters.GetBuyCount(profile.Save.Player,110,EQuickBuyRefreshType.Daily,quickCounterTime)==500,"native purchase unlocks enhanced group at combined shared count");
        yield return Open(windows.ShowQuickBuy(110).gameObject);dialog=active.GetComponent<QuickBuyDialog>();options=Field<QuickBuyItemOptions>(dialog,"mItemOptions");
        Require(Field<GameObject>(options,"mEnhancedItemGo").activeSelf,"unlocked native second option");
        var enhanced=options.GetComponentsInChildren<ItemIcon>().Single(icon=>icon.myInfo.ClassId==105);
        Click(enhanced.GetComponentInChildren<Button>());yield return null;
        Require(Field<int>(dialog,"mItemId")==105&&Field<PlayerCostMoneyContent>(dialog,"mCostMoneyContent").CostItemCount==1000,"native pointer selects enhanced price and item");
        Capture("current-quick-buy-enhanced.png");Click(Field<PlayerCostMoneyContent>(dialog,"mCostMoneyContent").Btn);yield return WaitClosed();
        Require(profile.InventoryCount(105)==1&&assets.QuickBuyGroups.GetBought(profileQuickCounters.Read(profile.Save.Player.QuickBuy),group,quickCounterTime)==501,"native enhanced purchase shares daily total");
        committed=File.ReadAllText(path);
        using(var locked=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read))Require(!moneyQuickBuy.BuyItem("disk-retry",105,1).IsApplied,"disk failure rejects group purchase");
        Require(File.ReadAllText(path)==committed&&profile.InventoryCount(105)==1,"disk failure preserves inventory and group counters");
        Require(moneyQuickBuy.BuyItem("disk-retry",105,1).IsApplied,"failed group receipt can retry");
        Require(moneyQuickBuy.BuyItem("finish-cap",110,398).IsApplied,"normal and enhanced purchase counts reach daily total 900");
        var wishCapped=wish.QuickBuy(110,1,unix,"wish-over-cap");
        Require(wishCapped.Code==WishResultCode.DailyLimit&&wishCapped.Message==assets.Text("QUICK_BUY_DAILY_LIMIT"),"wish entry displays original daily-limit text");
        committed=File.ReadAllText(path);Require(!moneyQuickBuy.BuyItem("over-cap",105,1).IsApplied&&!moneyQuickBuy.BuyItem("over-cap-normal",110,1).IsApplied&&File.ReadAllText(path)==committed,"both options reject shared daily excess without writes");
        yield return Open(windows.ShowQuickBuy(110).gameObject);dialog=active.GetComponent<QuickBuyDialog>();
        Require(Field<Zjcs.Official.HomeCountControlsUI.SetCountSlider>(dialog,"mSetCountSlider").CurrentCount==0&&!Field<Zjcs.Official.HomeCountControlsUI.SetCountSlider>(dialog,"mSetCountSlider").Slider.interactable&&Field<long>(dialog,"mCurrentValue")==0,"native exhausted group clamps quantity to zero");Capture("current-quick-buy-daily-cap.png");
        Click(Field<PlayerCostMoneyContent>(dialog,"mCostMoneyContent").Btn);yield return null;
        Require(active&&File.ReadAllText(path)==committed&&calls.Contains("message:"+assets.Text("QUICK_BUY_DAILY_LIMIT")),"native exhausted confirm reports the original daily-limit message without writing or closing");
        quickCounterTime=quickCounterTime.AddDays(1);day?.Invoke(null);yield return null;
        Require(Field<QuickBuyItemOptions>(dialog,"mItemOptions").GetComponentsInChildren<ItemIcon>().Length==2&&Field<Zjcs.Official.HomeCountControlsUI.SetCountSlider>(dialog,"mSetCountSlider").Slider.maxValue==900,"day reset keeps unlock and restores shared capacity");Capture("current-quick-buy-next-day.png");
        Click(Field<Button>(dialog,"mCancelBtn"));yield return WaitClosed();
        Require(moneyQuickBuy.BuyItem("next-day-enhanced",105,1).IsApplied,"next day enhanced purchase remains unlocked");
        var restored=OfflineMainlineProgressSession.OpenCharacter(slots,profileSlot);
        Require(restored.Save.Player.QuickBuy.UnlockedGroups.Contains(group.Id)&&profileQuickCounters.GetBuyCount(restored.Save.Player,105,EQuickBuyRefreshType.Daily,quickCounterTime)==1,"group state and refreshed counters survive disk restore");
        var disabled=new HomeQuickBuyLimitRules(new[]{group},1);var data=profileQuickCounters.Read(restored.Save.Player.QuickBuy);
        Require(disabled.GetRefreshType(assets.QuickBuy(110))==assets.QuickBuy(110).RefreshType&&disabled.GetRemaining(data,110,quickCounterTime)==long.MaxValue&&disabled.CheckPurchase(data,105,1,quickCounterTime)==24201,"original disabled-region branches preserved");
        nativeServices.Dispose();windowPlayer.Dispose();profilePlayer.Dispose();
        Require(borrowedIcons==0&&subscribers==0&&day==null&&increase==null,"current native options release icons and subscriptions");
    }
}
