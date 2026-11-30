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

public sealed class CurrentDungeonProbabilityFlowRunner : MonoBehaviour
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
    { if (!value) throw new InvalidOperationException("Current probability flow: " + reason); }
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
        string root = Path.Combine(work, "probability-flow-profiles-" + Guid.NewGuid().ToString("N"));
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
        home.Hud.GetType().GetMethod("OpenDailyDungeonDetail", BindingFlags.Instance | BindingFlags.NonPublic)
            .Invoke(home.Hud, new object[] { 21, (int?)0 });
        yield return new WaitForSeconds(2);
        var detail = Field<GameObject>(home.Hud, "dailyDungeonDialogRoot");
        Require(detail && detail.activeInHierarchy, "actual detail window opened");
        var attachments = detail.GetComponentsInChildren<Zjcs.Official.ProfessionUI.ItemIconAttachmentCell>(true)
            .Where(cell => cell.name == "ProbabilityGo").ToArray();
        Require(attachments.Length > 0, "actual reward preview uses current probability attachments");
        foreach (var attachment in attachments)
        {
            var layout = attachment.GetComponent<Zjcs.Official.HomeTaskUI.MultiLanguageTransformControler>();
            Require(layout && layout.LanguageTypeService != null && layout.GetLanguageGroup != null,
                "native language services bound before enable");
            Require(layout.GetLanguageGroup(Zjcs.Official.World.NativeLabelUI.Framework.LanguageType.zh_CN) == 0,
                "current Chinese language group");
            Require(attachment.GetComponentInChildren<TMPro.TMP_Text>(true).text == "概率", "current localized probability text");
            attachment.OnGameObjectPoolClear(); attachment.OnGameObjectPoolReset();
            attachment.gameObject.SetActive(false); attachment.gameObject.SetActive(true);
        }
        yield return new WaitForEndOfFrame();
        var pixels = ScreenCapture.CaptureScreenshotAsTexture();
        File.WriteAllBytes(Path.Combine(work, "current-dungeon-probability-detail.png"), pixels.EncodeToPNG());
        Object.Destroy(pixels);
        Invoke(home.Hud, "CloseDungeonDetail"); yield return null;
        home.Hud.GetType().GetMethod("OpenDailyDungeonDetail", BindingFlags.Instance | BindingFlags.NonPublic)
            .Invoke(home.Hud, new object[] { 21, (int?)0 });
        yield return new WaitForSeconds(1);
        Require(Field<GameObject>(home.Hud, "dailyDungeonDialogRoot").GetComponentsInChildren<Zjcs.Official.ProfessionUI.ItemIconAttachmentCell>(true)
            .Any(cell => cell.name == "ProbabilityGo"), "current probability re-created on detail reopen");
        Invoke(home.Hud, "CloseDungeonDetail"); yield return null;
        Object.Destroy(home.gameObject); yield return null;
        Require(errors == 0, "native probability activation, reuse and disposal have no Unity errors");
        Debug.Log("CURRENT_DUNGEON_PROBABILITY_FLOW_PASSED actual HomeFeatureRuntime detail reward preview, current probability hierarchy, language services, pool lifecycle and reopen.");
    }
}
