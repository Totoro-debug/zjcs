using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Commerce;

public static class CashOrderTransactionChecks
{
    public static string Run()
    {
        int checks=0;
        Action<bool,string> require=(condition,message)=>{if(!condition)throw new Exception(message);checks++;};
        const int voucher=100;
        Func<OfflineCommerceState,CommerceOffer> quote=state=>new CommerceOffer {
            Kind="direct",Id=1,MoneyCostId=601,VoucherCost=6,Limit=100,Bought=(int)(state.Bought.FirstOrDefault(row=>row.Key=="direct:1")?.Count??0),
            PurchaseKey="direct:1",CashRechargeValue=6,AccumulatedValue=6,Rewards=new Dictionary<int,long>{{900,1}}};
        Func<CommerceOffer,CommercePaymentMethod,CommercePurchaseRequest> request=(offer,method)=>new CommercePurchaseRequest{
            Kind=offer.Kind,Id=offer.Id,GroupId=offer.GroupId,ExpectedPeriod=offer.Period,ExpectedBought=offer.Bought,
            ExpectedMoneyCostId=offer.MoneyCostId,ExpectedVoucherCost=offer.VoucherCost,ExpectedRewards=offer.Rewards,PaymentMethod=method};
        var state=new OfflineCommerceState();
        var first=request(quote(state),CommercePaymentMethod.CashConfirmation);
        int saves=0;
        var failed=OfflineCommerceTransaction.Purchase(state,first,voucher,(candidate,_)=>quote(candidate),candidate=>{
            require(candidate.CashRechargeValue==6&&candidate.Inventory.Single().Count==1,"cash and rewards share one persistence candidate");saves++;return false;});
        require(failed.Code==CommerceTransactionCode.PersistenceFailed&&state.CashRechargeValue==0&&state.Inventory.Count==0&&state.Bought.Count==0&&saves==1,"failed cash purchase rolls back all mutations");
        var applied=OfflineCommerceTransaction.Purchase(state,first,voucher,(candidate,_)=>quote(candidate),_=>true);
        require(applied.Code==CommerceTransactionCode.Applied&&state.CashRechargeValue==6&&state.AccumulatedValue==6,"committed cash purchase records its own price");
        var repeated=OfflineCommerceTransaction.Purchase(state,first,voucher,(candidate,_)=>quote(candidate),_=>throw new Exception("stale request persisted"));
        require(repeated.Code==CommerceTransactionCode.StaleQuote&&state.CashRechargeValue==6,"repeated purchase quote cannot count twice");
        state.Inventory.Add(new CommerceAmount{ItemId=voucher,Count=6});
        var spent=OfflineCommerceTransaction.Purchase(state,request(quote(state),CommercePaymentMethod.Voucher),voucher,(candidate,_)=>quote(candidate),_=>true);
        require(spent.Code==CommerceTransactionCode.Applied&&state.CashRechargeValue==6&&state.AccumulatedValue==12&&state.Inventory.Single(row=>row.ItemId==voucher).Count==0,"voucher spending keeps cash unchanged and increments original 星眷");
        var voucherOffer=new CommerceOffer{Kind="voucher",Id=1,MoneyCostId=601,Limit=int.MaxValue,PurchaseKey="voucher:1",CashRechargeValue=6,Rewards=new Dictionary<int,long>{{voucher,6}}};
        var bought=OfflineCommerceTransaction.Purchase(state,request(voucherOffer,CommercePaymentMethod.CashConfirmation),voucher,(_,__)=>voucherOffer,_=>true);
        require(bought.Code==CommerceTransactionCode.Applied&&state.CashRechargeValue==12&&state.AccumulatedValue==12,"cash acquisition of vouchers counts exactly once outside 星眷");
        var clone=state.Clone();clone.CashRechargeValue=23;
        require(state.CashRechargeValue==12&&clone.CashRechargeValue==23,"cash statistics participate in candidate cloning");
        var overflow=new OfflineCommerceState{CashRechargeValue=long.MaxValue};
        var rejected=OfflineCommerceTransaction.Purchase(overflow,request(quote(overflow),CommercePaymentMethod.CashConfirmation),voucher,(candidate,_)=>quote(candidate),_=>throw new Exception("overflow persisted"));
        require(rejected.Code==CommerceTransactionCode.InvalidRewards&&overflow.CashRechargeValue==long.MaxValue&&overflow.Inventory.Count==0,"cash overflow rejects all rewards before saving");
        var activation=new OfflineCommerceState();
        var activationFailed=OfflineCommerceTransaction.ActivateFirstPurchase(activation,601,6,_=>false,6);
        require(activationFailed.Code==CommerceTransactionCode.PersistenceFailed&&activation.CashRechargeValue==0&&activation.FirstPurchaseDay==-1,"first-purchase failure rolls back cash and activation");
        require(OfflineCommerceTransaction.ActivateFirstPurchase(activation,601,6,_=>true,6).Code==CommerceTransactionCode.Applied&&activation.CashRechargeValue==6,"first-purchase success records cash");
        require(OfflineCommerceTransaction.ActivateFirstPurchase(activation,601,6,_=>true,6).Code==CommerceTransactionCode.SoldOut&&activation.CashRechargeValue==6,"repeated first-purchase cannot record cash again");
        require(OfflineCommerceState.IsValid(new OfflineCommerceState{AccumulatedValue=999,PaidOrders=new List<CommerceCounter>{new CommerceCounter{Key="601",Count=77}}}),"legacy counters remain valid without fabricated cash");
        require(!OfflineCommerceState.IsValid(new OfflineCommerceState{CashRechargeValue=-1}),"negative cash totals are invalid");
        var negative=quote(new OfflineCommerceState());negative.CashRechargeValue=-1;
        require(!negative.IsValid(),"negative cash prices are invalid");
        var rebate=new OfflineCommerceState();
        require(!OfflineCommerceTransaction.HasPendingCashRebate(rebate,voucher,new Dictionary<int,long>{{voucher,0}}),"zero cumulative entitlement does not create a native take entry");
        require(OfflineCommerceTransaction.HasPendingCashRebate(rebate,voucher,new Dictionary<int,long>{{voucher,120}})
            &&rebate.Inventory.Count==0&&rebate.RebateClaimedVoucherValue==0,"pending-entry query reads the actual difference without claiming or persisting");
        var claim=OfflineCommerceTransaction.ClaimCashRebate(rebate,voucher,120,_=>true);
        require(claim.Code==CommerceTransactionCode.Applied&&rebate.Inventory.Single(row=>row.ItemId==voucher).Count==120&&rebate.RebateClaimedVoucherValue==120,"first rebate claim grants the cumulative entitlement atomically");
        var noDifference=OfflineCommerceTransaction.ClaimCashRebate(rebate,voucher,120,_=>throw new Exception("duplicate rebate persisted"));
        require(noDifference.Code==CommerceTransactionCode.SoldOut&&rebate.Inventory.Single(row=>row.ItemId==voucher).Count==120,"repeated rebate confirmation is idempotent");
        require(!OfflineCommerceTransaction.HasPendingCashRebate(rebate,voucher,new Dictionary<int,long>{{voucher,120}}),"a completed entitlement removes the native take entry");
        var later=OfflineCommerceTransaction.ClaimCashRebate(rebate,voucher,175,_=>true);
        require(later.Code==CommerceTransactionCode.Applied&&rebate.Inventory.Single(row=>row.ItemId==voucher).Count==175,"new cash entitlement grants only the later difference");
        var failedClaim=OfflineCommerceTransaction.ClaimCashRebate(rebate,voucher,200,_=>false);
        require(failedClaim.Code==CommerceTransactionCode.PersistenceFailed&&rebate.Inventory.Single(row=>row.ItemId==voucher).Count==175&&rebate.RebateClaimedVoucherValue==175,"failed rebate persistence rolls back reward and claim marker");
        require(OfflineCommerceTransaction.ClaimCashRebate(rebate,voucher,160,_=>throw new Exception("reverted entitlement persisted")).Code==CommerceTransactionCode.StaleQuote,"a lower cumulative entitlement is rejected");
        var snapshot=new OfflineCommerceState();long durableClaimed=0;long durableVouchers=0;
        Func<OfflineCommerceState,bool> saveClaim=candidate=>{
            if(!OfflineCommerceTransaction.TryResolveRebateClaim(snapshot,candidate,durableClaimed,out long resolved))return false;
            durableClaimed=resolved;durableVouchers=candidate.Inventory.Single(row=>row.ItemId==voucher).Count;return true;};
        var firstWindow=snapshot.Clone();var secondWindow=snapshot.Clone();
        require(OfflineCommerceTransaction.ClaimCashRebate(firstWindow,voucher,120,saveClaim).Code==CommerceTransactionCode.Applied,"first window commits against the latest durable claim marker");
        require(OfflineCommerceTransaction.ClaimCashRebate(secondWindow,voucher,120,saveClaim).Code==CommerceTransactionCode.PersistenceFailed&&durableVouchers==120&&secondWindow.RebateClaimedVoucherValue==0,"stale second window cannot grant the same durable rebate again");
        require(OfflineCommerceTransaction.TryResolveRebateClaim(snapshot,snapshot.Clone(),120,out long preserved)&&preserved==120,"an ordinary purchase preserves a claim committed by another session");
        require(!OfflineCommerceTransaction.TryResolveRebateClaim(firstWindow,firstWindow.Clone(),0,out _),"a missing or older durable marker cannot silently roll back claim history");
        var legacyItems=new OfflineCommerceState{RebateClaimedItems=null};
        require(OfflineCommerceState.IsValid(legacyItems)&&legacyItems.Clone().RebateClaimedItems.Count==0,"legacy saves have no guessed extra-item claims");
        require(!OfflineCommerceState.IsValid(new OfflineCommerceState{RebateClaimedItems=new List<CommerceAmount>{new CommerceAmount{ItemId=36000,Count=-1}}}),"negative extra-item claim history is invalid");
        require(!OfflineCommerceState.IsValid(new OfflineCommerceState{RebateClaimedItems=new List<CommerceAmount>{new CommerceAmount{ItemId=36000,Count=1},new CommerceAmount{ItemId=36000,Count=1}}}),"duplicate extra-item claim identities are invalid");
        var awards=new Dictionary<int,long>{{voucher,1200},{36000,1},{36100,1}};
        var legacyVoucherClaim=new OfflineCommerceState{RebateClaimedVoucherValue=1200,RebateClaimedItems=null};
        require(OfflineCommerceTransaction.HasPendingCashRebate(legacyVoucherClaim,voucher,awards)
            &&legacyVoucherClaim.RebateClaimedItems==null,"unclaimed legacy costumes keep the take entry even with no voucher difference and do not rewrite history");
        var extra=new OfflineCommerceState();
        var extraFailed=OfflineCommerceTransaction.ClaimCashRebate(extra,voucher,awards,candidate=>{
            require(candidate.RebateClaimedItems.Count==2&&candidate.Inventory.Count==3,"voucher and both appearance claim records share one save candidate");return false;});
        require(extraFailed.Code==CommerceTransactionCode.PersistenceFailed&&extra.Inventory.Count==0&&extra.RebateClaimedItems.Count==0&&extra.RebateClaimedVoucherValue==0,"failed native extra awards roll back all inventory and claim records");
        var extraSuccess=OfflineCommerceTransaction.ClaimCashRebate(extra,voucher,awards,_=>true);
        require(extraSuccess.Code==CommerceTransactionCode.Applied&&extraSuccess.Rewards.Count==3&&extra.RebateClaimedItems.Count==2
            &&extra.Inventory.Single(row=>row.ItemId==36000).Count==1&&extra.Inventory.Single(row=>row.ItemId==36100).Count==1,"both native appearance items are delivered exactly once");
        require(!OfflineCommerceTransaction.HasPendingCashRebate(extra,voucher,awards),"fully claimed vouchers and both costumes have no pending native entry");
        require(OfflineCommerceTransaction.ClaimCashRebate(extra,voucher,awards,_=>throw new Exception("duplicate extra awards persisted")).Code==CommerceTransactionCode.SoldOut,"repeated native cumulative award cannot reissue appearances");
        awards[voucher]=1250;
        var extraLater=OfflineCommerceTransaction.ClaimCashRebate(extra,voucher,awards,_=>true);
        require(extraLater.Code==CommerceTransactionCode.Applied&&extraLater.Rewards.Count==1&&extraLater.Rewards[voucher]==50
            &&extra.Inventory.Single(row=>row.ItemId==36000).Count==1,"later cumulative cash grants only the voucher difference");
        require(OfflineCommerceTransaction.ClaimCashRebate(extra,voucher,1260,_=>true).Code==CommerceTransactionCode.Applied
            &&extra.RebateClaimedItems.Count==2,"the voucher-only compatibility entry preserves earlier appearance history");
        var extraClone=extra.Clone();extraClone.RebateClaimedItems[0].Count=9;
        require(extra.RebateClaimedItems[0].Count==1,"extra-item history participates in deep candidate cloning");
        var badAwards=new Dictionary<int,long>{{voucher,1260},{36000,0},{36100,1}};
        require(OfflineCommerceTransaction.ClaimCashRebate(extra,voucher,badAwards,_=>throw new Exception("lower extra entitlement persisted")).Code==CommerceTransactionCode.StaleQuote,"an extra-item entitlement cannot move backward");
        var extraOverflow=new OfflineCommerceState();extraOverflow.Inventory.Add(new CommerceAmount{ItemId=36000,Count=long.MaxValue});
        require(OfflineCommerceTransaction.ClaimCashRebate(extraOverflow,voucher,awards,_=>throw new Exception("extra overflow persisted")).Code==CommerceTransactionCode.InvalidRewards
            &&extraOverflow.Inventory.Count==1&&extraOverflow.RebateClaimedItems.Count==0,"an appearance overflow rejects the entire voucher and item claim");
        var completeBase=new OfflineCommerceState();var completeDurable=completeBase.Clone();
        Func<OfflineCommerceState,bool> saveComplete=candidate=>{
            if(!OfflineCommerceTransaction.TryResolveRebateClaims(completeBase,candidate,completeDurable,out long value,out var items))return false;
            completeDurable=candidate.Clone();completeDurable.RebateClaimedVoucherValue=value;completeDurable.RebateClaimedItems=items;return true;};
        var completeFirst=completeBase.Clone();var completeSecond=completeBase.Clone();
        require(OfflineCommerceTransaction.ClaimCashRebate(completeFirst,voucher,awards,saveComplete).Code==CommerceTransactionCode.Applied,"first window commits the complete rebate claim record");
        require(OfflineCommerceTransaction.ClaimCashRebate(completeSecond,voucher,awards,saveComplete).Code==CommerceTransactionCode.PersistenceFailed
            &&completeSecond.Inventory.Count==0&&completeSecond.RebateClaimedItems.Count==0,"another stale window cannot duplicate either appearance award");
        require(OfflineCommerceTransaction.TryResolveRebateClaims(completeBase,completeBase.Clone(),completeDurable,out long completeValue,out var completeItems)
            &&completeValue==1250&&completeItems.Count==2,"an ordinary purchase preserves the latest complete rebate record");
        completeItems[0].Count=8;
        require(completeDurable.RebateClaimedItems[0].Count==1,"resolved durable item records cannot alias a caller's mutable candidate");
        require(!OfflineCommerceTransaction.TryResolveRebateClaims(completeFirst,completeFirst.Clone(),completeBase,out _,out _),"a missing durable appearance record cannot silently roll back history");
        var backwards=completeFirst.Clone();backwards.RebateClaimedItems.Clear();
        require(!OfflineCommerceTransaction.TryResolveRebateClaims(completeFirst,backwards,completeFirst,out _,out _),"a candidate cannot erase already delivered appearance history");
        var onlyVoucher=new OfflineCommerceState{RebateClaimedVoucherValue=1250};
        require(!OfflineCommerceTransaction.TryResolveRebateClaims(onlyVoucher,completeFirst,completeDurable,out _,out _),"equal voucher totals still detect a concurrent extra-item claim");
        var tradeBase=new OfflineCommerceState();
        var committedTrade=tradeBase.Clone();
        committedTrade.Bought.Add(new CommerceCounter{Key="direct:1",Count=1});
        committedTrade.PaidOrders.Add(new CommerceCounter{Key="601",Count=1});
        committedTrade.AccumulatedValue=6;committedTrade.CashRechargeValue=6;
        require(!OfflineCommerceTransaction.TryResolveCommerceLedger(tradeBase,committedTrade,committedTrade,out _),"a stale purchase cannot overwrite another paid order or repeat its first-purchase quote");
        require(OfflineCommerceTransaction.TryResolveCommerceLedger(tradeBase,completeFirst,committedTrade,out var rebateLedger)
            &&rebateLedger.Bought.Single().Count==1&&rebateLedger.PaidOrders.Single().Count==1&&rebateLedger.AccumulatedValue==6
            &&rebateLedger.CashRechargeValue==6&&rebateLedger.RebateClaimedItems.Count==2,"a rebate-only commit retains newer order counters, 星眷 and cash");
        var refreshedTrade=committedTrade.Clone();
        refreshedTrade.Bought[0].Count=2;refreshedTrade.PaidOrders[0].Count=2;
        refreshedTrade.AccumulatedValue=12;refreshedTrade.CashRechargeValue=12;
        var durableRebate=committedTrade.Clone();durableRebate.RebateClaimedVoucherValue=1250;
        durableRebate.RebateClaimedItems=completeDurable.RebateClaimedItems.Select(row=>row.Clone()).ToList();
        require(OfflineCommerceTransaction.TryResolveCommerceLedger(committedTrade,refreshedTrade,durableRebate,out var refreshedLedger)
            &&refreshedLedger.Bought.Single().Count==2&&refreshedLedger.PaidOrders.Single().Count==2&&refreshedLedger.AccumulatedValue==12
            &&refreshedLedger.CashRechargeValue==12&&refreshedLedger.RebateClaimedVoucherValue==1250&&refreshedLedger.RebateClaimedItems.Count==2,
            "a refreshed purchase commits its own order while retaining another session's rebate record");
        refreshedLedger.Bought[0].Count=9;
        require(refreshedTrade.Bought[0].Count==2&&durableRebate.Bought[0].Count==1,"resolved purchase counters do not alias either mutable source");
        var advanced=tradeBase.Clone();advanced.Day=1;
        require(!OfflineCommerceTransaction.TryResolveCommerceLedger(tradeBase,committedTrade,advanced,out _),"a period rollover invalidates an old purchase snapshot");
        advanced=tradeBase.Clone();advanced.DailyGroup=2;
        require(!OfflineCommerceTransaction.TryResolveCommerceLedger(tradeBase,committedTrade,advanced,out _),"a group change invalidates an old purchase snapshot");
        var firstActivation=tradeBase.Clone();firstActivation.FirstPurchaseDay=0;
        require(!OfflineCommerceTransaction.TryResolveCommerceLedger(tradeBase,firstActivation,firstActivation,out _),"concurrent first-purchase activation cannot count or activate twice");
        var dailyClaim=tradeBase.Clone();dailyClaim.DailyFreeClaims.Add(new CommerceCounter{Key="daily-free:0",Count=1});
        require(!OfflineCommerceTransaction.TryResolveCommerceLedger(tradeBase,dailyClaim,dailyClaim,out _),"a stale free-gift claim cannot repeat an already saved daily award");
        var clockAdvance=tradeBase.Clone();clockAdvance.Day=1;
        require(OfflineCommerceTransaction.TryResolveCommerceLedger(tradeBase,clockAdvance,committedTrade,out var clockLedger)
            &&clockLedger.Day==1&&clockLedger.Bought.Single().Count==1&&clockLedger.AccumulatedValue==6&&clockLedger.CashRechargeValue==6,
            "clock reconciliation retains the complete latest purchase ledger");
        var seen=tradeBase.Clone();seen.Bought.Add(new CommerceCounter{Key="periodic-seen:1",Count=0});
        require(OfflineCommerceTransaction.TryResolveCommerceLedger(tradeBase,seen,tradeBase,out var seenLedger)
            &&seenLedger.Bought.Any(row=>row.Key=="periodic-seen:1"&&row.Count==0),"an inactive card's zero-valued seen marker is a persistent ledger change");
        return "CASH_ORDER_TRANSACTIONS_PASSED: "+checks;
    }
}
