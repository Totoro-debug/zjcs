#if UNITY_EDITOR
using System;
using System.Collections;
using System.Linq;
using System.Reflection;
using System.Threading;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Home;
using Zjcs.Offline.Progression;
using Zjcs.Official.EquipmentUI;
using Zjcs.Presentation.Home;

public sealed partial class InitialMainlineHomeRunner
{
    private IEnumerator CheckStandaloneEquipmentWear()
    {
        // Grant the authored reward through the production story transport.
        // This fixture does not complete any story or write equipment directly.
        typeof(HomeFeatureRuntime).GetMethod("GrantInitialFixedReward", BindingFlags.Instance | BindingFlags.NonPublic)
            .Invoke(home, new object[] { 10 });
        float deadline = Time.realtimeSinceStartup + 30;
        while (home.Hud.AnyModalOpen && Time.realtimeSinceStartup < deadline)
        {
            var close = home.Hud.CanvasTransform.GetComponentsInChildren<Button>()
                .FirstOrDefault(value => value.name == "CloseObj" && value.isActiveAndEnabled && value.interactable);
            if (close) ClickObject(close.gameObject, true, waitForHit: true);
            yield return null;
        }
        yield return ClickEquipmentControl("PublicBottomBar.CharacterTabItem");
        yield return ClickEquipmentControl("CharacterPanel.WeaponBtn");
        deadline = Time.realtimeSinceStartup + 30;
        CharacterPanelEquipListPanel panel = null;
        while (!panel && Time.realtimeSinceStartup < deadline)
        { panel = UnityEngine.Object.FindObjectOfType<CharacterPanelEquipListPanel>(); yield return null; }
        Require(panel, "The production character slot opens the native equipment list.");
        var guide = HomeTutorialCatalog.LoadInitialMainline().Guide("FirstWearEquip");
        var node = guide.nodes.Single(value => value.type == "SelectFirstEquipNode");
        bool completed = false; string failure = null;
        typeof(HomeFeatureRuntime).GetMethod("BeginInitialTutorialNode", BindingFlags.Instance | BindingFlags.NonPublic)
            .Invoke(home, new object[] { guide, node, (Action<int?>)(_ => completed = true), (Action<string>)(value => failure = value) });
        using (var cancel = new CancellationTokenSource())
        {
            var first = panel.GetFirstEquipSlot(cancel.Token).GetAwaiter();
            deadline = Time.realtimeSinceStartup + 30;
            while (!first.IsCompleted && Time.realtimeSinceStartup < deadline) yield return null;
            Require(first.IsCompleted, "The original loop list presents the actual rewarded equipment row.");
            var row = first.GetResult();
            yield return new WaitForSeconds(.5f);
            yield return Capture("initial-equipment-real-list.png");
            bool clicked = false;
            while (!clicked && Time.realtimeSinceStartup < deadline)
            { clicked = ClickObject(row.gameObject, waitForHit: true); yield return null; }
            Require(clicked, "The original first equipment row receives the masked native click.");
        }
        deadline = Time.realtimeSinceStartup + 30;
        while (!completed && failure == null && Time.realtimeSinceStartup < deadline) yield return null;
        Require(completed && failure == null, "SelectFirstEquipNode observes the actual comparison window: " + failure);
        var compare = UnityEngine.Object.FindObjectOfType<CharacterPanelEquipComparePanel>();
        Require(compare && compare.WearObj.activeInHierarchy && !compare.CompareObj.activeInHierarchy,
            "The original empty-slot comparison uses its wear branch.");
        Require(!home.Profile.Save.Player.Equipment.Equipped.Any(value => value.InstanceId != 0),
            "Viewing the candidate has not automatically equipped it.");
        yield return new WaitForSeconds(.6f);
        Require(!compare.GetComponentsInChildren<TMPro.TMP_Text>()
            .Any(label => label.text.Contains("PropType.") || label.text.Contains("ui_Equip")),
            "The actual equipment property rows display their original localized text.");
        yield return Capture("initial-equipment-real-compare.png");
        yield return ClickEquipmentControl("EquipDetailDialog.WearSlotBtn");
        deadline = Time.realtimeSinceStartup + 20;
        while (UnityEngine.Object.FindObjectOfType<CharacterPanelEquipComparePanel>() && Time.realtimeSinceStartup < deadline) yield return null;
        var reopened = OfflineMainlineProgressSession.OpenCharacter(new Zjcs.Offline.State.ProfileSlotCatalog(home.SavesRoot), home.ActiveProfileSlotId);
        Require(reopened.Save.Player.Equipment.Equipped.Any(value => value.InstanceId != 0),
            "The native confirmation durably equips the rewarded instance.");
        yield return Capture("initial-equipment-real-worn.png");
        Debug.Log("INITIAL_NATIVE_EQUIPMENT_WEAR_PASSED: actual reward/list/guide/comparison/confirmation/profile reopen.");
    }

    private IEnumerator ClickEquipmentControl(string key)
    {
        float deadline = Time.realtimeSinceStartup + 30; bool clicked = false;
        while (!clicked && Time.realtimeSinceStartup < deadline)
        {
            var target = home.NativeStorageStoryNodes.GetNode(key);
            if (target) clicked = ClickObject(target, waitForHit: true);
            yield return null;
        }
        Require(clicked, "The native equipment control receives the process-local pointer: " + key);
    }
}
#endif
