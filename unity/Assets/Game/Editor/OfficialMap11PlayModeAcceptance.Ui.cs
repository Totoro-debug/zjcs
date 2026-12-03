using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using TMPro;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.World;

namespace Zjcs.Editor
{
    public static partial class OfficialMap11PlayModeAcceptance
    {
        public static void RunUiBackground() => RunUiBackground(false);

        public static void RunMiniMapTabsBackground() => RunUiBackground(true);

        private static void RunUiBackground(bool miniMapOnly)
        {
            SessionState.SetBool(Key + ".miniMapOnly", miniMapOnly);
            SessionState.SetBool(Key + ".ui", true);
            SessionState.SetBool(Key + ".background", true);
            try { RunCore(); }
            catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        }

        public static void ImportAndRunUiBackground()
        {
            try { OfficialMap11UiTools.Import(); RunUiBackground(); }
            catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        }

        private static Rect ScreenRect(GameObject node)
        {
            var corners = new Vector3[4];
            ((RectTransform)node.transform).GetWorldCorners(corners);
            return Rect.MinMaxRect(corners[0].x, corners[0].y, corners[2].x, corners[2].y);
        }

        private static IEnumerator CaptureUiFrame(string name)
        {
            Capture(name);
            yield return new WaitForEndOfFrame();
            yield return null;
        }

