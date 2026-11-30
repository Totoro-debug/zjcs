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

public sealed class CurrentDungeonNodeRewardFlowRunner : MonoBehaviour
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
    { if (!value) throw new InvalidOperationException("Current node reward flow: " + reason); }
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
        string root = Path.Combine(work, "node-reward-flow-profiles-" + Guid.NewGuid().ToString("N"));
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
        var node = home.NpcAdventure.FirstNode;
        int expected = (node.base_add_count > 0 ? 1 : 0) + (node.base_add_percent > 0 ? 1 : 0) + (node.extra_probability_add > 0 ? 1 : 0);
        Require(expected > 0, "configured adventure node has reward additions");
        var show = home.Hud.GetType().GetMethod("ShowNpcAdventureBattleResult", BindingFlags.Instance | BindingFlags.NonPublic);
        var emptyRewards = Array.CreateInstance(show.GetParameters()[2].ParameterType.GetGenericArguments()[0], 0);
        show.Invoke(home.Hud, new object[] { node, true, emptyRewards, (Action)(() => {}) });
        yield return new WaitForSeconds(2);
        var panel = Field<GameObject>(home.Hud, "npcAdventureResultRoot");
        var rows = panel.GetComponentsInChildren<NpcAdventureNodeRewardItem>(true);
        Require(rows.Length == expected, "actual native rows for every configured nonzero node addition");
        foreach (var row in rows)
        {
            Require(row.Label && !string.IsNullOrEmpty(row.Label.GetComponent<TMPro.TMP_Text>().text), "serialized native label shows local reward value");
            string displayed = row.Label.GetComponent<TMPro.TMP_Text>().text;
            Require(!displayed.Contains("PropType.") && !displayed.Contains("{0}"), "official property template resolved before rendering");
            row.gameObject.SetActive(false); row.gameObject.SetActive(true);
        }
        yield return new WaitForEndOfFrame();
        var pixels = ScreenCapture.CaptureScreenshotAsTexture();
        File.WriteAllBytes(Path.Combine(work, "current-dungeon-node-reward-result.png"), pixels.EncodeToPNG()); Object.Destroy(pixels);
        Invoke(home.Hud, "CloseNpcAdventureBattleResult"); yield return null;
        show.Invoke(home.Hud, new object[] { node, false, emptyRewards, (Action)(() => {}) });
        yield return new WaitForSeconds(.5f);
        Require(!Field<GameObject>(home.Hud, "npcAdventureResultRoot").GetComponentsInChildren<NpcAdventureNodeRewardItem>(true).Any(), "lost battle omits node-addition rows");
        Invoke(home.Hud, "CloseNpcAdventureBattleResult"); yield return null;
        show.Invoke(home.Hud, new object[] { node, true, emptyRewards, (Action)(() => {}) });
        yield return new WaitForSeconds(.5f);
        Require(Field<GameObject>(home.Hud, "npcAdventureResultRoot").GetComponentsInChildren<NpcAdventureNodeRewardItem>(true).Length == expected,
            "current rows re-created on result reopen");
        Invoke(home.Hud, "CloseNpcAdventureBattleResult"); yield return null;
        Object.Destroy(home.gameObject); yield return null;
        Require(errors == 0, "native node reward activation, close and reopen have no Unity errors");
        Debug.Log("CURRENT_DUNGEON_NODE_REWARD_FLOW_PASSED actual HomeFeatureRuntime result presenter, current node reward hierarchy, actual configured additions, win/loss visibility, close and reopen.");
    }
}
