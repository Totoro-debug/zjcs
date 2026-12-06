#if UNITY_EDITOR
using System;
using System.Collections;
using System.IO;
using UnityEngine;
using Zjcs.Official.HomeCurrencyWindowsUI;
using Zjcs.Offline.Progression;
public static partial class HomeCurrencyWindowsNativeValidation
{
    static partial void AdditionalResult(ref string message){message="CURRENT_CURRENCY_EXCHANGE_PASSED: actual native exchange quantity, confirmation, isolated profile commit and restore, zero and fixed-quantity branches, close and observer disposal.";}
}
public sealed partial class HomeCurrencyWindowsNativeRunner
{
    partial void SelectAdditionalExercise(ref IEnumerator exercise){exercise=CheckCurrentExchange();}
    IEnumerator CheckCurrentExchange()
    {
        InitializeExchangeProfile();
        yield return Open(windows.ShowExchange().gameObject);
        var pay=active.GetComponent<PayMoneyChangeDialog>();Require(pay.SetCountSlider.CurrentCount==1&&pay.CountSliderGo.activeSelf,"original pay default selection");
        Click(pay.SetCountSlider.AddBtn);Require(Field<long>(pay,"mCurrentCount")==2,"native exchange add");Click(pay.SetCountSlider.MaxBtn);Require(Field<long>(pay,"mCurrentCount")==5,"native exchange maximum");Capture("currency-exchange-max.png");
        Click(pay.ConfirmBtn);Require(GetItemAmount(15)==0&&GetItemAmount(2)==505,"actual exchange balances");yield return WaitClosed();Require(exchanges==1&&calls.Contains("exchange:5")&&awardHandlers.Count==0&&subscribers==0,"success and release");
        var restored=OfflineMainlineProgressSession.OpenCharacter(slots,profileSlot);Require(restored.InventoryCount(15)==0&&restored.InventoryCount(2)==505,"isolated save restore");
        SetBalance(15,0);yield return Open(windows.ShowExchange().gameObject);pay=active.GetComponent<PayMoneyChangeDialog>();Require(pay.SetCountSlider.CurrentCount==0&&Field<long>(pay,"mCurrentCount")==0,"zero balance");Capture("currency-exchange-zero.png");Click(pay.CancelBtn);yield return WaitClosed();
        SetBalance(15,2);yield return Open(windows.ShowExchange(3).gameObject);pay=active.GetComponent<PayMoneyChangeDialog>();Require(!pay.CountSliderGo.activeSelf&&pay.ExchangeFixedTxt.gameObject.activeSelf&&Field<long>(pay,"mCurrentCount")==3,"fixed quantity");Capture("currency-exchange-fixed.png");
        Click(pay.CancelBtn);yield return WaitClosed();Require(awardHandlers.Count==0&&subscribers==0,"all listeners released");
        profilePlayer.Dispose();profilePlayer=null;topBar.Dispose();UnityEngine.Object.Destroy(topBarAssets);fonts.Dispose();soundScope.Dispose();screen.Dispose();metrics.Dispose();
    }
}
#endif
