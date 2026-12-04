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
        Require(CashOrderTransactionChecks.Run()=="CASH_ORDER_TRANSACTIONS_PASSED: 23","Common cash transaction checks pass in actual Unity");
        CheckRules();
        string saves=Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"saves");
        var creation=Zjcs.Offline.CharacterCreation.CharacterCreationOfflineService.OpenDefault(saves);
        string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);draft.name="现金统计测试";
        Require(creation.TryCreateCharacter(slot,draft,out string error),"Create an actual isolated character: "+error);
        Require(creation.TrySetInitialWeapon(slot,Zjcs.Offline.CharacterCreation.CharacterCreationOfflineService.SwordInitialWeaponType,out error),"Persist the original starting weapon: "+error);
        var slots=new ProfileSlotCatalog(saves);var profile=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
        var old=new OfflineCommerceState {AccumulatedValue=999};old.PaidOrders.Add(new CommerceCounter{Key="601",Count=77});
        string legacy=JsonUtility.ToJson(new OfflineCommerceSave{State=old}).Replace(",\"CashRechargeValue\":0","").Replace("\"CashRechargeValue\":0,","");
        Require(!legacy.Contains("CashRechargeValue"),"Prepare a real legacy ledger without the new field");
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
        Require(coldOffers.Purchase(firstQuote,CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied
            &&otherOffers.Purchase(secondQuote,CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied,"Both real cash sessions commit their own successful order");
        expected+=2*(long)directCost.currencyCost;
        Require(other.State.CashRechargeValue==expected,"A stale commerce session merges only its cash increment into the latest profile");
        Require(cold.Advance(now)&&cold.State.CashRechargeValue==expected,"Reconciliation refreshes cash statistics without counting another order");
        otherProfile.Reload();
        Require(OfflineCommerceSession.ReadCashRechargeValue(otherProfile.Save.Player)==expected,"The shared read boundary uses the latest embedded ledger");
    }
}
