using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.HomeExperienceUI;
using Zjcs.Offline.World;
using Zjcs.Offline.World.NativeCamera;
using Zjcs.Presentation.World;

public static class Map10ChaosStoryValidation
{
    const BindingFlags Flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
    static object Read(object owner, string name) => owner.GetType().GetField(name, Flags).GetValue(owner);
    static object Call(object owner, string name, params object[] args) => owner.GetType().GetMethods(Flags)
        .Single(method => method.Name == name && !method.ContainsGenericParameters && method.GetParameters().Length == args.Length
            && method.GetParameters().Select((p, i) => args[i] == null || p.ParameterType.IsInstanceOfType(args[i])).All(value => value))
        .Invoke(owner, args);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static MapGridPoint position;
    static long battlePrerequisiteExperience;

    static bool Click(Button button)
    {
        if (!button || !button.IsActive() || !button.IsInteractable()) return false;
        var rect = (RectTransform)button.transform; var canvas = button.GetComponentInParent<Canvas>();
        var pointer = new PointerEventData(EventSystem.current) { position = RectTransformUtility.WorldToScreenPoint(
            canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera, rect.TransformPoint(rect.rect.center)),
            button = PointerEventData.InputButton.Left };
        var hits = new List<RaycastResult>(); EventSystem.current.RaycastAll(pointer, hits);
        if (hits.Count == 0 || ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) != button.gameObject) return false;
        ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerDownHandler);
        ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerUpHandler);
        ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerClickHandler);
        return true;
    }

    static IEnumerator Capture(string name)
    {
        yield return new WaitForEndOfFrame();
        ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), name + ".png"));
        yield return new WaitForEndOfFrame();
    }

    public static IEnumerator Check(OfficialMainlineMapRuntime runtime)
    {
        Require(runtime.AutoStartPaused && !(bool)Read(runtime, "storyRunning"), "Isolate the actual first chaos encounter after the first battle and camera guide");
        var profile = (OfflineMainlineProgressSession)Read(runtime, "progressionSave");
        long combatExperience = OfflineHomeExperienceConfiguration.LoadDefault().CreateTables().LevelExpParser.GetExp(1, 50);
        var battleGrowth = (OfflineCharacterProgressionService)Read(runtime, "progression");
        if (profile.Save.Player.Experience < combatExperience)
            Require(battleGrowth.AwardExperience(combatExperience - profile.Save.Player.Experience,
                "chaos-validation:stage-combat-ready").IsApplied,
                "Prepare this isolated battle through the actual player progression service");
        battlePrerequisiteExperience = profile.Save.Player.Experience;
        foreach (string resource in new[] {
            "Combat/SkillGraphs/Prefabs/EcEntity/Fight/FightSkill/16340/16340",
            "Combat/SkillGraphs/Prefabs/EcEntity/Fight/FightSkill/16030/16030" })
            Require(Resources.Load<GameObject>(resource), "The original monster combat skill resource resolves from Resources: " + resource);
        Require(profile.StoryCount("FirstMeetChaos") == 0 && profile.StoryCount("SavingChick") == 0,
            "Neither original bypass condition is fabricated before the first encounter");
        var graphs = (IDictionary)Read(runtime, "stories");
        Require(!(bool)Call(runtime, "CanAutoStartStory", graphs["FirstMeetChaos2"]), "The sequel cannot start before the actual chaos stage ends");
        long exp = OfflineHomeExperienceConfiguration.LoadDefault().CreateTables().LevelExpParser.GetExp(1, 3);
        var growth = (OfflineCharacterProgressionService)Read(runtime, "progression");
        if (profile.Save.Player.Experience < exp)
            Require(growth.AwardExperience(exp - profile.Save.Player.Experience, "chaos-validation:region-level").IsApplied,
                "Prepare only the source region level through the actual experience service");
        var all = ((IDictionary)Read(runtime, "mapEntities")).Values.Cast<object>().ToArray();
        var target = all.Single(entity => (int)Read(entity, "PlacementId") == 216);
        // Other battles and map interactions are controlled prerequisites, not
        // reported as played by this individual story exercise.
        foreach (var entity in all.Where(entity => (int)Read(entity, "Region") <= 1 && entity != target))
            Call(runtime, "CompleteEntity", entity);
        Call(runtime, "RefreshEntityActivity"); Call(Read(runtime, "mapGridVisibility"), "UnlockRegion", 1);
        var hud = Read(runtime, "hud"); Call(hud, "UpdateWorldLabels");
        var ui = (OfficialWorldUiRenderer)Read(hud, "ui");
        Require(ui.Find("WorldCanvas", "/WorldCanvas/Content/Content/WorldPanel/Anim/Left/PublicPlayerInfo/LevelBgImg/LevelTxt")
            .GetComponent<TMP_Text>().text == profile.Save.Player.Level + "级", "World HUD refreshes the actual current player level");
        var approach = typeof(Map10RegionPlayValidation).GetMethod("Approach", BindingFlags.NonPublic | BindingFlags.Static);
        yield return (IEnumerator)approach.Invoke(null, new object[] { runtime, Read(target, "Grid") });
        var pan = typeof(Map10ChickFlightValidation).GetMethod("PanToPlayer", BindingFlags.NonPublic | BindingFlags.Static);
        yield return (IEnumerator)pan.Invoke(null, new object[] { runtime });
        var navigation = Read(runtime, "navigation");
        var view = Read(runtime, "entityView");
        var placed = (GameObject)Call(view, "FindEntityObject", 216);
        var camera = ((OfflineWorldCameraSession)Read(runtime, "nativeWorldCamera")).Rig.Camera;
        var pointer = navigation.GetType().GetProperty("PointerPressProvider");
        var previous = pointer.GetValue(navigation); Vector2? pending = camera.WorldToScreenPoint(placed.transform.position);
        pointer.SetValue(navigation, (Func<Vector2?>)(() => { var value = pending; pending = null; return value; }));
        try { yield return null; yield return null; } finally { pointer.SetValue(navigation, previous); }
        float deadline = Time.realtimeSinceStartup + 30;
        while ((string)Read(runtime, "activeStoryRootKey") != "FirstMeetChaos")
        { Require(Time.realtimeSinceStartup < deadline, "The actual monster click starts its original MapTalk graph"); yield return null; }
        yield return Drive(runtime, "FirstMeetChaos", true);
        Require(profile.StageWinCount((int)Call(runtime, "ResolveEntityStageId", target)) == 0,
            "A lost original chaos battle does not create a stage win");
        Require(!((IList)Read(Read(runtime, "localSave"), "completedEntityPlacements")).Contains(216),
            "The source loss branch leaves the chaos placement unfinished");
        Require(Read(runtime, "battleController") == null, "No legacy completion callback starts a duplicate battle");
        Require(!(bool)Call(runtime, "CanAutoStartStory", graphs["FirstMeetChaos2"]),
            "A lost stage does not satisfy the source condition for the automatic sequel");
        position = (MapGridPoint)Read(navigation, "currentGrid");
        Debug.Log("MAP10_FIRST_CHAOS_LOSS_BRANCH_PASSED");
    }

    static IEnumerator Drive(OfficialMainlineMapRuntime runtime, string key, bool battleExpected)
    {
        var profile = (OfflineMainlineProgressSession)Read(runtime, "progressionSave");
        var ui = (OfficialWorldUiRenderer)Read(Read(runtime, "hud"), "ui");
        bool sawDialogue = false, sawBattle = false, sawNpc = false, captured = false;
        float deadline = Time.realtimeSinceStartup + 240;
        while (profile.StoryCount(key) == 0)
        {
            Require(Time.realtimeSinceStartup < deadline && (bool)Read(runtime, "storyRunning"), "The entire original graph reaches its authored finish: " + key);
            sawNpc |= ((IDictionary)Read(runtime, "storyEntities")).Values.Cast<GameObject>().Any(value => value);
            if ((bool)Read(runtime, "dialogueWaiting") && !(bool)Read(runtime, "dialogueContentSwitchWaiting"))
            {
                var root = ui.NativeWindows.Find("Story/TalkDialog");
                var text = root ? root.GetComponentsInChildren<TMP_Text>(true).FirstOrDefault(value => value.name == "TalkText") : null;
                if (text && text.gameObject.activeInHierarchy && !string.IsNullOrWhiteSpace(text.text))
                {
                    sawDialogue = true;
                    if (!captured) { yield return new WaitForSeconds(.8f); yield return Capture(key + "-dialogue"); captured = true; }
                    Click(root.transform.Find("NextBtn")?.GetComponent<Button>());
                }
            }
            var battle = Read(runtime, "battleController");
            if (battle != null && (bool)battle.GetType().GetProperty("IsInitialized").GetValue(battle))
            {
                string phase = battle.GetType().GetProperty("Phase").GetValue(battle).ToString();
                sawBattle = true;
                if (phase == "Preparing")
                {
                    var start = (GameObject)Call(Read(runtime, "storyUiNodes"), "GetNode", "FightMainPanel.StartBtn");
                    if (start && Click(start.GetComponent<Button>())) captured = false;
                }
                if (!captured) { yield return Capture(key + "-battle"); captured = true; }
            }
            yield return null;
        }
        Require(sawDialogue && sawNpc && sawBattle == battleExpected, "The native NPC, original dialogue and expected actual battle are observed: " + key);
    }

    public static void VerifyRestored(OfficialMainlineMapRuntime runtime)
    {
        var profile = (OfflineMainlineProgressSession)Read(runtime, "progressionSave");
        Require(profile.StoryCount("FirstMeetChaos") == 1 && profile.StoryCount("FirstMeetChaos2") == 0,
            "The original first story restores once while its victory-only sequel remains incomplete");
        Require(!((IList)Read(Read(runtime, "localSave"), "completedEntityPlacements")).Contains(216)
            && ((MapGridPoint)Read(Read(runtime, "navigation"), "currentGrid")).Equals(position)
            && Read(runtime, "battleController") == null, "Cold reopen preserves the lost encounter state and world position");
        Require(profile.Save.Player.Experience == battlePrerequisiteExperience,
            "Cold reopen preserves the isolated story battle's official progression state");
        Debug.Log("MAP10_CHAOS_STORIES_RESTORE_PASSED");
    }
}
