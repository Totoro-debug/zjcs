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
using Zjcs.Offline.HomeExperienceUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.Skills;
using Zjcs.Offline.World;
using Zjcs.Offline.World.NativeCamera;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Presentation.World;

public static class Map10ChickTalkValidation
{
    const BindingFlags Flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
    static object Read(object owner, string name) => owner.GetType().GetField(name, Flags).GetValue(owner);
    static object Member(object owner, string name) => owner.GetType().GetProperty(name, Flags)?.GetValue(owner) ?? Read(owner, name);
    static object Call(object owner, string name, params object[] args) => owner.GetType().GetMethods(Flags)
        .Single(method => method.Name == name && !method.ContainsGenericParameters && method.GetParameters().Length == args.Length
            && method.GetParameters().Select((parameter, index) => args[index] == null || parameter.ParameterType.IsInstanceOfType(args[index])).All(value => value))
        .Invoke(owner, args);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static int lastExclusiveId;
    static string lastBlocked;
    static readonly string[] Keys = { "ChickYell", "ChickYell2", "ChickChat" };

    static void Click(Button button)
    {
        var rect = (RectTransform)button.transform;
        var canvas = button.GetComponentInParent<Canvas>();
        var position = RectTransformUtility.WorldToScreenPoint(canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera,
            rect.TransformPoint(rect.rect.center));
        var pointer = new PointerEventData(EventSystem.current) { position = position, button = PointerEventData.InputButton.Left };
        Require(EventSystem.current && button.IsActive() && button.IsInteractable(),
            "The rendered dialogue button is active and accepts pointer input: " + button.name);
        Require(CanClick(button), "The rendered dialogue button receives pointer input through the actual raycasters: " + button.name);
        ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerDownHandler);
        ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerUpHandler);
        ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerClickHandler);
    }

    static bool CanClick(Button button)
    {
        if (!button || !button.IsActive() || !button.IsInteractable() || !EventSystem.current) return false;
        var rect = (RectTransform)button.transform;
        var canvas = button.GetComponentInParent<Canvas>();
        var pointer = new PointerEventData(EventSystem.current) { position = RectTransformUtility.WorldToScreenPoint(
            canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera, rect.TransformPoint(rect.rect.center)) };
        var hits = new List<RaycastResult>();
        EventSystem.current.RaycastAll(pointer, hits);
        bool accepts = hits.Count > 0 && ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) == button.gameObject;
        string blocked = accepts ? null : button.name + " at " + pointer.position + " hits=" + string.Join(",", hits.Take(5).Select(hit => hit.gameObject.name));
        if (blocked != null && lastBlocked != blocked)
        {
            lastBlocked = blocked; Debug.Log("MAP10_DIALOGUE_INPUT_BLOCKED " + blocked);
            ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "map10-dialogue-input-blocked.png"));
        }
        return accepts;
    }

    public static IEnumerator Check(OfficialMainlineMapRuntime runtime)
    {
        Require(runtime.AutoStartPaused && !(bool)Read(runtime, "storyRunning"), "Check placed NPC talks with unrelated automatic stories paused");
        var navigationForComparisons = Read(runtime, "navigation");
        var pointerProvider = navigationForComparisons.GetType().GetProperty("PointerPressProvider");
        var previousPointerProvider = pointerProvider.GetValue(navigationForComparisons);
        pointerProvider.SetValue(navigationForComparisons, (Func<Vector2?>)(() => null));
        try { CheckComparisons(runtime); }
        finally { pointerProvider.SetValue(navigationForComparisons, previousPointerProvider); }
        var save = (OfflineMainlineProgressSession)Read(runtime, "progressionSave");
        var regions = Read(runtime, "regions");
        var entities = ((IDictionary)Read(runtime, "mapEntities")).Values.Cast<object>().ToArray();
        int level = ((IDictionary)Member(regions, "regionConfigs")).Values.Cast<object>().Max(region => (int)Read(region, "Level"));
        long experience = OfflineHomeExperienceConfiguration.LoadDefault().CreateTables().LevelExpParser.GetExp(1, level);
        var growth = (OfflineCharacterProgressionService)Read(runtime, "progression");
        if (save.Save.Player.Experience < experience)
            Require(growth.AwardExperience(experience - save.Save.Player.Experience, "chick-talk-validation:region-prefix").IsApplied,
                "Prepare only the isolated level prerequisites through the real progression service");
        // Predecessor interactions are controlled prerequisites in this fixture.
        // Their full regional playthrough remains a separate validation task.
        foreach (var entity in entities.Where(entity => !new[] { 303, 315, 403, 423, 503, 508 }.Contains((int)Read(entity, "PlacementId"))))
            Call(runtime, "CompleteEntity", entity);
        Call(runtime, "RefreshEntityActivity"); yield return null;
        lastExclusiveId = 0;
        for (int index = 0; index < Keys.Length; index++)
        {
            if (index > 0)
            {
                int prerequisite = index == 1 ? 315 : 423;
                Call(runtime, "CompleteEntity", entities.Single(entity => (int)Read(entity, "PlacementId") == prerequisite));
                Call(runtime, "RefreshEntityActivity"); yield return null;
                // The source departure ends the preceding placed chick before
                // the next region can complete its access chain.
                var walk = typeof(Map10ChickFlightValidation).GetMethod("Walk", BindingFlags.Static | BindingFlags.NonPublic);
                var flight = typeof(Map10ChickFlightValidation).GetMethod("Flight", BindingFlags.Static | BindingFlags.NonPublic);
                var start = index == 1 ? new Pos2d(39, 45) : new Pos2d(20, 39);
                yield return (IEnumerator)walk.Invoke(null, new object[] { runtime, new MapGridPoint(start.X, start.Y) });
                var visible = (Zjcs.Offline.World.MapGridVisibility.OfflineMapGridVisibility)Read(runtime, "mapGridVisibility");
                yield return (IEnumerator)flight.Invoke(null, new object[] { runtime, index == 1 ? "ChickFly" : "ChickFly2", start,
                    index == 1 ? visible.IsVisible(new Pos2d(25, 47)) ? new Pos2d(25, 47) : new Pos2d(35, 46)
                        : new Pos2d(24, 33), -index, index == 1 });
            }
            int placement = new[] { 303, 403, 503 }[index];
            var entity = entities.Single(value => (int)Read(value, "PlacementId") == placement);
            var talk = (Map10RuntimeMapTalkEntry)Call(runtime, "ResolveMapTalk", entity, 1);
            Require(talk != null && talk.TalkId == Keys[index], "The actual placed NPC selects its source talk: " + placement);
            yield return Approach(runtime, entity);
            for (int visit = 0; visit < 2; visit++) yield return Talk(runtime, entity, Keys[index], visit);
        }
        Debug.Log("MAP10_CHICK_TALKS_FULL_GRAPHS_PASSED");
    }

    static void CheckComparisons(OfficialMainlineMapRuntime runtime)
    {
        var shared = (MainlineSharedWorld)Read(runtime, "mainlineSharedWorld");
        var comparison = new NativeStoryComparison(shared.Assemblies);
        bool[][] expected = {
            new[] { false, false, true, false, true, true },
            new[] { true, false, false, true, true, false },
            new[] { false, true, false, true, false, true }
        };
        for (int origin = -1; origin <= 1; origin++)
            for (int option = 0; option < 6; option++)
                Require(comparison.Evaluate(origin, 0, option) == expected[origin + 1][option],
                    "Actual original comparison enum/operator truth table: " + origin + "/" + option);
        Require(comparison.Evaluate(2.25, 2.5, 2) && !comparison.Evaluate(2.25, 2.5, 0)
            && comparison.Evaluate(9007199254740993L, 9007199254740992L, 1),
            "Original numeric conversion preserves fractions and exact long values");
        var node = new Map10RuntimeStoryNode { id = 1, type = "CompareNode",
            sourceJson = "{\"Option\":2,\"Origin\":{\"mValueType\":2,\"mFloat\":0.25},\"Target\":{\"mValueType\":2,\"mFloat\":0.5}}",
            ports = Array.Empty<Map10RuntimeStoryPort>() };
        var graph = new Map10RuntimeStory { key = "isolated-comparison-literals", nodes = new[] { node } };
        Require((bool)Call(runtime, "EvaluateStoryBoolean", graph, node, 0), "Production comparison preserves both full original float literals");
        node.sourceJson = "{\"Option\":0,\"Origin\":{\"mValueType\":0,\"mInt\":1},\"Target\":{\"mValueType\":0,\"mInt\":999}}";
        node.ports = new[] { new Map10RuntimeStoryPort { name = "Target", connections = new[] { new Map10RuntimeStoryConnection { nodeId = 2 } } } };
        graph.nodes = new[] { node, new Map10RuntimeStoryNode { id = 2, type = "QueryStoryCountNode", storyName = "SavingChick" } };
        Require((bool)Call(runtime, "EvaluateStoryBoolean", graph, node, 0), "The original connected target replaces its serialized backing value");
        node.sourceJson = "{\"Option\":0,\"Origin\":{\"mValueType\":0,\"mInt\":1},\"Target\":{\"mValueType\":0,\"mInt\":1}}";
        graph.nodes[1] = new Map10RuntimeStoryNode { id = 2, type = "GetStoryPropertyNode", sourceJson = "{\"mName\":\"missing-comparison-value\"}" };
        Require((bool)Call(runtime, "EvaluateStoryBoolean", graph, node, 0), "A connected null result falls back to the original serialized value");
        CheckPlayerConditions(runtime);
        Debug.Log("MAP10_ORIGINAL_STORY_COMPARISONS_PASSED");
    }

    static void CheckPlayerConditions(OfficialMainlineMapRuntime runtime)
    {
        var session = (OfflineMainlineProgressSession)Read(runtime, "progressionSave");
        var equipment = session.Save.Player.Equipment;
        var skills = session.Save.Player.Skills;
        try
        {
            session.Save.Player.Equipment = new OfflineEquipmentProfile();
            session.Save.Player.Equipment.Instances.Add(new OfflineEquipmentInstance { InstanceId = 1, ItemId = 100001 });
            Require((int)Call(runtime, "QueryHoldEquipCount") == 0, "Inventory equipment does not satisfy the original equipped-count condition");
            session.Save.Player.Equipment.Equipped.Add(new OfflineEquippedSlot { Position = 1, InstanceId = 1 });
            session.Save.Player.Equipment.Equipped.Add(new OfflineEquippedSlot { Position = 2, InstanceId = 0 });
            Require((int)Call(runtime, "QueryHoldEquipCount") == 1, "Only nonzero worn equipment identities count");
            session.Save.Player.Skills = new OfflineSkillProfile();
            session.Save.Player.Skills.Skills.Add(new OfflineOwnedSkill { ClassId = 10001, Rank = 1 });
            Require((int)Call(runtime, "QueryHoldSkillCount", (object)new[] { "ActiveSkill" }) == 0,
                "Inventory skills do not satisfy the original equipped-skill condition");
            session.Save.Player.Skills.Plans[0].ActiveSkills = new[] { 1, 2, 0, 0 };
            session.Save.Player.Skills.Plans[1].ActiveSkills = new[] { 1, 0, 0, 0 };
            session.Save.Player.Skills.Plans[1].PassiveSkills = new[] { 3, 4, 0, 0 };
            Require((int)Call(runtime, "QueryHoldSkillCount", (object)new[] { "ActiveSkill" }) == 2
                && (int)Call(runtime, "QueryHoldSkillCount", (object)new[] { "ActiveSkill", "PassiveSkill" }) == 3
                && (int)Call(runtime, "QueryHoldSkillCount", (object)Array.Empty<string>()) == 0,
                "Original HoldSkill counts the maximum qualifying equipped slots in any single plan");
            var evaluator = Read(runtime, "playerConditionEvaluator");
            var parameters = new Map13RuntimePlayerConditionData { Count = 0 };
            Require((bool)Call(evaluator, "Evaluate", "HoldEquip", parameters, null, 0)
                && (bool)Call(evaluator, "Evaluate", "HoldSkill", parameters, null, 0),
                "Zero-count thresholds retain the original boundary");
            var compare = evaluator.GetType().GetMethod("CompareFloat", BindingFlags.Static | BindingFlags.NonPublic);
            Require(!(bool)compare.Invoke(null, new object[] { .001f, "=", .0010001f })
                && (bool)compare.Invoke(null, new object[] { .001f, "!=", .0010001f })
                && (bool)compare.Invoke(null, new object[] { float.NaN, "=", float.NaN }),
                "HP comparisons retain original float Equals/CompareTo semantics without invented tolerance");
        }
        finally { session.Save.Player.Equipment = equipment; session.Save.Player.Skills = skills; }
        Debug.Log("MAP10_PLAYER_CONDITION_BOUNDARIES_PASSED");
    }

    static IEnumerator Approach(OfficialMainlineMapRuntime runtime, object entity)
    {
        var navigation = Read(runtime, "navigation");
        var current = (MapGridPoint)Read(navigation, "currentGrid");
        var grid = (MapGridPoint)Read(entity, "Grid");
        object visibility = Read(runtime, "mapGridVisibility");
        int targetRegion = (int)Read(entity, "Region");
        if (targetRegion > 0)
        {
            var regions = Read(runtime, "regions");
            var regionPoints = (IDictionary)Read(regions, "regionPoints");
            var session = (OfflineMainlineProgressSession)Read(runtime, "progressionSave");
            var map = (OfficialWorldMapSession)Read(runtime, "session");
            var limits = map.Definition.MaxRegionProgress.ToDictionary(point => point.Region, point => point.Value);
            for (int region = 0; region < targetRegion; region++)
            {
                regionPoints[region] = limits[region];
                Require(session.SetMapRegionProgress(10, region, 10000).Status != ProgressionResultStatus.InvalidState,
                    "Prepare the isolated dialogue prerequisite using the original region-progress service: " + region);
            }
            Call(runtime, "RefreshEntityActivity");
            Require((bool)Call(regions, "IsRegionAccessible", targetRegion),
                "The source access chain is met before walking to the NPC: " + targetRegion);
            Call(visibility, "UnlockRegion", targetRegion);
        }
        var planner = typeof(Map10SavingChickValidation).GetMethod("PlanVisibleApproach", BindingFlags.Static | BindingFlags.NonPublic);
        var walk = typeof(Map10ChickFlightValidation).GetMethod("Walk", BindingFlags.Static | BindingFlags.NonPublic);
        var attempts = new List<string>();
        foreach (var target in new[] { new MapGridPoint(grid.X - 1, grid.Y), new MapGridPoint(grid.X, grid.Y - 1),
            new MapGridPoint(grid.X + 1, grid.Y), new MapGridPoint(grid.X, grid.Y + 1) })
        {
            if (current.Equals(target)) yield break;
            var path = (int[][])planner.Invoke(null, new[] { (object)runtime, Read(runtime, "mainlineSharedWorld"), Read(runtime, "regions"), current, target });
            attempts.Add(target.X + "," + target.Y + ":" + (path == null ? "null" : path.Length == 0 ? "empty" : path.Length + "->" + string.Join(",", path.Last())));
            if (path?.Length > 0 && path.Last()[0] == target.X && path.Last()[1] == target.Y)
            { yield return (IEnumerator)walk.Invoke(null, new object[] { runtime, target }); yield break; }
        }
        throw new InvalidOperationException("The real player has an accessible original interaction approach: " + grid.X + "," + grid.Y
            + " from=" + current.X + "," + current.Y + " region=" + targetRegion + " attempts=" + string.Join(";", attempts));
    }

    static IEnumerator Talk(OfficialMainlineMapRuntime runtime, object entity, string key, int visit)
    {
        var pan = typeof(Map10ChickFlightValidation).GetMethod("PanToPlayer", BindingFlags.Static | BindingFlags.NonPublic);
        yield return (IEnumerator)pan.Invoke(null, new object[] { runtime });
        var ui = (OfficialWorldUiRenderer)Read(Read(runtime, "hud"), "ui");
        var navigation = Read(runtime, "navigation");
        var view = Read(runtime, "entityView");
        var placed = (GameObject)Call(view, "FindEntityObject", (int)Read(entity, "PlacementId"));
        var camera = ((OfflineWorldCameraSession)Read(runtime, "nativeWorldCamera")).Rig.Camera;
        var pointer = navigation.GetType().GetProperty("PointerPressProvider");
        var previous = pointer.GetValue(navigation);
        Vector2? pending = camera.WorldToScreenPoint(placed.transform.position);
        pointer.SetValue(navigation, (Func<Vector2?>)(() => { var value = pending; pending = null; return value; }));
        try { yield return null; yield return null; }
        finally { pointer.SetValue(navigation, previous); }
        float deadline = Time.realtimeSinceStartup + 20;
        while ((string)Read(runtime, "activeStoryRootKey") != key)
        { Require(Time.realtimeSinceStartup < deadline, "Injected map input starts the correct placed NPC talk: " + key); yield return null; }

        var graph = (Map10RuntimeStory)((IDictionary)Read(runtime, "stories"))[key];
        int npcNode = graph.nodes.Single(node => node.type == "AddMapExclusiveNpcAroundPlayerNode").id;
        bool sawNpc = false, sawModel = false;
        var seen = new HashSet<string>(StringComparer.Ordinal);
        int options = 0;
        string priorLine = null;
        deadline = Time.realtimeSinceStartup + 120;
        while ((int)Call(runtime, "GetStoryPlayCount", key) == visit)
        {
            Require(Time.realtimeSinceStartup < deadline && (bool)Read(runtime, "storyRunning"), "The entire original talk reaches its finish: " + key);
            var actors = (Dictionary<int, GameObject>)Read(runtime, "storyEntities");
            if (actors.TryGetValue(npcNode, out var npc) && npc)
            {
                var actor = npc.GetComponent<MyEntity>();
                Require(actor && actor.myStarted && actor.ClassId == 8402 && actor.Id.ContainerId == -1,
                    "The authored talk uses FeiLe's complete native exclusive entity");
                if (!sawNpc)
                { Require(actor.Id.EntityId < lastExclusiveId, "The original identity counter continues across talks"); lastExclusiveId = actor.Id.EntityId; sawNpc = true; }
                var model = npc.GetComponentInChildren<Spine.Unity.SkeletonMecanim>(true);
                sawModel |= model && model.valid;
            }
            if ((bool)Read(runtime, "storyOptionsWaiting"))
            {
                string path = (string)typeof(OfficialMainlineMapRuntime).GetMethod("StoryOptionSlotPath", BindingFlags.Static | BindingFlags.NonPublic)
                    .Invoke(null, new object[] { 0 });
                var item = ui.Find("OptionTalkDialog", path);
                var button = item ? item.GetComponent<Button>() : null;
                if (CanClick(button))
                {
                    Require(item.GetComponentsInChildren<TMP_Text>(true).Any(text => text.gameObject.activeInHierarchy && !string.IsNullOrWhiteSpace(text.text)),
                        "The actual source option contains rendered text");
                    options++; yield return new WaitForSeconds(.35f);
                    yield return new WaitForEndOfFrame();
                    ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), key + "-option-" + options + ".png"));
                    Click(button); yield return null; continue;
                }
            }
            else if ((bool)Read(runtime, "dialogueWaiting") && !(bool)Read(runtime, "dialogueContentSwitchWaiting"))
            {
                var lines = (Map10RuntimeDialogueLine[])Read(runtime, "dialogueLines");
                int index = (int)Read(runtime, "dialogueLineIndex");
                string text = index < lines.Length ? lines[index].Text : null;
                string panel = (string)Read(runtime, "dialoguePanelKey");
                var popup = ui.NativeWindows.Find("Story/" + panel);
                var button = popup ? popup.transform.Find("NextBtn")?.GetComponent<Button>() : null;
                if (CanClick(button))
                {
                    if (text != null && priorLine != text)
                    {
                        seen.Add(text); priorLine = text;
                        yield return new WaitForSeconds(.65f);
                        Require(popup.GetComponentsInChildren<TMP_Text>(true).Any(label => label.gameObject.activeInHierarchy
                            && label.text == text && label.textInfo.characterCount > 0), "The source dialogue is actually rendered: " + key);
                        if (panel == "OptionTalkDialog")
                            Require(!popup.transform.Find("OptionSlots").GetComponentsInChildren<Button>(true)
                                .Any(option => option.gameObject.activeInHierarchy), "The source dialogue initialization hides every option until its authored choice phase");
                        yield return new WaitForEndOfFrame();
                        ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), key + "-" + visit + "-line-" + seen.Count + ".png"));
                    }
                    if (CanClick(button)) Click(button);
                }
            }
            yield return null;
        }
        Require((int)Call(runtime, "GetStoryPlayCount", key) == visit + 1 && !(bool)Read(runtime, "storyRunning"), "Only the source finish increments the talk count");
        Require(visit == 0 ? sawNpc && sawModel : !sawNpc, "First and repeated talks follow their distinct authored NPC branches: " + key);
        Require(options == (visit == 0 ? key == "ChickYell" ? 1 : key == "ChickYell2" ? 2 : 0 : 0),
            "Every authored option is selected through its real rendered button: " + key);
        Require(seen.Count == (visit == 0 ? key == "ChickYell" ? 2 : key == "ChickYell2" ? 3 : 4 : key == "ChickChat" ? 2 : 1),
            "First and repeat visits display their complete authored dialogue groups: " + key + " observed=" + seen.Count);
        var scope = (NativeStoryNpcScope)Read(runtime, "nativeStoryNpcs");
        Require(scope.MyContainer.MyClientStoryNPCEntityHandler.ClientEntities.Count == 0 && ((Dictionary<int, GameObject>)Read(runtime, "storyEntities")).Count == 0,
            "The original retreat playable and removal callback release the temporary NPC");
        Debug.Log("MAP10_" + key.ToUpperInvariant() + (visit == 0 ? "_FIRST_PASSED" : "_REPEAT_PASSED"));
    }

    public static void VerifyRestored(OfficialMainlineMapRuntime runtime)
    {
        foreach (string key in Keys) Require((int)Call(runtime, "GetStoryPlayCount", key) == 2 && (bool)Call(runtime, "HasStory", key), "Cold reopening restores both source talk completions: " + key);
        Require(Read(runtime, "nativeStoryNpcs") == null, "Cold reopening completed talks creates no temporary actors");
        Map10ChickFlightValidation.VerifyRestored(runtime);
        Debug.Log("MAP10_CHICK_TALKS_RESTORE_PASSED");
    }
}
