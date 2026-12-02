#if UNITY_EDITOR
using System;
using System.Collections;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Rendering.Universal;
using Zjcs.Official.MainlandUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.HomeStoryDialog;
using Zjcs.Offline.Home;
using Zjcs.Presentation.Home;

public sealed partial class InitialMainlineHomeRunner
{
    [Serializable] private sealed class MainlandFields { public string HomeMapToggleKey, MainlandPanelKey, MainlandMapEntryKey; }
    private IEnumerator CheckMainlandEntry(HomeTutorialRunner runner)
    {
        var frame = home.Hud.CanvasTransform.GetComponent<Canvas>();
        var oldMode = frame.renderMode; var oldCamera = frame.worldCamera;
        var output = home.Scene.Camera.GetUniversalAdditionalCameraData();
        var oldStack = output.cameraStack.ToArray();
        var catalog = HomeTutorialCatalog.LoadInitialMainline();
        float deadline = Time.realtimeSinceStartup + 180, nextInput = 0;
        string last = null; bool captured = false, clickedEntry = false, departureCaptured = false;
        while ((!runner.IsGuideCompleted("FirstEnterMap") || !initialMapHandoff) && Time.realtimeSinceStartup < deadline)
        {
            Require(!runner.IsBlocked, runner.LastError);
            var guide = catalog.Guides.FirstOrDefault(value => value.name == runner.ActiveGuideName);
            var node = guide?.nodes.FirstOrDefault(value => value.id == runner.ActiveNodeId);
            string key = runner.ActiveGuideName + ":" + runner.ActiveNodeId;
            if (last != key) { last = key; deadline = Time.realtimeSinceStartup + 120; Debug.Log("INITIAL_MAINLAND_NODE " + key + ":" + node?.type); }
            if (Time.realtimeSinceStartup >= nextInput)
            {
                if (node?.type == "DialogNode")
                {
                    if (!departureCaptured) {
                        yield return null; yield return null;
                        yield return Capture("initial-mainland-departure-dialogue.png");
                        departureCaptured = true;
                    }
                    var next = home.Hud.CanvasTransform.GetComponentsInChildren<OptionTalkDialogPanel>()
                        .SelectMany(value => value.GetComponentsInChildren<Button>())
                        .FirstOrDefault(value => value.isActiveAndEnabled && value.interactable && value.name == "NextBtn");
                    if (next) ClickObject(next.gameObject, findExposedPoint: true, waitForHit: true);
                }
                else if (node?.type == "WaitTabItemStateNode")
                {
                    var tab = home.NativeStorageStoryNodes.GetNode(JsonUtility.FromJson<RepairFields>(node.payload).StoryUIKey);
                    if (tab) ClickObject(tab, waitForHit: true);
                }
                else if (node?.type == "HomeToMapNode")
                {
                    var fields = JsonUtility.FromJson<MainlandFields>(node.payload);
                    var root = home.NativeStorageStoryNodes.GetNode(fields.MainlandPanelKey);
                    var entry = home.NativeStorageStoryNodes.GetNode(fields.MainlandMapEntryKey);
                    if (root && entry && entry.activeInHierarchy)
                    {
                        Require(root.GetComponent<MainlandPanel>(), "The source HomeToMapNode resolves the native MainlandPanel.");
                        Require(frame.renderMode == RenderMode.ScreenSpaceCamera && frame.worldCamera && frame.worldCamera.name == "UICamera"
                            && output.cameraStack.Contains(frame.worldCamera), "The original UICamera renders the native mainland through the real output stack.");
                        var items = root.GetComponentsInChildren<MapSelectPanelItem>();
                        Require(items.Length == 5 && items.Select(item => item.MapClassId).OrderBy(id => id).SequenceEqual(new[] { 10, 11, 12, 13, 14 }),
                            "The first authored world presents all five original map entries.");
                        var food = root.GetComponentsInChildren<MePlayerItemUI>().Single(value =>
                            (PlayerItemType)typeof(MePlayerItemUI).GetField("mItemType", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(value) == PlayerItemType.Food);
                        var foodId = (PlayerItemUIItemIdProvider)typeof(MePlayerItemUI).GetField("mPlayerItemUIItemIdProvider", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(food);
                        var foodIcon = (Image)typeof(MePlayerItemUI).GetField("mIcon", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(food);
                        Require(foodId.ItemId == 115 && foodIcon.sprite && food.isActiveAndEnabled,
                            "The original mainland top bar displays the real food item 115 with its original sprite.");
                        if (!captured)
                        {
                            yield return Capture("initial-mainland-native.png"); captured = true;
                            var fog = root.GetComponentInChildren<FogMap>();
                            var texture = (RenderTexture)typeof(FogMap).GetField("mMaskTexture", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(fog);
                            Require(texture && texture.width == Mathf.RoundToInt(frame.worldCamera.pixelWidth * .25f)
                                && texture.height == Mathf.RoundToInt(frame.worldCamera.pixelHeight * .25f), "The original fog pass owns its quarter-resolution mask texture.");
                        }
                        if (!clickedEntry)
                        {
                            var item = items.Single(value => value.MapClassId == 10);
                            var button = (Button)typeof(MapSelectPanelItem).GetField("mButton", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(item);
                            clickedEntry = ClickObject(button.gameObject, waitForHit: true);
                        }
                    }
                }
                nextInput = Time.realtimeSinceStartup + .25f;
            }
            yield return null;
        }
        Require(captured && clickedEntry && initialMapHandoff && runner.IsGuideCompleted("FirstEnterMap"),
            "The actual masked map click persists FirstEnterMap before the map-module handoff: " + last);
        Require(home.StoryCount("FirstEnterMap") == 1 && home.StoryStatus("FirstEnterMap") == 2,
            "The official first-entry story is durable before entering the island.");
        Require(home.Profile.Save.World.Maps.Single(map => map.MapClassId == 10).Regions.All(region => region.Progress == 0)
            && home.Profile.Save.World.ActivatedGoddessRegions.Count == 0 && home.Profile.Save.Player.UnlockedMapClassIds.Count == 0,
            "The entry handoff has not executed any island map exploration, goddess or unlock action.");
        var homeTab = frame.GetComponentsInChildren<Toggle>().Single(value =>
            value.name == "UnlockObj" && value.transform.parent.name == "Home");
        float closeDeadline = Time.realtimeSinceStartup + 15;
        bool closedByPointer = false;
        while (!closedByPointer && Time.realtimeSinceStartup < closeDeadline)
        {
            closedByPointer = ClickObject(homeTab.gameObject, findExposedPoint: true, waitForHit: true);
            yield return null;
        }
        Require(closedByPointer, "The native public Home tab receives the real pointer above the mainland page.");
        Require(frame.renderMode == oldMode && frame.worldCamera == oldCamera && output.cameraStack.SequenceEqual(oldStack),
            "Closing the native mainland page restores the original Home frame and camera stack.");
        Debug.Log("INITIAL_MAINLAND_ENTRY_PASSED: native page, real camera/fog, masked pointer entry, durable story and camera restoration at the pre-island boundary.");
    }
}
#endif
