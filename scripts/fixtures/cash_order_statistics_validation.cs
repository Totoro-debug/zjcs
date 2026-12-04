using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;

[InitializeOnLoad]
public static class CashOrderStatisticsValidation
{
    const string Active = "CashOrderStatisticsValidation.Active";
    static int checks, errors;
    [Serializable] sealed class Result { public bool passed; public int checks; public string error; }
    static CashOrderStatisticsValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state != PlayModeStateChange.EnteredPlayMode || !SessionState.GetBool(Active,false)) return;
            AudioListener.volume=0; Application.runInBackground=true;
            Application.logMessageReceived += OnLog;
            Exception failure=null;
            try { Check(); } catch(Exception error) { failure=error; }
            Application.logMessageReceived -= OnLog;
            if(failure==null&&errors>0)failure=new InvalidOperationException("Unexpected Unity errors: "+errors);
            SessionState.SetBool(Active,false);
            File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"cash-order-result.json"),
                JsonUtility.ToJson(new Result{passed=failure==null,checks=checks,error=failure?.ToString()},true));
            if(failure!=null) Debug.LogException(failure);
            EditorApplication.Exit(failure==null?0:1);
        };
    }
    static void OnLog(string message,string stack,LogType type)
    { if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++; }
    public static void Run()
    {
        string project=Environment.GetEnvironmentVariable("ZJCS_CASH_ORDER_PROJECT");
        if(string.IsNullOrEmpty(project)||Path.GetFullPath(Application.dataPath)!=Path.Combine(Path.GetFullPath(project),"Assets"))
            throw new InvalidOperationException("Use the independent validation project.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        SessionState.SetBool(Active,true); EditorApplication.EnterPlaymode();
    }
    static void Require(bool condition,string message)
    { if(!condition)throw new InvalidOperationException(message);Debug.Log("CASH_ORDER_CHECK("+(++checks)+"): "+message); }
    static long Amount(OfflineCommerceState state,int itemId) => state.Inventory.Where(row=>row.ItemId==itemId).Sum(row=>row.Count);
    static CommercePurchaseRequest Request(CommerceOffer offer,CommercePaymentMethod method) => new CommercePurchaseRequest {
        Kind=offer.Kind,Id=offer.Id,GroupId=offer.GroupId,ExpectedPeriod=offer.Period,ExpectedBought=offer.Bought,
        ExpectedMoneyCostId=offer.MoneyCostId,ExpectedVoucherCost=offer.VoucherCost,ExpectedRewards=offer.Rewards,PaymentMethod=method};
    static CommerceOffer Offer() => new CommerceOffer {Kind="direct",Id=1,MoneyCostId=601,VoucherCost=6,Limit=100,
        PurchaseKey="direct:1",CashRechargeValue=6,AccumulatedValue=6,Rewards=new Dictionary<int,long>{{900,1}}};
    static void CheckRules()
    {
        var state=new OfflineCommerceState();var offer=Offer();int persists=0;
        Func<OfflineCommerceState,CommercePurchaseRequest,CommerceOffer> quote=(_,__)=>offer;
        var request=Request(offer,CommercePaymentMethod.CashConfirmation);
        string before=JsonUtility.ToJson(state);
        var failure=OfflineCommerceTransaction.Purchase(state,request,100,quote,candidate=>{
            persists++;Require(candidate.CashRechargeValue==6,"Cash and inventory reach the same persistence candidate");return false;});
        Require(failure.Code==CommerceTransactionCode.PersistenceFailed&&JsonUtility.ToJson(state)==before&&persists==1,"Failed persistence leaves the entire cash/inventory state unchanged");
        var success=OfflineCommerceTransaction.Purchase(state,request,100,quote,_=>true);
        Require(success.Code==CommerceTransactionCode.Applied&&state.CashRechargeValue==6,"Only a successful cash commit increments the ledger");
        var clone=state.Clone();clone.CashRechargeValue=19;
        Require(state.CashRechargeValue==6&&clone.CashRechargeValue==19,"Candidate clones keep their own cash totals");
        state.CashRechargeValue=long.MaxValue;before=JsonUtility.ToJson(state);persists=0;
        var overflow=OfflineCommerceTransaction.Purchase(state,request,100,quote,_=>{persists++;return true;});
        Require(overflow.Code==CommerceTransactionCode.InvalidRewards&&persists==0&&JsonUtility.ToJson(state)==before,"Cash overflow rejects the purchase before persistence");
        state.CashRechargeValue=-1;
        Require(!OfflineCommerceState.IsValid(state),"Negative saved cash statistics are invalid");
        offer.CashRechargeValue=-1;
        Require(!offer.IsValid(),"Negative cash prices are rejected by the common transaction");
        var first=new OfflineCommerceState();before=JsonUtility.ToJson(first);
        var failedFirst=OfflineCommerceTransaction.ActivateFirstPurchase(first,601,6,_=>false,6);
        Require(failedFirst.Code==CommerceTransactionCode.PersistenceFailed&&JsonUtility.ToJson(first)==before,"First-purchase cash statistics roll back with its activation");
    }
    static void Check()
    {
        Require(CashOrderTransactionChecks.Run()=="CASH_ORDER_TRANSACTIONS_PASSED: 52","Common cash transaction checks pass in actual Unity");
        CheckRules();
        string saves=Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"saves");
        var creation=Zjcs.Offline.CharacterCreation.CharacterCreationOfflineService.OpenDefault(saves);
        string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);draft.name="现金统计测试";
        Require(creation.TryCreateCharacter(slot,draft,out string error),"Create an actual isolated character: "+error);
        Require(creation.TrySetInitialWeapon(slot,Zjcs.Offline.CharacterCreation.CharacterCreationOfflineService.SwordInitialWeaponType,out error),"Persist the original starting weapon: "+error);
        var slots=new ProfileSlotCatalog(saves);var profile=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
        var old=new OfflineCommerceState {AccumulatedValue=999};old.PaidOrders.Add(new CommerceCounter{Key="601",Count=77});
        string legacy=JsonUtility.ToJson(new OfflineCommerceSave{State=old}).Replace(",\"CashRechargeValue\":0","").Replace("\"CashRechargeValue\":0,","")
            .Replace(",\"RebateClaimedItems\":[]","").Replace("\"RebateClaimedItems\":[],","");
        Require(!legacy.Contains("CashRechargeValue")&&!legacy.Contains("RebateClaimedItems"),"Prepare a real legacy ledger without the new cash or extra-item fields");
        Require(profile.ApplyCharacterMutation(player=>player.CommerceStateJson=legacy,"cash-legacy-ledger").IsApplied,"Commit isolated legacy history through the profile owner");
        var now=new DateTime(2026,12,4,12,0,0,DateTimeKind.Local);
        var session=OfflineCommerceSession.Open(slots,slot,now,profile);
        Require(session.State.CashRechargeValue==0&&session.State.AccumulatedValue==999&&session.State.PaidOrders.Single().Count==77,"Legacy paid counters and 星眷 do not reconstruct cash history");
        var catalog=OfficialCommerceCatalogView.LoadDefault();int voucher=catalog.Data.settings.voucherItemId;
        var offers=new OfflineCommerceOffers(catalog,voucher,session);
        var direct=catalog.Data.directPay.First();var directCost=catalog.MoneyCost(direct.moneyCostId);
        var initial=offers.Quote("direct",direct.id,0);
        Require(initial.CashRechargeValue==(long)directCost.currencyCost,"Authoritative quote binds the actual cash price");
        Require(offers.Purchase(initial,CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied,"Complete a real direct-pay cash order");
        long expected=(long)directCost.currencyCost;
        Require(session.State.CashRechargeValue==expected,"Direct cash order saves its cash statistics");
        double stars=session.State.AccumulatedValue;
        var voucherProduct=catalog.Data.vouchers.First(row=>catalog.MoneyCost(row.moneyCostId).voucherCost>=directCost.voucherCost);
        var voucherCost=catalog.MoneyCost(voucherProduct.moneyCostId);
        Require(offers.Purchase(offers.Quote("voucher",voucherProduct.id,0),CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied,"Purchase real vouchers with simulated cash");
        expected+=(long)voucherCost.currencyCost;
        Require(session.State.CashRechargeValue==expected&&session.State.AccumulatedValue==stars,"Voucher acquisition counts cash while retaining original 星眷 behavior");
        Require(offers.Purchase(offers.Quote("direct",direct.id,0),CommercePaymentMethod.Voucher).Code==CommerceTransactionCode.Applied,"Spend the actual purchased vouchers");
        Require(session.State.CashRechargeValue==expected&&session.State.AccumulatedValue==stars+directCost.startValue,"Voucher spending increments 星眷 without incrementing cash");
        var card=catalog.Data.periodicCards.First();var cardCost=catalog.MoneyCost(card.moneyCostId);
        // Consume any remaining test vouchers through the real inventory owner so the next order uses cash.
        long remaining=profile.Save.Player.Inventory.Where(row=>row.ItemId==voucher).Sum(row=>row.Count);
        if(remaining>0)Require(profile.ApplyInventoryTransaction("cash-test-consume-vouchers",save=>{
            var result=OfflineInventoryOperations.Consume(save.Player,voucher,remaining,new DateTimeOffset(now).ToUnixTimeSeconds());
            if(!result.IsApplied)throw new InvalidOperationException("Could not consume isolated vouchers.");}).IsApplied,"Prepare cash payment through the real inventory owner");
        session.Advance(now);offers=new OfflineCommerceOffers(catalog,voucher,session);
        Require(offers.Purchase(offers.Quote("periodic",card.id,0),CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied,"Complete the separate periodic-card cash path");
        expected+=(long)cardCost.currencyCost;
        Require(session.State.CashRechargeValue==expected,"Periodic-card activation includes cash statistics in its mutation");
        Require(offers.ActivateFirstPurchase().Code==CommerceTransactionCode.Applied,"Complete the separate first-purchase cash path");
        expected+=(long)catalog.MoneyCost(catalog.Data.settings.firstPurchaseMoneyCostId).currencyCost;
        Require(session.State.CashRechargeValue==expected,"First-purchase activation saves its actual cash price");
        Require(offers.ActivateFirstPurchase().Code==CommerceTransactionCode.SoldOut&&session.State.CashRechargeValue==expected,"Repeated first-purchase activation does not count another order");
        string path=(string)typeof(OfflineMainlineProgressSession).GetField("savePath",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(profile);
        byte[] saved=File.ReadAllBytes(path);string stateBefore=JsonUtility.ToJson(session.State);
        using(var locked=File.Open(path,FileMode.Open,FileAccess.Read,FileShare.Read))
        {
            var rejected=offers.Purchase(offers.Quote("direct",direct.id,0),CommercePaymentMethod.CashConfirmation);
            Require(rejected.Code==CommerceTransactionCode.PersistenceFailed,"Real profile write failure rejects the cash order");
            Require(JsonUtility.ToJson(session.State)==stateBefore&&File.ReadAllBytes(path).SequenceEqual(saved),"Write failure preserves cash statistics, inventory and actual saved bytes");
        }
        var reloaded=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
        var cold=OfflineCommerceSession.Open(slots,slot,now,reloaded);
        Require(cold.State.CashRechargeValue==expected,"Cold profile reopen restores the committed cash total");
        Require(cold.State.AccumulatedValue==session.State.AccumulatedValue,"Cold reopen preserves the independent 星眷 total");
        var otherProfile=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
        var other=OfflineCommerceSession.Open(slots,slot,now,otherProfile);
        var coldOffers=new OfflineCommerceOffers(catalog,voucher,cold);
        var otherOffers=new OfflineCommerceOffers(catalog,voucher,other);
        var firstQuote=coldOffers.Quote("direct",direct.id,0);
        var secondQuote=otherOffers.Quote("direct",direct.id,0);
        double previousStars=other.State.AccumulatedValue;
        Require(coldOffers.Purchase(firstQuote,CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied,"The first real cash session commits its order");
        saved=File.ReadAllBytes(path);
        Require(otherOffers.Purchase(secondQuote,CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.StaleQuote
            &&File.ReadAllBytes(path).SequenceEqual(saved),"Another real session refreshes and rejects its obsolete quote without a save or award");
        Require(otherOffers.Purchase(otherOffers.Quote("direct",direct.id,0),CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied,
            "The refreshed real cash session commits a newly confirmed order");
        expected+=2*(long)directCost.currencyCost;
        Require(other.State.CashRechargeValue==expected,"A stale commerce session merges only its cash increment into the latest profile");
        Require(other.State.Bought.Single(row=>row.Key==secondQuote.PurchaseKey).Count==secondQuote.Bought+2
            &&other.State.AccumulatedValue==previousStars+2*directCost.startValue,
            "Concurrent real orders retain both purchase counters and 星眷 increments; actual bought="
            +other.State.Bought.Single(row=>row.Key==secondQuote.PurchaseKey).Count+", stars="+other.State.AccumulatedValue);
        Require(cold.Advance(now)&&cold.State.CashRechargeValue==expected,"Reconciliation refreshes cash statistics without counting another order");
        otherProfile.Reload();
        Require(OfflineCommerceSession.ReadCashRechargeValue(otherProfile.Save.Player)==expected,"The shared read boundary uses the latest embedded ledger");
        var rebateRules=OfflineCashRebateRules.LoadDefault();
        int cumulative=rebateRules.CurrentVoucher(expected);
        Require(cumulative>0,"The selected native rebate bands calculate the saved cash total");
        saved=File.ReadAllBytes(path);stateBefore=JsonUtility.ToJson(other.State);
        using(var locked=File.Open(path,FileMode.Open,FileAccess.Read,FileShare.Read))
        {
            var rejected=OfflineCommerceTransaction.ClaimCashRebate(other.State,voucher,cumulative,other.Persist);
            Require(rejected.Code==CommerceTransactionCode.PersistenceFailed,"A real profile write lock rejects the rebate claim");
            Require(JsonUtility.ToJson(other.State)==stateBefore&&File.ReadAllBytes(path).SequenceEqual(saved),"A failed rebate claim preserves inventory, claimed marker and durable bytes");
        }
        long vouchersBefore=Amount(other.State,voucher);
        var claimed=OfflineCommerceTransaction.ClaimCashRebate(other.State,voucher,cumulative,other.Persist);
        Require(claimed.Code==CommerceTransactionCode.Applied&&Amount(other.State,voucher)==vouchersBefore+cumulative
            &&other.State.RebateClaimedVoucherValue==cumulative,"The actual profile commits voucher award and cumulative claimed marker together");
        saved=File.ReadAllBytes(path);stateBefore=JsonUtility.ToJson(cold.State);
        var staleClaim=OfflineCommerceTransaction.ClaimCashRebate(cold.State,voucher,cumulative,cold.Persist);
        Require(staleClaim.Code==CommerceTransactionCode.PersistenceFailed&&JsonUtility.ToJson(cold.State)==stateBefore
            &&File.ReadAllBytes(path).SequenceEqual(saved),"The real save owner rejects another session claiming the same cumulative award");
        Require(coldOffers.Purchase(coldOffers.Quote("voucher",voucherProduct.id,0),CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied,
            "A stale session can still commit a later genuine cash order");
        expected+=(long)voucherCost.currencyCost;
        Require(cold.State.RebateClaimedVoucherValue==cumulative&&cold.State.CashRechargeValue==expected,
            "The later order preserves the latest claimed marker while increasing actual cash");
        int nextCumulative=rebateRules.CurrentVoucher(expected);
        long difference=nextCumulative-cumulative;
        vouchersBefore=Amount(cold.State,voucher);
        Require(difference>0&&OfflineCommerceTransaction.ClaimCashRebate(cold.State,voucher,nextCumulative,cold.Persist).Code==CommerceTransactionCode.Applied
            &&Amount(cold.State,voucher)==vouchersBefore+difference,"New cash spending awards only the native cumulative rebate difference");
        saved=File.ReadAllBytes(path);
        Require(OfflineCommerceTransaction.ClaimCashRebate(cold.State,voucher,nextCumulative,cold.Persist).Code==CommerceTransactionCode.SoldOut
            &&File.ReadAllBytes(path).SequenceEqual(saved),"Repeated confirmation does not write or award the same difference again");
        var finalProfile=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
        var finalSession=OfflineCommerceSession.Open(slots,slot,now,finalProfile);
        Require(finalSession.State.CashRechargeValue==expected&&finalSession.State.RebateClaimedVoucherValue==nextCumulative
            &&Amount(finalSession.State,voucher)==vouchersBefore+difference,"Cold reopen restores actual cash, latest difference marker and voucher award");
        Require(finalSession.State.RebateClaimedItems.Count==0,"Legacy and below-threshold claims do not invent appearance claim history");
        long appearanceThreshold=rebateRules.Bands[rebateRules.Bands.Count-1].MinStarValue[Zjcs.Official.PayRebate.ECurrencyType.CNY];
        var highProduct=catalog.Data.vouchers.OrderBy(row=>catalog.MoneyCost(row.moneyCostId).currencyCost).Last();
        long highPrice=(long)catalog.MoneyCost(highProduct.moneyCostId).currencyCost;
        Require(highPrice>0,"The real voucher catalog supplies a cash order for reaching the native appearance threshold");
        var highOffers=new OfflineCommerceOffers(catalog,voucher,finalSession);
        while(finalSession.State.CashRechargeValue<appearanceThreshold)
        {
            Require(highOffers.Purchase(highOffers.Quote("voucher",highProduct.id,0),CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied,
                "Reach the appearance threshold using actual simulated cash orders");
            expected+=highPrice;
        }
        var nativeAwards=rebateRules.CurrentAwards(finalSession.State.CashRechargeValue);
        Require(nativeAwards.Count==3&&nativeAwards[36000]==1&&nativeAwards[36100]==1,"The real selected rules include both native appearance awards at threshold");
        var lateProfile=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
        var lateSession=OfflineCommerceSession.Open(slots,slot,now,lateProfile);
        long bodyBefore=Amount(finalSession.State,36000),otherBodyBefore=Amount(finalSession.State,36100);
        saved=File.ReadAllBytes(path);stateBefore=JsonUtility.ToJson(finalSession.State);
        using(var locked=File.Open(path,FileMode.Open,FileAccess.Read,FileShare.Read))
        {
            var rejected=OfflineCommerceTransaction.ClaimCashRebate(finalSession.State,voucher,nativeAwards,finalSession.Persist);
            Require(rejected.Code==CommerceTransactionCode.PersistenceFailed&&JsonUtility.ToJson(finalSession.State)==stateBefore
                &&File.ReadAllBytes(path).SequenceEqual(saved),"Real appearance-claim save failure preserves both items, voucher balance and all claim records");
        }
        Require(OfflineCommerceTransaction.ClaimCashRebate(finalSession.State,voucher,nativeAwards,finalSession.Persist).Code==CommerceTransactionCode.Applied
            &&Amount(finalSession.State,36000)==bodyBefore+1&&Amount(finalSession.State,36100)==otherBodyBefore+1
            &&finalSession.State.RebateClaimedItems.Count==2,"The actual save owner commits both appearance items and their claim records atomically");
        saved=File.ReadAllBytes(path);stateBefore=JsonUtility.ToJson(lateSession.State);
        Require(OfflineCommerceTransaction.ClaimCashRebate(lateSession.State,voucher,nativeAwards,lateSession.Persist).Code==CommerceTransactionCode.PersistenceFailed
            &&JsonUtility.ToJson(lateSession.State)==stateBefore&&File.ReadAllBytes(path).SequenceEqual(saved),"A real stale session cannot duplicate the appearance claim");
        var lateOffers=new OfflineCommerceOffers(catalog,voucher,lateSession);
        Require(lateOffers.Purchase(lateOffers.Quote("voucher",highProduct.id,0),CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied
            &&lateSession.State.RebateClaimedItems.Count==2,"An ordinary stale-session order retains both durable appearance claim records");
        expected+=highPrice;
        var laterAwards=rebateRules.CurrentAwards(lateSession.State.CashRechargeValue);
        var laterResult=OfflineCommerceTransaction.ClaimCashRebate(lateSession.State,voucher,laterAwards,lateSession.Persist);
        Require(laterResult.Code==CommerceTransactionCode.Applied&&laterResult.Rewards.Count==1&&laterResult.Rewards.ContainsKey(voucher)
            &&Amount(lateSession.State,36000)==bodyBefore+1&&Amount(lateSession.State,36100)==otherBodyBefore+1,"Further spending awards voucher difference without reissuing either appearance item");
        var restored=OfflineCommerceSession.Open(slots,slot,now,OfflineMainlineProgressSession.OpenCharacter(slots,slot));
        Require(restored.State.CashRechargeValue==expected&&restored.State.RebateClaimedItems.Count==2
            &&Amount(restored.State,36000)==bodyBefore+1&&Amount(restored.State,36100)==otherBodyBefore+1
            &&restored.State.RebateClaimedVoucherValue==laterAwards[voucher],"Cold reopen restores the complete voucher and appearance claim record");
        string bonusSlot=creation.CreateSlot();var bonusDraft=creation.OpenDraft(bonusSlot);bonusDraft.name="首购报价校验";
        Require(creation.TryCreateCharacter(bonusSlot,bonusDraft,out error)
            &&creation.TrySetInitialWeapon(bonusSlot,Zjcs.Offline.CharacterCreation.CharacterCreationOfflineService.SwordInitialWeaponType,out error),
            "Create a second actual isolated character for first-order quote races: "+error);
        var bonusLeft=OfflineCommerceSession.Open(slots,bonusSlot,now,OfflineMainlineProgressSession.OpenCharacter(slots,bonusSlot));
        var bonusRight=OfflineCommerceSession.Open(slots,bonusSlot,now,OfflineMainlineProgressSession.OpenCharacter(slots,bonusSlot));
        var leftOffers=new OfflineCommerceOffers(catalog,voucher,bonusLeft);var rightOffers=new OfflineCommerceOffers(catalog,voucher,bonusRight);
        var leftFirst=leftOffers.Quote("direct",direct.id,0);var rightFirst=rightOffers.Quote("direct",direct.id,0);
        Require(leftFirst.First&&rightFirst.First&&leftFirst.Bought==0&&rightFirst.Bought==0,"Both actual windows initially see the original first-order offer");
        Require(leftOffers.Purchase(leftFirst,leftOffers.PaymentMethod(leftFirst)).Code==CommerceTransactionCode.Applied,"The first real window purchases the native first-order rewards");
        string bonusPath=slots.GetProgressPath(bonusSlot);saved=File.ReadAllBytes(bonusPath);
        Require(rightOffers.Purchase(rightFirst,rightOffers.PaymentMethod(rightFirst)).Code==CommerceTransactionCode.StaleQuote
            &&File.ReadAllBytes(bonusPath).SequenceEqual(saved),"The stale first-order window cannot issue the original bonus again");
        var repeat=rightOffers.Quote("direct",direct.id,0);
        Require(!repeat.First&&repeat.Bought==1,"The refreshed original offer switches to its native repeat-order rewards");
        var repeatResult=rightOffers.Purchase(repeat,rightOffers.PaymentMethod(repeat));
        Require(repeatResult.Code==CommerceTransactionCode.Applied&&repeatResult.Rewards.Count==repeat.Rewards.Count
            &&repeat.Rewards.All(row=>repeatResult.Rewards.TryGetValue(row.Key,out long amount)&&amount==row.Value)
            &&bonusRight.State.Bought.Single(row=>row.Key==repeat.PurchaseKey).Count==2,"Reconfirmation issues the native repeat rewards and preserves both purchases");
        var observerGo=new GameObject("CommerceLedgerObserver");
        var observer=observerGo.AddComponent<Zjcs.Presentation.Commerce.CommerceFeatureRuntime>();
        observer.PersistentRoot=saves;observer.OpenProfile(bonusSlot);
        Require(!observer.Tick(),"An unchanged real commerce ledger does not request a UI refresh");
        string inventoryBefore=string.Join(";",observer.Session.State.Inventory.Select(row=>row.ItemId+":"+row.Count));
        Require(rightOffers.ActivateFirstPurchase().Code==CommerceTransactionCode.Applied,"Another real session activates first purchase without a bag reward");
        Require(observer.Tick()&&observer.Session.State.FirstPurchaseDay>=0
            &&string.Join(";",observer.Session.State.Inventory.Select(row=>row.ItemId+":"+row.Count))==inventoryBefore,
            "The UI observer detects a first-purchase ledger change even when inventory is unchanged");
        Require(!observer.Tick(),"The same durable ledger change does not trigger repeated UI refreshes");
        Require(rightOffers.RecordPeriodicCardsSeen(),"Another real session records inactive periodic cards as viewed");
        Require(observer.Tick()&&catalog.Data.periodicCards.All(card=>observer.Session.State.Bought.Any(row=>row.Key=="periodic-seen:"+card.id)
            &&!observer.Offers.PeriodicHasNewMark(card.id)),"Zero-valued seen markers persist and refresh inactive card badges");
        var seenReload=OfflineCommerceSession.Open(slots,bonusSlot,now,OfflineMainlineProgressSession.OpenCharacter(slots,bonusSlot));
        Require(catalog.Data.periodicCards.All(card=>seenReload.State.Bought.Any(row=>row.Key=="periodic-seen:"+card.id&&row.Count==0)),
            "Cold reopen retains zero-valued viewed markers rather than restoring new-card badges");
        observer.CloseProfile();UnityEngine.Object.Destroy(observerGo);
        var selectedOwner=OfflineMainlineProgressSession.OpenCharacter(slots,bonusSlot);
        Require(selectedOwner.OwnsProfile(slots,bonusSlot)&&!selectedOwner.OwnsProfile(slots,slot),
            "Profile ownership distinguishes actual saved slots");
        Require(!selectedOwner.OwnsProfile(new ProfileSlotCatalog(Path.Combine(saves,"another-root")),bonusSlot),
            "Equal slot names in different save roots are different owners");
        var boundGo=new GameObject("BoundCommerceOwner");var bound=boundGo.AddComponent<Zjcs.Presentation.Commerce.CommerceFeatureRuntime>();
        bound.PersistentRoot=saves;bound.OpenProfile(bonusSlot,selectedOwner);
        long boundBalance=selectedOwner.InventoryCount(voucher);var previousOwnerSave=selectedOwner.Save;
        var boundOrder=bound.Purchase(bound.Quote("voucher",catalog.Data.vouchers.First().id,0),CommercePaymentMethod.CashConfirmation);
        Require(boundOrder.Code==CommerceTransactionCode.Applied&&!ReferenceEquals(previousOwnerSave,selectedOwner.Save),
            "Cash purchase updates the exact selected profile object used by the native city owner");
        Require(selectedOwner.InventoryCount(voucher)==boundBalance+boundOrder.Rewards[voucher],
            "The native city owner immediately reads the durable purchased voucher balance");
        var boundSession=bound.Session;string boundSaved=File.ReadAllText(slots.GetProgressPath(bonusSlot));bool wrongOwner=false;
        try{bound.OpenProfile(slot,selectedOwner);}catch(ArgumentException){wrongOwner=true;}
        Require(wrongOwner&&ReferenceEquals(bound.Session,boundSession)&&bound.ActiveProfileSlotId==bonusSlot
            &&File.ReadAllText(slots.GetProgressPath(bonusSlot))==boundSaved,
            "Rejecting another selected slot preserves the current runtime context and save");
        var foreignGo=new GameObject("ForeignCommerceRoot");var foreign=foreignGo.AddComponent<Zjcs.Presentation.Commerce.CommerceFeatureRuntime>();
        foreign.PersistentRoot=Path.Combine(saves,"another-root");wrongOwner=false;
        try{foreign.OpenProfile(bonusSlot,selectedOwner);}catch(ArgumentException){wrongOwner=true;}
        Require(wrongOwner&&!foreign.IsOpen&&!Directory.Exists(foreign.PersistentRoot),
            "A foreign save-root owner is rejected before creating or writing a save");
        bool missing=false;try{bound.OpenProfile("slot-999999");}catch(DirectoryNotFoundException){missing=true;}
        Require(missing&&ReferenceEquals(bound.Session,boundSession)&&bound.ActiveProfileSlotId==bonusSlot,
            "A failed profile open leaves the last complete commerce context intact");
        bound.CloseProfile();UnityEngine.Object.Destroy(boundGo);UnityEngine.Object.Destroy(foreignGo);
    }
}