        private static IEnumerator VerifyMiniMapTabsAndFilters()
        {
            Invoke("ToggleExpandedMinimap");
            yield return new WaitForSecondsRealtime(.5f);
            Require(Field<GameObject>("fullMiniMapPanel") != null, "Official full minimap prefab opens");
            var tabs = Field<IDictionary>("nativeMiniMapTabs");
            Require(tabs.Count == 1 && tabs.Contains(11) && !tabs.Contains(10), "Unvisited maps have no native tab");
            var currentGeometry = Field<GameObject>("currentMiniMapGeometry");
            VerifyMiniMapGeometryLayers(currentGeometry);
            var panel = Field<GameObject>("fullMiniMapPanel");
            var camera = Field<Camera>("fullMiniMapCamera");
            var slider = panel.GetComponentInChildren<Slider>(true);
            var touchInput = panel.GetComponentsInChildren<MonoBehaviour>(true)
                .Single(component => component is IScrollHandler && component.GetType().Name == "UITouchInput");
            float initialSize = camera.orthographicSize;
            Require(camera.enabled && Mathf.Approximately(slider.value, .5f), "Fullscreen minimap opens with the original middle zoom");
            slider.value = 1f;
            float largestSize = camera.orthographicSize;
            Require(largestSize > initialSize && Mathf.Approximately(slider.value, 1f), "Fullscreen slider changes the visible camera zoom");
            var scroll = new PointerEventData(EventSystem.current) { scrollDelta = Vector2.up };
            ExecuteEvents.Execute(touchInput.gameObject, scroll, ExecuteEvents.scrollHandler);
            Require(camera.orthographicSize < largestSize && slider.value < 1f, "Fullscreen wheel updates the camera and slider together");
            slider.value = .5f;
            yield return CaptureUiFrame("ui-minimap-full");
            Invoke("SetMiniMapFilterExpanded", true);
            yield return null;
            yield return CaptureUiFrame("ui-minimap-filter");
            var filters = Field<IDictionary>("miniMapFilters");
            bool selected = (bool)filters["MiniMapGoddess"];
            var filterItems = Field<IDictionary>("miniMapFilterItems");
            ((GameObject)filterItems["MiniMapGoddess"]).GetComponentInChildren<Button>(true).onClick.Invoke();
            Require((bool)filters["MiniMapGoddess"] != selected, "Native filter button changes the goddess mark selection");
            Invoke("CloseNativeFullMiniMap");
            yield return null;
            filters.Clear(); // Force the real local JSON reader rather than its in-memory selection.
            typeof(OfficialMainlineMapRuntime).GetNestedType("OfficialMainlineMiniMapModule",
                System.Reflection.BindingFlags.NonPublic)
                .GetField("miniMapFilterState", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)
                .SetValue(Field<object>("miniMap"), null);
            Invoke("ToggleExpandedMinimap");
            yield return null;
            Require((bool)filters["MiniMapGoddess"] != selected, "Filter selection restores from local save");
            filterItems = Field<IDictionary>("miniMapFilterItems");
            ((GameObject)filterItems["MiniMapGoddess"]).GetComponentInChildren<Button>(true).onClick.Invoke();
            Invoke("CloseNativeFullMiniMap");
            var progress = Field<Zjcs.Offline.Progression.OfflineMainlineProgressSession>("progressionSave");
            progress.InitializeMap(10, new[] { 0, 1, 2, 3, 4 }); // Explicit visited-map fixture.
            int mapCount = progress.Save.World.Maps.Count;
            Vector3 avatarPosition = Field<GameObject>("avatar").transform.position;
            Invoke("ToggleExpandedMinimap");
            yield return null;
            tabs = Field<IDictionary>("nativeMiniMapTabs");
            Require(tabs.Count == 2 && tabs.Contains(10), "Visited maps in the official group acquire native tabs");
            ((GameObject)tabs[10]).GetComponent<Button>().onClick.Invoke();
            yield return new WaitForSecondsRealtime(.3f);
            var preview = currentGeometry.transform.parent.Find("NativeMiniMap_10");
            Require(preview != null && preview.gameObject.activeInHierarchy
                && !currentGeometry.activeSelf && !Field<GameObject>("nativeMiniMapCharacter").activeSelf
                && Mathf.Approximately(Field<GameObject>("fullMiniMapPanel").GetComponentInChildren<Slider>(true).value, .5f),
                "Native tab switches geometry and hides current-map character");
            VerifyMiniMapGeometryLayers(preview.gameObject);
            ((GameObject)tabs[10]).GetComponent<Button>().onClick.Invoke();
            yield return null;
            Require(preview && currentGeometry.transform.parent.Find("NativeMiniMap_10") == preview,
                "Selecting an already displayed tab retains its existing geometry");
            Require(Field<GameObject>("avatar").transform.position == avatarPosition && progress.Save.World.Maps.Count == mapCount,
                "Browsing never teleports the character or adds map records");
            Capture("ui-minimap-map10");
            yield return new WaitForEndOfFrame();
            yield return null;
            ((GameObject)tabs[11]).GetComponent<Button>().onClick.Invoke();
            yield return null;
            Require(!preview && currentGeometry.activeSelf, "Returning to the current map releases the preview");
            ((GameObject)tabs[10]).GetComponent<Button>().onClick.Invoke();
            preview = currentGeometry.transform.parent.Find("NativeMiniMap_10");
            Require(preview != null, "The visited map can be previewed again");
            Invoke("CloseNativeFullMiniMap");
            yield return null;
            Require(!preview && currentGeometry.activeSelf && Field<GameObject>("nativeMiniMapCharacter").activeSelf
                && Field<OfficialWorldUiRenderer>("ui").Find("WorldCanvas", "/WorldCanvas").activeInHierarchy,
                "Closing another map releases the preview and restores the circular map and HUD");
        }

        private static void VerifyMiniMapGeometryLayers(GameObject geometry)
        {
            var renderers = geometry.GetComponentsInChildren<Renderer>();
            int cullingMask = Field<Camera>("fullMiniMapCamera").cullingMask;
            Require(renderers.Length > 0 && renderers.All(renderer => (cullingMask & (1 << renderer.gameObject.layer)) != 0),
                "All mounted minimap geometry must be visible to the minimap camera");
        }

