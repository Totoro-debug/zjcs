using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Home;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Home;
using Object = UnityEngine.Object;
using EFurniture = Zjcs.Official.HomeUI.EFurniture;

[InitializeOnLoad]
public static class HomeDecorationEntryValidation
{
    const string Active = "Zjcs.DecorationEntry.Active";
    static HomeDecorationEntryValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false)) {
                SessionState.SetFloat(Active + ".Deadline", (float)EditorApplication.timeSinceStartup + 1200);
                new GameObject("Home decoration entry checks").AddComponent<HomeDecorationEntryChecks>();
            }
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Active, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Active + ".Deadline", float.MaxValue))
                Finish(new TimeoutException("Home decoration entry timed out"));
        };
    }
    public static void Run()
    {
        string project = Environment.GetEnvironmentVariable("ZJCS_DECORATION_PROJECT");
        if (!Path.GetFullPath(Application.dataPath).Equals(Path.Combine(Path.GetFullPath(project), "Assets"), StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Use the owning isolated project");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        Zjcs.Editor.ValidationGameView.Portrait(720, 1280);
        SessionState.SetBool(Active, true); SessionState.SetFloat(Active + ".Deadline", float.MaxValue);
        EditorApplication.EnterPlaymode();
    }
    internal static void Finish(Exception error)
    {
        SessionState.SetBool(Active, false);
        if (error == null) Debug.Log("HOME_DECORATION_ENTRY_PASSED"); else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

// Full production entry; seed only its isolated starting inventory/building state.
// Bed eligibility/repair and income remain covered by HomeBedRuntimeValidation.
public sealed class HomeDecorationEntryChecks : MonoBehaviour
{
    sealed class Pointer : IHomeSceneClickPointer
    {
        public bool LeftDown { get; set; }
        public bool LeftUp { get; set; }
        public Vector2 Position { get; set; }
        public int Width => Screen.width;
        public int Height => Screen.height;
    }
    HomeFeatureRuntime home;
    string output;
    int checks, errors;
    static T Field<T>(object target, string name) => (T)target.GetType().GetField(name,
        BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance).GetValue(target);
    void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException("CHECK FAILED: " + message);
        Debug.Log("ENTRY CHECK(" + ++checks + "): " + message);
    }
    void OnLog(string message, string stack, LogType kind)
    {
        if (kind == LogType.Error || kind == LogType.Exception || kind == LogType.Assert) errors++;
    }
    IEnumerator Start()
    {
        AudioListener.volume = 0; Application.runInBackground = true;
        Application.logMessageReceived += OnLog;
        var steps = new Stack<IEnumerator>(); steps.Push(Check()); Exception error = null;
        while (steps.Count > 0) {
            object current;
            try {
                if (!steps.Peek().MoveNext()) { (steps.Pop() as IDisposable)?.Dispose(); continue; }
                current = steps.Peek().Current;
            } catch (Exception failure) { error = failure; break; }
            if (current is IEnumerator nested) steps.Push(nested); else yield return current;
        }
        while (steps.Count > 0) (steps.Pop() as IDisposable)?.Dispose();
        try { home?.Close(); home = null; } catch (Exception failure) { error ??= failure; }
        yield return null;
        Application.logMessageReceived -= OnLog;
        if (error == null && errors != 0) error = new InvalidOperationException("Runtime errors: " + errors);
        HomeDecorationEntryValidation.Finish(error);
    }
    static IEnumerator Frames(int count = 4) { for (int i = 0; i < count; i++) yield return null; }
    IEnumerator Wait(Func<bool> ready)
    {
        float deadline = Time.realtimeSinceStartup + 120, gameDeadline = Time.time + 5;
        while (!ready() && Time.realtimeSinceStartup < deadline && Time.time < gameDeadline) yield return null;
        if (!ready()) {
            if (Panel) Debug.Log("ENTRY_TRANSITION_STATE: popup=" + Panel.GetComponent<WorldPopupWindow>().State
                + " active=" + Panel.gameObject.activeInHierarchy + " view=" + Panel.ViewController.isActiveAndEnabled
                + " focus=" + Field<bool>(Panel.ViewController, "mInFocusing")
                + " timer=" + Field<float>(Panel.ViewController, "mTimer")
                + " duration=" + Field<float>(Panel.ViewController, "mDuration") + " scale=" + Time.timeScale);
            yield return Capture("entry-transition-timeout");
        }
        Require(ready(), "Original window transition completes");
        yield return Frames();
    }
    HomeSkinPanel Panel => Object.FindObjectOfType<HomeSkinPanel>();
    HomeSkinItem Card(int id) => Panel.GetComponentsInChildren<HomeSkinItem>(false)
        .Single(item => item.ItemInfo != null && item.ItemInfo.ItemInfo.ClassId == id);
    void Click(Selectable control)
    {
        Require(control && control.IsInteractable(), "Original control is interactable: " + control.name);
        Canvas.ForceUpdateCanvases();
        var rect = (RectTransform)control.transform; var canvas = control.GetComponentInParent<Canvas>();
        var camera = canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera;
        var hits = new List<RaycastResult>();
        foreach (float x in new[] { .5f, .75f, .25f, .95f, .05f })
        foreach (float y in new[] { .5f, .75f, .25f, .95f, .05f }) {
            Vector2 local = rect.rect.min + Vector2.Scale(rect.rect.size, new Vector2(x, y));
            var point = RectTransformUtility.WorldToScreenPoint(camera, rect.TransformPoint(local));
            var data = new PointerEventData(EventSystem.current) { position = point, button = PointerEventData.InputButton.Left };
            hits.Clear(); EventSystem.current.RaycastAll(data, hits);
            if (hits.Count == 0 || ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) != control.gameObject) continue;
            ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, data, ExecuteEvents.pointerDownHandler);
            ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, data, ExecuteEvents.pointerUpHandler);
            ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, data, ExecuteEvents.pointerClickHandler);
            Require(true, "Injected pointer reaches the visible original control"); return;
        }
        Require(false, "Original control is reachable through actual UI raycasts: " + control.name);
    }
    IEnumerator Capture(string name)
    {
        yield return new WaitForEndOfFrame();
        var texture = ScreenCapture.CaptureScreenshotAsTexture();
        Require(texture && texture.height > texture.width && texture.width >= 500, "Actual city renders in portrait");
        Require(texture.GetPixels32().Count(p => p.r > 230 && p.b > 230 && p.g < 25) < 20, "City/window render has no shader magenta");
        File.WriteAllBytes(Path.Combine(output, name + ".png"), texture.EncodeToPNG()); Object.Destroy(texture);
    }
    int Blocks()
    {
        var input = Field<Zjcs.Offline.HomeSceneInput.OfflineHomeSceneInput>(home, "nativeSceneInput").InputModule;
        return Field<Dictionary<int, HashSet<long>>>(input, "mBlockSignatures")
            [(int)Zjcs.Official.HomeMainUiControls.InputOperationLayer.GameObjectInput].Count;
    }
    IEnumerator Check()
    {
        output = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_DECORATION_OUTPUT"));
        string root = Path.Combine(output, "saves");
        var creation = CharacterCreationOfflineService.OpenDefault(root); string slot = creation.CreateSlot();
        var draft = creation.OpenDraft(slot); draft.name = "装潢入口测试";
        Require(creation.TryCreateCharacter(slot, draft, out string failure), "Create isolated character: " + failure);
        Require(creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out failure), "Bind initial sword");
        var slots = new ProfileSlotCatalog(root);
        var profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
        var experience = OfficialCharacterAssetCatalog.LoadDefault().Load();
        Require(profile.ApplyCharacterMutation(p => { p.Level = 30; p.SubRank = 4; p.Rank = 1;
            p.Experience = experience.CumulativeLevelExperience[30]; }, "decoration-entry:level").IsApplied, "Seed isolated progression");
        Require(profile.ApplyInventoryTransaction("decoration-entry:skin", save => {
            foreach (int id in new[] { 4215 })
                if (!OfflineInventoryOperations.Grant(save.Player, id, 1, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                    throw new InvalidOperationException("Grant isolated skin " + id);
        }).IsApplied, "Own Christmas bed in the actual player inventory");
        var pointer = new Pointer();
        home = HomeFeatureRuntime.BeginWithNativePointer(slot, root, null, pointer); home.TutorialAutoStartEnabled = false;
        Require(home.Session.Mutate("decoration-entry:bed", save => {
            save.Furniture.RemoveAll(row => row.Type == (int)EFurniture.Bed);
            save.Furniture.Add(new OfflineHomeFurnitureEntry { Type = (int)EFurniture.Bed, Owned = true });
            save.HangUps.RemoveAll(row => row.HangUpId == 1);
            save.HangUps.Add(new OfflineHomeHangUpEntry { HangUpId = 1, Unlocked = true });
        }), "Seed repaired bed only in this entry fixture");
        home.Close(); home = null; yield return Frames();
        home = HomeFeatureRuntime.BeginWithNativePointer(slot, root, null, pointer); home.TutorialAutoStartEnabled = false;
        yield return Frames(12);
        int initialBlocks = Blocks();
        var camera = home.Scene.Camera; Vector3 originalPosition = camera.transform.position; float originalSize = camera.orthographicSize;
        var actor = home.HomePlayerTransform; Require(actor, "Actual native player exists");
        actor.localPosition += new Vector3(2, 1, 0); Vector3 movedPosition = actor.localPosition;
        home.Hud.ShowHomeSkins();
        yield return Wait(() => Panel && Panel.GetComponent<WorldPopupWindow>().State == WorldPopupWindow.EState.Show);
        yield return new WaitForSecondsRealtime(.6f);
        Require(Blocks() == initialBlocks + 1, "Original panel owns a real GameObjectInput block token");
        Require(!Field<Zjcs.Offline.HomeUI.OfflineHomePlayerPanel>(home.Hud, "nativePlayerPanel").Visibility.IsShow,
            "Original player panel remains hidden through its owner visibility token");
        Require(Vector3.Distance(actor.localPosition, movedPosition) > .5f, "Actual player executes original PlayerReset graph");
        Require(Panel.GetComponentsInChildren<Component>(true).All(component => component != null), "Native hierarchy has zero missing components");
        Require(Panel.MainTabItems.Any(tab => tab.gameObject.activeInHierarchy), "Current character conditions expose original decoration tabs");
        Require(Card(4215), "Actual inventory supplies the original owned bed card");
        Click(Card(4215).ItemIcon.Button); yield return Frames(6);
        Require(home.Session.SkinOf(0, (int)EFurniture.Bed)?.SkinItemId == 4215, "Original card saves owned Christmas bed");
        Require(home.NativeFurnitureInstance(EFurniture.Bed).name == "BedChristmas(Clone)", "Actual creator replaces bed with original Christmas prefab");
        yield return Capture("entry-owned-bed");
        Click(Panel.CloseBtn); yield return Wait(() => !Panel);
        Require(Blocks() == initialBlocks, "Close releases exactly the actual panel input block");
        Require(Field<Zjcs.Offline.HomeUI.OfflineHomePlayerPanel>(home.Hud, "nativePlayerPanel").Visibility.IsShow,
            "Close restores the original player panel");
        Require(Vector3.Distance(camera.transform.position, originalPosition) < .01f && Mathf.Abs(camera.orthographicSize - originalSize) < .001f,
            "Closing restores the city camera and lens");
        Require(!camera.GetComponent<Cinemachine.CinemachineBrain>(), "Editing brain is released after source close animation");
        yield return Capture("entry-closed-bed");
        home.Hud.ShowHomeSkins(previewItemId: 4222);
        yield return Wait(() => Panel && Panel.GetComponent<WorldPopupWindow>().State == WorldPopupWindow.EState.Show);
        yield return Frames(6);
        Require(home.NativeFurnitureInstance(EFurniture.Bed).name == "BedChineseStyle(Clone)", "Unowned preview uses the actual original furniture creator");
        Require(home.Session.SkinOf(0, (int)EFurniture.Bed)?.SkinItemId == 4215 && home.Profile.InventoryCount(4222) == 0,
            "Unowned preview changes neither saved selection nor inventory");
        yield return Capture("entry-unowned-preview");
        Click(Panel.CloseBtn); yield return Wait(() => !Panel);
        Require(home.NativeFurnitureInstance(EFurniture.Bed).name == "BedChristmas(Clone)" && Blocks() == initialBlocks,
            "Closing preview restores the committed bed and actual scene input");
        home.Close(); home = null; yield return Frames();
        home = HomeFeatureRuntime.BeginWithNativePointer(slot, root, null, pointer); home.TutorialAutoStartEnabled = false;
        yield return Frames(12);
        Require(home.Session.SkinOf(0, (int)EFurniture.Bed)?.SkinItemId == 4215 && home.NativeFurnitureInstance(EFurniture.Bed).name == "BedChristmas(Clone)",
            "Cold production home reload restores the selected native bed");
        Require(home.Profile.ApplyInventoryTransaction("decoration-entry:second-skin", save => {
            if (!OfflineInventoryOperations.Grant(save.Player, 4222, 1, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                throw new InvalidOperationException("Grant second isolated skin");
        }).IsApplied, "Acquire second bed skin through actual character transaction");
        home.Hud.ShowHomeSkins(); yield return Wait(() => Panel && Panel.GetComponent<WorldPopupWindow>().State == WorldPopupWindow.EState.Show);
        Click(Card(4222).ItemIcon.Button); yield return Frames(6);
        Require(home.NativeFurnitureInstance(EFurniture.Bed).name == "BedChineseStyle(Clone)", "Repeated entry uses live profile and original creator");
        Click(Panel.CloseBtn); yield return Wait(() => !Panel);
        Require(home.Profile.ApplyInventoryTransaction("decoration-entry:complete-bed-list", save => {
            foreach (int id in new[] { 4234, 4244, 4254, 4257 })
                if (!OfflineInventoryOperations.Grant(save.Player, id, 1, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                    throw new InvalidOperationException("Grant isolated bed-list skin " + id);
        }).IsApplied, "Fill the actual player bed inventory for virtualized scrolling");
        foreach (var style in new[] { (4257, "BedHalloween"), (4201, "Bed") }) {
            home.Hud.ShowHomeSkins(); yield return Wait(() => Panel && Panel.GetComponent<WorldPopupWindow>().State == WorldPopupWindow.EState.Show);
            var list = Panel.GetComponentInChildren<HomeSkinFurnitureContent>().HomeSkinItemScrollRect;
            Button FindButton() => Panel.GetComponentsInChildren<HomeSkinItem>(false)
                .FirstOrDefault(item => item.ItemInfo != null && item.ItemInfo.ItemInfo.ClassId == style.Item1)?.ItemIcon.Button;
            yield return Zjcs.Validation.HomeCommon.HomeValidationInput.ScrollLoopIntoView(list, FindButton, Require);
            Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(FindButton(), Require); yield return Frames(3);
            Require(home.Session.SkinOf(0, (int)EFurniture.Bed)?.SkinItemId == style.Item1
                && home.NativeFurnitureInstance(EFurniture.Bed).name == style.Item2 + "(Clone)", "Virtualized original card replaces and saves native bed " + style.Item1);
            Click(Panel.CloseBtn); yield return Wait(() => !Panel);
        }
        home.Close(); home = null; yield return Frames();
        home = HomeFeatureRuntime.BeginWithNativePointer(slot, root, null, pointer); home.TutorialAutoStartEnabled = false;
        yield return Frames(12);
        Require(home.Session.SkinOf(0, (int)EFurniture.Bed)?.SkinItemId == 4201 && home.NativeFurnitureInstance(EFurniture.Bed).name == "Bed(Clone)",
            "Cold production home reload restores the default bed after the complete virtualized list");
        home.Hud.ShowHomeSkins(); yield return Wait(() => Panel && Panel.GetComponent<WorldPopupWindow>().State == WorldPopupWindow.EState.Show);
        home.Close(); home = null; yield return Frames(6);
        Require(!Object.FindObjectOfType<HomeSkinPanel>(), "Scene close tears down an open original decoration window");
        Require(errors == 0, "Production entry and teardown emit zero runtime errors");
    }
}
