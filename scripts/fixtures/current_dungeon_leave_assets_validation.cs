using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Presentation.World;
public static class CurrentDungeonLeaveAssetsValidation
{
    [Serializable] sealed class Fixture{public int transforms;}
    public static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-leave-fixture.json")));
        var prefab=Resources.Load<GameObject>("Dungeons/UI/DailyDungeonConfirmEnterPanel");
        if(!prefab)throw new InvalidDataException("Current native confirmation missing");
        var nodes=prefab.GetComponentsInChildren<Transform>(true);
        if(nodes.Length!=fixture.transforms||nodes.Any(n=>GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(n.gameObject)!=0))
            throw new InvalidDataException("Current confirmation hierarchy or typed script differs");
        var view=prefab.GetComponent<OfficialDungeonLeaveView>();
        if(!view||!view.TitleText||!view.DescriptionText||!view.SaveText||!view.SettleText||!view.RefuseBtn||!view.ConfirmBtn
            ||!view.CountDownObject||!view.CountDownSlider||!view.DescriptionObject||!view.LanguageFont||view.BtnStateSwitcher==null)
            throw new InvalidDataException("Current native confirmation field binding differs");
        if(prefab.GetComponentsInChildren<Zjcs.Official.ProfessionUI.TopBarHandler>(true).Length!=1)
            throw new InvalidDataException("Original confirmation top-bar handler missing");
        Debug.Log("Current native leave view import passed: full original hierarchy and typed local view, text, button, state and countdown references.");
    }
}