        private static IEnumerator VerifyMiniMapStageMarkers()
        {
            // Supply isolated region access to exercise the original exit mark's
            // three stage states without completing or opening the next map.
            var points = Field<IDictionary>("regionPoints");
            var savedPoints = new System.Collections.Generic.Dictionary<int, int>();
            foreach (DictionaryEntry row in points) savedPoints.Add((int)row.Key, (int)row.Value);
            foreach (DictionaryEntry row in Field<IDictionary>("regionPointLimits")) points[row.Key] = row.Value;
            Invoke("RefreshEntityActivity");
            var mark = Field<IDictionary>("nativeMiniMapMarks")[6001];
            Require(mark != null, "Exit mark created from original region binding");
            var markRoot = (GameObject)mark.GetType().GetField("Root").GetValue(mark);
            var presentations = Field<IDictionary>("entityPresentations");
            object originalPresentation = presentations[6001];
            var constructor = originalPresentation.GetType().GetConstructor(
                System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic,
                null, new[] { typeof(int), typeof(bool) }, null);
            Invoke("SetEntityPresentation", 6001, constructor.Invoke(new object[] { 0, false }));
            Invoke("RefreshNativeMiniMapMarks");
            Require(!Field<IDictionary>("nativeMiniMapMarks").Contains(6001) && !markRoot.activeSelf,
                "An inactive entity releases its minimap marker to the pool");
            Invoke("SetEntityPresentation", 6001, originalPresentation);
            Invoke("RefreshNativeMiniMapMarks");
            Require(ReferenceEquals(Field<IDictionary>("nativeMiniMapMarks")[6001], mark) && markRoot.activeSelf,
                "Reactivated entities borrow the original marker with its current visibility");
            Invoke("ToggleExpandedMinimap");
            var markCamera = Field<Camera>("fullMiniMapCamera");
            markCamera.transform.position = new Vector3(markRoot.transform.position.x, markRoot.transform.position.y, 0);
            for (int state = 0; state <= 2; state++)
            {
                Invoke("SetEntityPresentation", 6001, constructor.Invoke(new object[] { state, true }));
                Invoke("RefreshNativeMiniMapMarks");
                Require(markRoot.transform.Find("IconOFF").gameObject.activeSelf == (state == 0)
                    && markRoot.transform.Find("IconON").gameObject.activeSelf == (state > 0),
                    "World-stage mark shows exactly the original state branch: " + state);
                if (state < 2)
                {
                    Capture("ui-minimap-stage-" + state);
                    yield return new WaitForEndOfFrame();
                    yield return null;
                }
            }
            Invoke("CloseNativeFullMiniMap");
            Invoke("SetEntityPresentation", 6001, originalPresentation);
            foreach (var pair in savedPoints) points[pair.Key] = pair.Value;
            Invoke("RefreshEntityActivity");
        }

