using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Presentation.Home;

public static class CurrentDungeonPurchaseAssetsValidation
{
    public static void Check()
    {
        var root=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Game/Resources/Dungeons/UI/DailyDungeonBuyCountDialog.prefab");
        if(!root)throw new InvalidOperationException("Current native purchase hierarchy missing");
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-purchase-fixture.json")));
        if(root.GetComponentsInChildren<Transform>(true).Length!=fixture.transforms)throw new InvalidOperationException("Native hierarchy changed");
        foreach(var go in root.GetComponentsInChildren<Transform>(true))
            if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(go.gameObject)!=0)throw new InvalidOperationException("Unported native component: "+go.name);
        var view=root.GetComponent<OfficialDungeonPurchaseView>();
        if(!view||!view.mSetCountSlider||!view.mCostMoneyContent||!view.mBuyBtn||!view.mTipText||!view.mLimitText||!view.LanguageFont)
            throw new InvalidOperationException("Native purchase references missing");
        var count=view.mSetCountSlider;
        if(!count.Slider||!count.AddBtn||!count.MinusBtn||!count.CurrentCountText||!count.AddLongTouch||!count.MinusLongTouch)
            throw new InvalidOperationException("Original quantity references missing");
        if(!view.mCostMoneyContent.CostItemIcon||!view.mCostMoneyContent.CostText||!view.mCostMoneyContent.ImageBtn)
            throw new InvalidOperationException("Original currency references missing");
        Debug.Log("Current native purchase import passed: full hierarchy and typed count/currency/button references.");
    }
    [Serializable] sealed class Fixture { public int transforms; }
}
