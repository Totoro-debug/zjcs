#if UNITY_EDITOR
using System;
using System.Collections;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Home;
using Zjcs.Presentation.Character;
using Zjcs.Presentation.Home;

public sealed partial class InitialMainlineHomeRunner
{
    private IEnumerator CheckStandaloneSkillGuide()
    {
        // Isolate WearSkillNode with the actual source reward, profile, formal
        // Home, character panel and skill module; no source story is completed.
        typeof(HomeFeatureRuntime).GetMethod("GrantInitialFixedReward", BindingFlags.Instance | BindingFlags.NonPublic)
            .Invoke(home, new object[] { 14 });
        float deadline = Time.realtimeSinceStartup + 30;
        while (home.Hud.AnyModalOpen && Time.realtimeSinceStartup < deadline)
        {
            var close = home.Hud.CanvasTransform.GetComponentsInChildren<Button>()
                .FirstOrDefault(value => value.name == "CloseObj" && value.isActiveAndEnabled && value.interactable);
            if (close) ClickObject(close.gameObject, true, waitForHit: true);
            yield return null;
        }
        var tab = home.NativeStorageStoryNodes.GetNode("PublicBottomBar.CharacterTabItem");
        Require(ClickObject(tab), "The original character tab receives the click.");
        yield return null;
        var skillEntry = home.NativeStorageStoryNodes.GetNode("CharacterPanel.SkillBtn");
        Require(skillEntry, "Original character skill entry is registered.");
        Require(ClickObject(skillEntry), "The original skill entry receives the click.");
        yield return null;
        var panel = UnityEngine.Object.FindObjectOfType<CharacterSkillPanel>();
        Require(panel && panel.IsOpen, "The formal skill panel is open.");
        var guide = HomeTutorialCatalog.LoadInitialMainline().Guide("FirstEquipSkill");
        var node = guide.nodes.Single(value => value.type == "WearSkillNode");
        bool completed = false;
        string failure = null;
        typeof(HomeFeatureRuntime).GetMethod("BeginInitialTutorialNode", BindingFlags.Instance | BindingFlags.NonPublic)
            .Invoke(home, new object[] { guide, node, (Action<int?>)(_ => completed = true), (Action<string>)(value => failure = value) });
        yield return new WaitForSeconds(.4f);
        yield return Capture("initial-skill-guide-select.png");
        Require(panel.StoryFirstSkillItem, "The real source reward is the first displayed skill.");
        Require(ClickObject(panel.StoryFirstSkillItem.gameObject), "The guide allows the real displayed skill click.");
        yield return new WaitForSeconds(.5f);
        var equip = home.NativeStorageStoryNodes.GetNode("SkillDetailDialogPanel.EquipBtn");
        Require(equip, "The original skill detail equipment button is registered.");
        yield return Capture("initial-skill-guide-equip.png");
        deadline = Time.realtimeSinceStartup + 20;
        bool clicked = false;
        while (!clicked && Time.realtimeSinceStartup < deadline)
        {
            clicked = ClickObject(equip, waitForHit: true);
            yield return null;
        }
        Require(clicked, "Original EquipBtn receives the native simulated click.");
        yield return new WaitForSeconds(.3f);
        yield return Capture("initial-skill-guide-slot.png");
        Require(ClickObject(panel.StorySkillSlot(100, 0).gameObject), "The original empty skill slot receives the click.");
        deadline = Time.realtimeSinceStartup + 15;
        while (!completed && failure == null && Time.realtimeSinceStartup < deadline) yield return null;
        Require(completed && failure == null, "The source guide waits for the actual skill update: " + failure);
        var reopened = Zjcs.Offline.Progression.OfflineMainlineProgressSession.OpenCharacter(
            new Zjcs.Offline.State.ProfileSlotCatalog(home.SavesRoot), home.ActiveProfileSlotId);
        Require(reopened.Save.Player.Skills.Plans[0].ActiveSkills[0] > 0,
            "The actual profile contains the player-installed source skill.");
        yield return Capture("initial-skill-guide-complete.png");
        Debug.Log("INITIAL_SKILL_GUIDE_PASSED: original source reward, actual formal UI, selection/equipment/slot masks and durable skill update.");
    }
}
#endif