        private static IEnumerator VerifyUiPresentation()
        {
            if (SessionState.GetBool(Key + ".miniMapOnly", false))
            {
                yield return new WaitForSecondsRealtime(1);
                yield return VerifyMiniMapTabsAndFilters();
                yield return VerifyMiniMapStageMarkers();
                Debug.Log("Map11 minimap tab switching, filter persistence and marker states passed.");
                FinishUiValidation();
                yield break;
            }

            yield return new WaitForSecondsRealtime(1);
            OfficialWorldUiRenderer renderer = Field<OfficialWorldUiRenderer>("ui");
            GameObject hud = renderer.Find("WorldCanvas", "/WorldCanvas");
            Rect hudRect = ScreenRect(hud);
            Transform inlineFunctions = hud.transform.Find("Content/Content/WorldPanel/Anim/Right/FunctionEntryGroup/FunctionEntryFunc/Content/Panel");
            Require(Mathf.Approximately(inlineFunctions.localScale.x, 0) && Mathf.Approximately(inlineFunctions.localScale.y, 0),
                "Original folded Animator pose hides the unused inline panel");
            yield return CaptureUiFrame("ui-hud");
            string result = "HUD rect=" + hudRect + "; scale=" + hud.transform.lossyScale;
            Debug.Log("Map11 UI geometry: " + result);
            Require(hudRect.width >= Screen.width * .99f && hudRect.height >= Screen.height * .99f,
                "Official WorldCanvas must cover the viewport: " + result);
            yield return VerifyMiniMapTabsAndFilters();
            yield return VerifyMiniMapStageMarkers();
            Invoke("OpenNativeWorldFunctions");
            yield return null;
            yield return CaptureUiFrame("ui-functions");
            Invoke("CloseNativeWorldFunctions");
            var entities = Field<IDictionary>("mapEntities");
            Invoke("Interact", entities[2307]);
            yield return new WaitForSecondsRealtime(.4f);
            string panel = Field<string>("dialoguePanelKey");
            GameObject content = renderer.Find(panel, "/" + panel + "/Content");
            Rect contentRect = ScreenRect(content);
            var writer = Field<WorldDialogueTypeWriter>("dialogueTypeWriter");
            Require(writer != null && writer.IsPlaying, "Official dialogue reveals characters over time");
            Invoke("RequestDialogueAdvance");
            Require(!writer.IsPlaying && !Field<bool>("dialogueAdvanceRequested"), "First click finishes typing and preserves the current line");
            yield return CaptureUiFrame("ui-dialogue");
            Require(contentRect.width >= Screen.width * .99f && Math.Abs(contentRect.yMin) <= 2,
                "Official dialogue SafeArea must span the viewport from the bottom: " + contentRect);
            yield return AdvanceScriptedDialogue();
            yield return CaptureUiFrame("ui-options");
            Rect textRect = ScreenRect(renderer.Find("OptionTalkDialog",
                "/OptionTalkDialog/Content/CharacterAndTalkContent/TalkContent/TalkText"));
            Require(textRect.xMin >= -2 && textRect.xMax <= Screen.width + 2 && textRect.yMax < Screen.height * .3f,
                "Dialogue text must remain inside the original bottom panel: " + textRect);
            var data = JsonUtility.FromJson<Map10RuntimeStoryData>(Resources.Load<TextAsset>("Map11/stories").text);
            var speaker = data.dialogRoles.Single(value => value.RoleId == 840402);
            var line = data.stories.SelectMany(value => value.dialogueGroups).SelectMany(value => value.Lines)
                .First(value => value.RoleId == speaker.RoleId);
            renderer.SetOptionChoicesVisible(false);
            for (int index = 0; index < 5; index++) renderer.SetNodeActive("OptionTalkDialog",
                "/OptionTalkDialog/OptionSlots/Content/OptionItem " + (index == 0 ? "" : " (" + index + ")"), false);
            Invoke("ShowDialogueContent", "OptionTalkDialog", Field<object>("optionDialoguePortraits"), speaker,
                line.RoleFaceType, line.Text, null);
            Require(Field<bool>("dialogueContentSwitchWaiting"), "Switching speaker waits for the source clip event");
            yield return new WaitForSecondsRealtime(.4f);
            Require(!Field<bool>("dialogueContentSwitchWaiting"), "Source board midpoint event releases the dialogue content");
            Field<WorldDialogueTypeWriter>("dialogueTypeWriter").StopType();
            Require(renderer.Find("OptionTalkDialog", "/OptionTalkDialog/Content/CharacterAndTalkContent/TalkContent/NpcName/NpcNameText")
                .GetComponent<TMP_Text>().text == speaker.RoleName, "Name changes at the portrait transition");
            var rightMask = renderer.Find("OptionTalkDialog", "/OptionTalkDialog/Content/CharacterAndTalkContent/CharacterGroup/RightCharacter/Mask")
                .GetComponent<RectMask2D>();
            Require(!rightMask.enabled, "Original disabled right-portrait mask must remain disabled");
            yield return CaptureUiFrame("ui-dialogue-two-speakers");
            Debug.Log("Map11 UI presentation validation passed. Scripted callbacks and rendered frames; no native input. Output: " + Root);
            FinishUiValidation();
        }

        private static void FinishUiValidation()
        {
            Invoke("DisposeRuntime");
            SessionState.SetInt(Key + ".result", 0);
            EditorApplication.isPlaying = false;
        }
    }
}
