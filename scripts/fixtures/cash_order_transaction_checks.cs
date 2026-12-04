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
        var claim=OfflineCommerceTransaction.ClaimCashRebate(rebate,voucher,120,_=>true);
        require(claim.Code==CommerceTransactionCode.Applied&&rebate.Inventory.Single(row=>row.ItemId==voucher).Count==120&&rebate.RebateClaimedVoucherValue==120,"first rebate claim grants the cumulative entitlement atomically");
        var noDifference=OfflineCommerceTransaction.ClaimCashRebate(rebate,voucher,120,_=>throw new Exception("duplicate rebate persisted"));
        require(noDifference.Code==CommerceTransactionCode.SoldOut&&rebate.Inventory.Single(row=>row.ItemId==voucher).Count==120,"repeated rebate confirmation is idempotent");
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
        return "CASH_ORDER_TRANSACTIONS_PASSED: "+checks;
    }
}
