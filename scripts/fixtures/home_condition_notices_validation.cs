using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Offline.Home;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.HomeNativeAssets;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.HomeConditionNotices;
using Zjcs.Official.HomeConditions;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeUI;
using Zjcs.Official.Partners;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Presentation.Home;
using ConditionType = Zjcs.Official.HomeConditions.HomeConditionRules.ConditionType;
using ItemType = Zjcs.Official.HomeConditions.HomeConditionRules.ItemType;
using Rank = Zjcs.Official.HomeConditions.HomeConditionRules.Rank;
using SubRank = Zjcs.Official.HomeConditions.HomeConditionRules.SubRank;
using Object = UnityEngine.Object;

public static class HomeConditionNoticesValidation
{
    const string Key = "Zjcs.HomeConditionNoticesValidation";
    static bool started; static int checks, errors; static string output;
    static void Need(bool value, string message) { if (!value) throw new Exception(message); checks++; }
    static T Field<T>(object owner, string name) => (T)owner.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).GetValue(owner);
    public static void Run()
    {
        var prior = Environment.GetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION");
        SessionState.SetBool(Key + ".hadEnv", prior != null); SessionState.SetString(Key + ".env", prior ?? "");
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        SessionState.SetBool(Key, true); SessionState.SetInt(Key + ".result", 1);
        SessionState.SetFloat(Key + ".deadline", (float)EditorApplication.timeSinceStartup + 300);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); Hook(); EditorApplication.isPlaying = true;
    }
    [InitializeOnLoadMethod] static void Hook()
    {
        if (!SessionState.GetBool(Key, false)) return;
        started = false; Application.logMessageReceived -= Observe; Application.logMessageReceived += Observe;
        EditorApplication.update -= Tick; EditorApplication.update += Tick;
        EditorApplication.playModeStateChanged -= Mode; EditorApplication.playModeStateChanged += Mode;
    }
    static void Mode(PlayModeStateChange state)
    {
        if (state != PlayModeStateChange.EnteredEditMode || !SessionState.GetBool(Key, false)) return;
        SessionState.SetBool(Key, false); Application.logMessageReceived -= Observe; EditorApplication.update -= Tick; EditorApplication.playModeStateChanged -= Mode;
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", SessionState.GetBool(Key + ".hadEnv", false) ? SessionState.GetString(Key + ".env", "") : null);
        EditorApplication.Exit(SessionState.GetInt(Key + ".result", 1));
    }
    static void Observe(string message, string stack, LogType type) { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    static void Tick()
    {
        if (EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".deadline", 0)) { Debug.LogError("Original condition notices timed out"); EditorApplication.Exit(1); return; }
        if (started || !EditorApplication.isPlaying || EditorApplication.isCompiling) return;
        started = true; new GameObject("Original condition notices").AddComponent<Runner>().StartCoroutine(Verify());
    }
    sealed class Runner : MonoBehaviour { }
    static IEnumerator Verify()
    {
        var stack = new Stack<IEnumerator>(); stack.Push(Steps());
        while (stack.Count > 0)
        {
            object value = null; Exception failure = null;
            try { var current = stack.Peek(); if (!current.MoveNext()) { stack.Pop(); continue; } value = current.Current; if (value is IEnumerator nested) { stack.Push(nested); continue; } }
            catch (Exception caught) { failure = caught; }
            if (failure != null) { Debug.LogException(failure); break; }
            yield return value;
        }
        if (stack.Count == 0 && errors == 0) { Debug.Log("HOME_CONDITION_NOTICES_PASSED: " + checks + " checks; original selection, real current predicates/text, authored native notice, rendering and cleanup"); SessionState.SetInt(Key + ".result", 0); }
        foreach (var step in stack) (step as IDisposable)?.Dispose();
        EditorApplication.isPlaying = false;
    }

    sealed class Player : IHomeConditionPlayer
    {
        public int Level, ProfessionRank; public bool Treasure;
        public int BaseLevel => Level; public int SubRank => 1;
        public long GetItemAmount(int id) => 0;
        public bool IsMapAccessible(int id) => false; public bool RegionIsActived(int map, int region) => false; public bool HasNpc(int id) => false;
        public int GetHighestUnlockedProfessionRank() => ProfessionRank;
        public IEnumerable<HomeConditionItem> GetInventoryItems() { if (Treasure) yield return new HomeConditionItem((int)ItemType.Treasure, 1); }
        public int GetStoryCount(string key) => 0; public bool IsAnyGoddessActived() => false; public int GetStageCount(int id) => 0;
    }
    sealed class NoticeCondition : IHomeNoticeCondition
    {
        public ConditionType Type { get; set; } public bool Met; public long Target;
        public List<IHomeNoticeCondition> Children = new List<IHomeNoticeCondition>();
        public bool IsComposite => Type == ConditionType.CompositeAnd || Type == ConditionType.CompositeOr;
        public bool IsMet() => Met; public (long current, long target) GetProgress() => (0, Target);
        public List<IHomeNoticeCondition> GetConditions() => Children;
        public int Day { get; set; } public SubRank SubRank => SubRank.Blackiron1; public Rank Rank => Rank.Blackiron; public ItemType ItemType => ItemType.Treasure;
    }
    sealed class NoticeServices : IHomeNoticeServices
    {
        public HomeNoticeSettings Settings { get; set; }
        public DateTime Now = new DateTime(2026, 1, 1, 23, 59, 59);
        public DateTime CreateTime => new DateTime(2026, 1, 1, 12, 0, 0);
        public DateTime GetDateTime() => Now; public Rank MyPlanesRank => Rank.Bronze;
        public string Text(string key) => key;
        public string Format(string key, params object[] args) => key + ":" + string.Join(",", args.Select(value => value.ToString()));
        public object CultureTextArg(string key) => key;
        public int Failures, Unsupported;
        public void ReportFailure(Exception failure) { Failures++; }
        public void UnsupportedCondition(ConditionType type) { Unsupported++; }
    }
    static void Selection()
    {
        var service = new NoticeServices { Settings = new HomeNoticeSettings(new[] { ConditionType.HasItemType, ConditionType.Level }) };
        var first = new NoticeCondition { Type = ConditionType.Level, Target = 3, Met = true };
        var duplicate = new NoticeCondition { Type = ConditionType.Level, Target = 99 };
        var item = new NoticeCondition { Type = ConditionType.HasItemType };
        var nested = new NoticeCondition { Type = ConditionType.CompositeOr, Children = new List<IHomeNoticeCondition> { first, item, duplicate } };
        var root = new NoticeCondition { Type = ConditionType.CompositeAnd, Children = new List<IHomeNoticeCondition> { nested } };
        var and = ConditionNoticeFactory.Create(service, root); var calls = new List<string>();
        and.OnNoticeTxtUpdate = (key, args) => calls.Add(key + ":" + string.Join(",", args)); and.Refresh();
        Need(calls.SequenceEqual(new[] { "home_notice_CompositeAnd_ui:0", "home_notice_itemType_Treasure_ui:" }), "AND flattens nested OR, deduplicates by first type, sorts and emits base before selected text");
        Need(and.MessageTip() == "home_notice_itemType_Treasure_tip", "AND click feedback follows the selected unmet notice");
        item.Met = true; calls.Clear(); and.Refresh();
        Need(calls.Last() == "home_notice_itemType_Treasure_ui:", "AND retains its previous selection when all recognized children are met, as the original does");
        first.Met = false; and.Refresh(); Need(calls.Last() == "home_notice_Level_ui:3", "AND keeps the first level rather than the later duplicate");
        var or = ConditionNoticeFactory.Create(service, nested); calls.Clear(); or.OnNoticeTxtUpdate = (key, args) => calls.Add(key); or.Refresh();
        Need(calls.Last() == "home_notice_itemType_Treasure_ui", "OR chooses its first sorted child even when that child is met");
        Need(!or.OnUpdate(1), "OR forwards the selected non-timed notice update");
        var unknown = ConditionNoticeFactory.Create(service, new NoticeCondition { Type = ConditionType.MapUnlock });
        Need(unknown == null && service.Unsupported == 1, "Unsupported notices return null without inventing generic UI");
        var plain = ConditionNoticeFactory.Create(service, first); plain.OnNoticeTxtUpdate = (_, __) => throw new Exception("callback fixture"); plain.Refresh();
        Need(service.Failures == 1, "The original callback error boundary reports and swallows a failed text handler");
        var day = ConditionNoticeFactory.Create(service, new NoticeCondition { Type = ConditionType.RegisteredDays, Day = 1 });
        string last = null; object[] parameters = null; day.OnNoticeTxtUpdate = (key, args) => { last = key; parameters = args; }; day.Refresh();
        Need(last == "home_notice_minute_ui" && Convert.ToInt64(parameters[0]) == 1, "Registration countdown retains midnight anchoring, extra second and one-minute minimum");
        Need(!day.OnUpdate(1) && day.OnUpdate(1), "The original countdown retains its extra second and requests condition refresh at expiry");
        service.Now = new DateTime(2026, 1, 1, 0, 0, 0); day.Refresh();
        Need(last == "home_notice_day_ui" && Convert.ToInt64(parameters[0]) == 1, "Registration countdown retains the day threshold");
        service.Now = new DateTime(2026, 1, 1, 22, 0, 0); day.Refresh();
        Need(last == "home_notice_hour_ui" && Convert.ToInt64(parameters[0]) == 2, "Registration countdown retains the hour threshold");
    }
    sealed class Predicate : IHomeFurnitureCondition { public Func<bool> Test; public bool IsMet() => Test(); }
    sealed class Token : IDisposable { public Action End; public void Dispose() { var action = End; End = null; action?.Invoke(); } }
    sealed class Host : IHomeFurnitureServices, IHomeFurniturePlayer
    {
        public OfflineHomeNoticeFactory Notices; public int Subscriptions, TimeSubscriptions; public string Message;
        Action<long> time; public void Changed() => time?.Invoke(0);
        public bool InMyHome { get; set; } = true; public IHomeFurniturePlayer Player => this; public IHomeFurniturePlayerData PlayerData => this;
        public event Action<long> OnDebugTimeOffset { add { time += value; TimeSubscriptions++; } remove { time -= value; TimeSubscriptions--; } }
        public event Action<EFurniture> OnRepairFurniture { add { } remove { } }
        public IHomeFurnitureConditionNotice CurrentNotice;
        public IHomeFurnitureConditionNotice CreateConditionNotice(IHomeFurnitureCondition condition) => CurrentNotice;
        public IDisposable SubscribeCondition(IHomeFurnitureCondition condition, Action callback) { Subscriptions++; return new Token { End = () => Subscriptions-- }; }
        public void SystemMessage(string message) => Message = message;
        public DateTime GetDateTime() => Notices.GetDateTime(); public DateTime GetDailyResetTimeFromDate(DateTime time) => time.Date;
        public bool HasFurniture(EFurniture type) => false; public bool HasStartedStory(string story) => false;
        public bool IsMetFurnitureRepairCondition(FurnitureInfo info) => info.UnlockCondition.IsMet(); public bool IsMetFurnitureNoticeCondition(FurnitureInfo info) => info.RepairNoticeCondition.IsMet();
        public FurnitureInfo GetFurnitureInfo(EFurniture type) => throw new Exception("Not used by the notice");
        public IDisposable SubscribePostHomeChange(Action callback) => throw new Exception("Not used by the notice");
        public void RegisterAwardHandler(Func<HomeFurnitureAward, bool> handler) => throw new Exception("Not used by the notice"); public void RemoveAwardHandler(Func<HomeFurnitureAward, bool> handler) => throw new Exception("Not used by the notice");
        public bool CheckFunctionDisabled(EFurniture type) => false; public void ShowError(int id) => throw new Exception("Not used by the notice");
        public void PopupRepair(EFurniture type, bool build) => throw new Exception("Not used by the notice"); public void PopupPlayerBag() => throw new Exception("Not used by the notice"); public void PopupTreasurePanel() => throw new Exception("Not used by the notice");
        public void DoStoryAction(Action action) => throw new Exception("Not used by the notice"); public IHomeFurnitureStoryContext CreateStoryContext(string owner) => throw new Exception("Not used by the notice");
        public void PlayStory(IHomeFurnitureStoryContext context, string name) => throw new Exception("Not used by the notice"); public void DisposeStory(IHomeFurnitureStoryContext context) => throw new Exception("Not used by the notice");
        public bool IsFunctionLimit(int type) => false; public void PopupNpcPanel(int tab = 0) => throw new Exception("Not used by the notice"); public void RefreshDailyDialogues(bool invoke) => throw new Exception("Not used by the notice");
    }
    static IEnumerator Capture(HomeNotice notice)
    {
        var text = Field<WorldMultiLanguageText>(notice, "mRepairNoticeTxt"); var tmp = text.GetComponent<TMP_Text>(); tmp.ForceMeshUpdate();
        var bounds = tmp.GetComponent<Renderer>().bounds;
        var go = new GameObject("Authored notice capture"); var camera = go.AddComponent<Camera>(); camera.orthographic = true; camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = new Color(.13f, .17f, .23f, 1); camera.transform.position = bounds.center + Vector3.back * 20; camera.nearClipPlane = .01f; camera.farClipPlane = 100;
        camera.orthographicSize = Mathf.Max(bounds.extents.y, bounds.extents.x / 2f) * 1.2f; camera.aspect = 2;
        var target = new RenderTexture(768, 384, 24); target.Create(); camera.targetTexture = target; yield return null; yield return null;
        var previous = RenderTexture.active; RenderTexture.active = target; var image = new Texture2D(768, 384, TextureFormat.RGBA32, false); image.ReadPixels(new Rect(0, 0, 768, 384), 0, 0); image.Apply(); RenderTexture.active = previous;
        File.WriteAllBytes(Path.Combine(output, "authored-profession-notice.png"), image.EncodeToPNG()); var pixels = image.GetPixels32(); var cornerPixel = pixels[0];
        Need(pixels.Count(value => Mathf.Abs(value.r - cornerPixel.r) + Mathf.Abs(value.g - cornerPixel.g) + Mathf.Abs(value.b - cornerPixel.b) > 35) > 100, "The original native notice actually renders its current Chinese text");
        int visible = pixels.Count(value => Mathf.Abs(value.r - cornerPixel.r) + Mathf.Abs(value.g - cornerPixel.g) + Mathf.Abs(value.b - cornerPixel.b) > 35);
        Need(pixels.Count(value => value.r > 180 && value.g > 180 && value.b > 180) > visible / 10, "The authored outline must preserve the visible white glyph faces");
        camera.targetTexture = null; target.Release(); Object.Destroy(target); Object.Destroy(image); Object.Destroy(go);
    }
    static IEnumerator Steps()
    {
        var setup = JObject.Parse(File.ReadAllText(Path.Combine(Application.dataPath, "Editor/HomeConditionNoticesValidation/source.json"))); output = (string)setup["output"];
        Selection();
        var configuration = ScriptableObject.CreateInstance<OfficialCurrentHomeRuleAssetCatalog>(); configuration.configuration = new TextAsset(File.ReadAllText((string)setup["rules"]));
        var partners = new PartnerConditionRules(name => name == "npc" ? Enumerable.Empty<Dictionary<string, object>>() : configuration.Rows(name));
        var player = new Player(); var notices = new OfflineHomeNoticeFactory(configuration, partners, () => player, File.ReadAllText((string)setup["notices"]), () => new DateTime(2026, 1, 1), () => new DateTime(2026, 1, 2));
        Need(notices.Settings.GetHomeNoticeSortOrder(ConditionType.Level) == 1 && notices.Settings.GetHomeNoticeSortOrder(ConditionType.HasItemType) == 4, "Actual current native settings supply priority rather than enum order");
        foreach (var row in configuration.Rows("furniture")) { var notice = notices.Create((Dictionary<string, object>)row["UnlockCondition"]); if (notice != null) { notice.Refresh(); notice.MessageTip(); } Need(notice != null || (string)((Dictionary<string, object>)row["UnlockCondition"])["_type"] == "NoneCondition", "Each real building selects its original supported unlock notice"); }
        var workbench = configuration.Rows("furniture").Single(row => Convert.ToInt32(row["ClassId"]) == 4001);
        var workbenchNotice = notices.Create((Dictionary<string, object>)workbench["UnlockCondition"]); workbenchNotice.Refresh();
        Need(workbenchNotice.MessageTip() == "达到30级可解锁该功能", "Workbench OR selects the original sorted level notice");
        var statue = (Dictionary<string, object>)configuration.Rows("furniture").Single(row => Convert.ToInt32(row["ClassId"]) == 4004)["UnlockCondition"];
        var statueNotice = notices.Create(statue); statueNotice.Refresh(); Need(statueNotice.MessageTip() == "前往初始岛五寻找神秘老者晋级职业", "Goddess statue uses its actual profession notice rather than a generic fallback");
        var exactPredicates = configuration.CreateConditions(partners); var statueCondition = new Predicate { Test = () => exactPredicates.IsMet(statue, player) };
        var template = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Official/Home/Bed/Native/Bed.prefab").GetComponentInChildren<HomeNotice>(true);
        Need(template && Field<WorldMultiLanguageText>(template, "mRepairNoticeTxt").transform.IsChildOf(template.transform), "The original prefab owns the complete notice/text subtree");
        var host = new Host { Notices = notices, CurrentNotice = statueNotice }; GameObject root;
        var language = new OfflineHomeNativeLanguage(); var groups = OfflineHomeNativeLanguage.CreateGroups();
        var originalFont = AssetDatabase.LoadAssetAtPath<TMP_FontAsset>("Assets/Official/Partners/UI/Card/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic_0.asset");
        Need(originalFont && AssetDatabase.AssetPathToGUID(AssetDatabase.GetAssetPath(originalFont)) == "b088a249154abaf4e9a07cad25d5aef4", "Use the exact shared Chinese font selected by the production home HUD catalog");
        using var fontOwner = new OfflineUiFontInstance(originalFont);
        var font = fontOwner.Font;
        var sourceFont = AssetDatabase.LoadAssetAtPath<Font>("Assets/Official/Commerce/Art/fonts/FZY4K.ttf");
        Need(sourceFont, "Bind the actual original Chinese TTF, as the shared native font service does");
        typeof(TMP_FontAsset).GetField("m_SourceFontFile", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(font, sourceFont);
        Need("职业晋级解锁".All(value => font.HasCharacter(value, true, true)), "The actual home font contains every profession-notice glyph");
        using (var factory = new HomeNativePrefabFactory(instance => {
            instance.GetComponent<HomeNotice>().Services = host;
            foreach (var text in instance.GetComponentsInChildren<WorldMultiLanguageText>(true)) { text.Localizer = notices.Text; text.FontProvider = () => font; text.GetComponent<TMP_Text>().font = font; }
            foreach (var control in instance.GetComponentsInChildren<MultiLanguageTMPControler>(true)) { control.LanguageGroupConfig = groups; control.LanguageTypeService = language; }
        }))
        {
            root = factory.Instantiate(template.gameObject, null, false); root.SetActive(true); var native = root.GetComponent<HomeNotice>();
            int unlocked = 0; native.Init(new Predicate { Test = () => true }, statueCondition, null, () => unlocked++); yield return null;
            var text = Field<WorldMultiLanguageText>(native, "mRepairNoticeTxt");
            Need(native.ShowNotice && text.Text == "<size=46>职业晋级</size>解锁", "The authored native text receives the actual original profession key and size markup");
            native.ShowConditionTip(); Need(host.Message == statueNotice.MessageTip(), "The original native click feedback uses the same selected notice");
            Need(host.TimeSubscriptions == 1, "The original notice subscribes once to its actual host clock event");
            yield return Capture(native);
            host.InMyHome = false; host.Changed(); Need(!native.ShowNotice, "The original viewed-home gate hides the notice"); host.InMyHome = true; host.Changed();
            player.ProfessionRank = 1; host.Changed(); Need(!native.ShowNotice && unlocked == 1, "The actual original condition predicate unlocks and hides the native notice once");
            host.Changed(); Need(unlocked == 1, "Repeated native condition refresh cannot replay unlock feedback");
            Object.Destroy(root); yield return null; Need(host.TimeSubscriptions == 0 && host.Subscriptions == 0, "Native notice teardown releases clock and condition subscriptions");
        }
        Object.Destroy(configuration); Object.Destroy(groups);
    }
}
