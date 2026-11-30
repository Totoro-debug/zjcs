using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Official.DungeonSettlementUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Home;
using Object = UnityEngine.Object;

public sealed class CurrentDungeonResultFlowRunner : MonoBehaviour
{
    public Action<string> Completed;
    sealed class InertPointer : Zjcs.Official.HomeSceneInput.IHomeSceneClickPointer
    {
        public bool LeftDown => false;
        public bool LeftUp => false;
        public Vector2 Position => Vector2.zero;
        public int Width => Screen.width;
        public int Height => Screen.height;
    }
    int errors;
    void OnEnable() => Application.logMessageReceived += Observe;
    void OnDisable() => Application.logMessageReceived -= Observe;
    void Observe(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    static void Require(bool value, string reason)
    { if (!value) throw new InvalidOperationException("Current result flow: " + reason); }
    static void Invoke(object owner, string name)
        => owner.GetType().GetMethod(name, BindingFlags.Instance | BindingFlags.NonPublic).Invoke(owner, null);
    static T Field<T>(object owner, string name)
        => (T)owner.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).GetValue(owner);
    IEnumerator Start()
    {
        var steps = Check();
        while (true)
        {
            bool next;
            try { next = steps.MoveNext(); }
            catch (Exception failure) { Debug.LogException(failure); Completed?.Invoke(failure.ToString()); yield break; }
            if (!next) break;
            yield return steps.Current;
        }
        Completed?.Invoke(errors == 0 ? null : "Unity errors: " + errors);
    }
    IEnumerator Check()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        string root = Path.Combine(work, "result-flow-profiles-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(root);
        string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "副本结算验证";
        Require(creation.TryCreateCharacter(slot, draft, out string creationError), creationError);
        Require(creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out creationError), creationError);
        var slots = new ProfileSlotCatalog(root);
        var profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
        Require(profile.ApplyCharacterMutation(player => {
            player.Level = 40; player.CharacterName = "本地玩家"; player.InitialWeaponType = 200;
        }, "current-result-flow:setup").IsApplied, "isolated actual character setup");
        var home = HomeFeatureRuntime.BeginWithNativePointer(slot, root, null, new InertPointer());
        home.TutorialAutoStartEnabled = false;
        yield return null;
        Require(!FindObjectsOfType<MonoBehaviour>().Any(value => value.GetType().FullName == "Zjcs.Offline.Startup.OfflineStartupFlow"
            || value.GetType().FullName == "Zjcs.Presentation.CharacterCreation.CharacterCreationFlowController"),
            "existing validation bootstrap isolates the game frontend");
        var module = home.DailyDungeons;
        Require(module.TryBegin(21, 0, _ => true, (_, __) => true, (_, __, ___) => true,
            module.Catalog.settings.DailyDungeonBuyCostItemId, DateTimeOffset.UtcNow.ToUnixTimeSeconds(), out string error), "configured public route: " + error);
        var visited = new HashSet<int>();
        while (true)
        {
            int room = module.ActiveRun.currentRoomId;
            Require(visited.Add(room) && module.RecordRoomCleared(room, string.Empty), "configured route clear");
            int next = (module.FindRoom(room).nextRoomIds ?? Array.Empty<int>()).FirstOrDefault(id => id > 0 && module.FindRoom(id) != null);
            if (next == 0) break;
            Require(module.ChooseNextRoom(next), "configured route successor");
        }
        Require(module.CurrentGrade() > 0 && module.Finish(module.CurrentGrade()), "durable public pending result");
        string claim = module.PendingClaims.Last().id;
        int before = module.RemainEntries;
        Invoke(home.Hud, "OpenPendingDailyDungeonClaim");
        var panel = Field<GameObject>(home.Hud, "dailyDungeonClaimConfirmRoot");
        var view = panel.GetComponent<DailyDungeonResultPanelAdapter>();
        float deadline = Time.realtimeSinceStartup + 12;
        while ((!panel.activeInHierarchy || panel.GetComponent<WorldPopupWindow>().State != WorldPopupWindow.EState.Show)
            && Time.realtimeSinceStartup < deadline) yield return null;
        Require(panel.activeInHierarchy && view.CostMoneyContent && view.PlayerSlot.childCount == 1,
            "real runtime opened the complete native result hierarchy and local player row");
        view.LeaveEndUIBtn.onClick.Invoke(); yield return null;
        Require(!Field<GameObject>(home.Hud, "dailyDungeonClaimConfirmRoot")
            && DailyDungeonModule.Open(slots, slot).PendingClaims.Any(value => value.id == claim),
            "closing an unclaimed result preserves the existing durable local pending reward");
        Invoke(home.Hud, "OpenPendingDailyDungeonClaim");
        panel = Field<GameObject>(home.Hud, "dailyDungeonClaimConfirmRoot");
        view = panel.GetComponent<DailyDungeonResultPanelAdapter>();
        deadline = Time.realtimeSinceStartup + 12;
        while ((!panel.activeInHierarchy || panel.GetComponent<WorldPopupWindow>().State != WorldPopupWindow.EState.Show)
            && Time.realtimeSinceStartup < deadline) yield return null;
        Require(panel.activeInHierarchy, "real native window reopens the same pending result");
        var blurMask = Field<WorldWindowBlurMask>(view, "mask");
        Require(blurMask && blurMask.Canvas.sortingOrder > blurMask.Canvas.rootCanvas.sortingOrder
            && panel.GetComponent<Canvas>().sortingOrder > blurMask.Canvas.sortingOrder,
            "native result and mask both remain above the real home HUD");
        yield return new WaitForSeconds(1.5f);
        yield return new WaitForEndOfFrame();
        var diagnostics = new List<string>();
        foreach (var layer in FindObjectsOfType<Canvas>()) diagnostics.Add("Canvas " + layer.name + " order=" + layer.sortingOrder
            + " layer=" + layer.sortingLayerID + " mode=" + layer.renderMode + " override=" + layer.overrideSorting
            + " enabled=" + layer.enabled + " root=" + layer.rootCanvas.name + " camera=" + (layer.worldCamera ? layer.worldCamera.name : "null"));
        foreach (var group in panel.GetComponentsInChildren<CanvasGroup>(true)) diagnostics.Add("Group " + group.name + " active="
            + group.gameObject.activeInHierarchy + " alpha=" + group.alpha);
        File.WriteAllLines(Path.Combine(work, "current-result-window-render-state.txt"), diagnostics);
        var pixels = ScreenCapture.CaptureScreenshotAsTexture();
        File.WriteAllBytes(Path.Combine(work, "current-dungeon-result-before-claim.png"), pixels.EncodeToPNG());
        var visible = pixels.GetPixels32(); Object.Destroy(pixels);
        var panelCanvases = panel.GetComponentsInChildren<Canvas>(true); var enabledStates = panelCanvases.Select(value => value.enabled).ToArray();
        foreach (var layer in panelCanvases) layer.enabled = false;
        yield return new WaitForEndOfFrame(); pixels = ScreenCapture.CaptureScreenshotAsTexture();
        var hidden = pixels.GetPixels32(); int changedPixels = 0;
        for (int i = 0; i < visible.Length; i++) if (Math.Abs(visible[i].r-hidden[i].r)+Math.Abs(visible[i].g-hidden[i].g)+Math.Abs(visible[i].b-hidden[i].b)>30) changedPixels++;
        Object.Destroy(pixels);
        for (int i = 0; i < panelCanvases.Length; i++) panelCanvases[i].enabled = enabledStates[i];
        Require(changedPixels > 2000, "native result actually renders above its mask: changed pixels=" + changedPixels);
        view.CostMoneyContent.ClickBtn.onClick.Invoke();
        yield return new WaitForSeconds(.8f);
        var confirmation = Object.FindObjectsOfType<WorldConfirmDialog>().SingleOrDefault(dialog => dialog.gameObject.activeInHierarchy);
        Require(confirmation, "native claim opens the shared real confirmation");
        confirmation.ConfirmBtn.onClick.Invoke();
        yield return new WaitForSeconds(4);
        Require(view.CostMoneyContent.IsAlreadyGetReward && module.RemainEntries < before
            && !module.PendingClaims.Any(value => value.id == claim), "real inventory/count transaction through native confirmation");
        Require(panel.GetComponentInChildren<DailyDungeonResultPlayerRowAdapter>(true).ChestOpened,
            "actual current native chest animation reached its reveal callback");
        Require(blurMask.Canvas.sortingOrder > blurMask.Canvas.rootCanvas.sortingOrder,
            "closing the real confirmation preserves the native result-mask layer");
        yield return new WaitForEndOfFrame(); pixels = ScreenCapture.CaptureScreenshotAsTexture();
        File.WriteAllBytes(Path.Combine(work, "current-dungeon-result-after-claim.png"), pixels.EncodeToPNG()); Object.Destroy(pixels);
        int remaining = module.RemainEntries;
        view.CostMoneyContent.ClickBtn.onClick.Invoke();
        Require(module.RemainEntries == remaining, "received control prevents duplicate deductions");
        view.LeaveEndUIBtn.onClick.Invoke(); yield return null;
        Require(!Field<GameObject>(home.Hud, "dailyDungeonClaimConfirmRoot"), "native close button releases the actual result window");
        Require(!DailyDungeonModule.Open(slots, slot).PendingClaims.Any(value => value.id == claim), "cold module reopen preserves completion");
        Object.Destroy(home.gameObject); yield return null;
        Require(errors == 0, "complete native result lifecycle has no Unity errors");
        Debug.Log("CURRENT_DUNGEON_RESULT_FLOW_PASSED real HomeFeatureRuntime, current native full window, actual player/chest, public receipt, shared confirmation, inventory/count transaction, duplicate guard, close and cold reopen.");
    }
}
