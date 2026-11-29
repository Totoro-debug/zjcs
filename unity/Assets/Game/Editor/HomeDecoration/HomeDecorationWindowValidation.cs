using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.Home;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.HomeDecorationUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.HomeScreenUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;
using EFurniture = Zjcs.Official.HomeUI.EFurniture;
using DragControllerBase = Zjcs.Official.HomeCamera.DragControllerBase;
using DragControllerData = Zjcs.Official.HomeCamera.DragControllerData;

[InitializeOnLoad]
public static class HomeDecorationWindowValidation
{
    const string Active = "Zjcs.DecorationWindow.Active";
    static HomeDecorationWindowValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false)) {
                SessionState.SetFloat(Active + ".Deadline", (float)EditorApplication.timeSinceStartup + 180);
                new GameObject("Native decoration window checks").AddComponent<HomeDecorationWindowChecks>();
            }
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Active, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Active + ".Deadline", float.MaxValue))
                Finish(new TimeoutException("Native decoration window timed out"));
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
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Active, false);
        if (error == null) Debug.Log("HOME_DECORATION_WINDOW_PASSED"); else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

// Actual recovered UI, fonts, icons, pools, controllers and durable saves.
// Scene/actor/camera operations are observed boundaries, not production-scene acceptance.
public sealed class HomeDecorationWindowChecks : MonoBehaviour
{
    sealed class Info : IProfessionItemInfo
    {
        readonly Dictionary<string, object> row;
        public Info(Dictionary<string, object> row) { this.row = row; }
        public int ClassId => Convert.ToInt32(row["ClassId"]);
        public string Icon => (string)row["RawIcon"];
        public string IconEffect => (string)row["IconEffect"];
        public Quality Quality => (Quality)Convert.ToInt32(row["Quality"]);
        public bool CanOverlap => (bool)row["CanOverlap"];
        public object GetFakeIcon() => throw new InvalidOperationException("A recovered decoration icon failed to load: " + ClassId);
    }
    sealed class Scene : IOfflineHomeDecorationScene, ICameraControlManager, IInputOperationModule
    {
        public OfflineHomeDecorationWindow Window;
        public Func<FunctionType, bool> Limit;
        public HomeDecorationDragProbe Drag;
        public readonly List<string> Calls = new List<string>();
        public readonly List<HomeSkinPreviewData> Previews = new List<HomeSkinPreviewData>();
        readonly Dictionary<Type, Delegate> listeners = new Dictionary<Type, Delegate>();
        public CameraControlBrain ControlBrain { get; private set; }
        public Zjcs.Official.HomeCamera.SafeAction<Vector3> ViewPosUpdated { get; } = new Zjcs.Official.HomeCamera.SafeAction<Vector3>();
        public Zjcs.Official.HomeCamera.SafeAction<float> ViewSizeUpdated { get; } = new Zjcs.Official.HomeCamera.SafeAction<float>();
        public void Init(CameraControlBrain brain) { ControlBrain = brain; }
        public void HookOnInput<T>(Action<T> callback) where T : IInputOperationResult => listeners.Add(typeof(T), callback);
        public void UnhookOnInput<T>(Action<T> callback) where T : IInputOperationResult {
            if (!listeners[typeof(T)].Equals(callback)) throw new InvalidOperationException("Remove the exact view input callback");
            listeners.Remove(typeof(T));
        }
        public int Listeners => listeners.Count;
        public DragControllerBase CurrentDragController => Drag;
        public HomeViewControlConfig ViewControlConfig => Resources.Load<HomeViewControlConfig>("Home/Decoration/HomeViewControlConfig");
        public bool BloomEnabled => false;
        public bool HasFurniture(EFurniture type) => type == EFurniture.Bed;
        public void Preview(HomeSkinPreviewData preview) => Previews.Add(preview);
        public void SelectionSaved() => Calls.Add("saved");
        public void SystemMessage(string key) => Calls.Add(key);
        public void ForceExecuteBehaviour(string name, HomeCharacterType kind, int id, bool finish) => Calls.Add(kind + ":" + name + ":" + finish);
        public void SetHomeSceneUIActive(bool active) => Calls.Add("scene:" + active);
        public void SetActiveUIVisible(UIBase owner, bool visible) => Calls.Add("hud:" + visible);
        public void SetShowTipDot(bool show) => Calls.Add("tip:" + show);
        public long BlockGameObjectInput() { Calls.Add("block"); return 941; }
        public void UnblockInput(long token) => Calls.Add("unblock:" + token);
        public bool IsFunctionLimit(FunctionType type) => Limit(type);
        public void CloseWindow(GameObject root) => Window.Close(root);
    }
    sealed class Icons : IProfessionItemIconContext, IProfessionItemColors
    {
        public OfflineHomeCurrencyAssets Assets;
        public OfflineHomeDecorationCatalog Catalog;
        public OfflineHomeDecorationPanelServices Services;
        public OfflineHomeDecorationTexts Texts;
        public ItemIconConfig Config => Assets.iconConfig;
        public Object GrayConfig => null;
        public IProfessionItemColors Colors => this;
        public IProfessionItemPlayer Player => Services;
        public Color Green => Assets.Green;
        public Color White => Assets.White;
        public Color LightRed => Assets.LightRed;
        public Color GetTextColor(ThemeColorType theme, ColorType type) => Assets.TextColor(theme, type);
        public IProfessionItemInfo GetItemInfo(int id) => Catalog.GetItemInfo(id);
        public object Compact(long amount) => CultureNumberArg.Compact(amount);
        public object CultureText(string key) => Texts.Text(key);
        public string GetItemNameKey(int id) => "item_" + id + "_name";
        static Exception Unexpected() => new InvalidOperationException("Unexpected non-decoration ItemIcon service");
        public bool TryGetSourceData(int id, out IReadOnlyList<IProfessionItemSource> sources) { throw Unexpected(); }
        public bool CanMerge(int id, bool recursion) => throw Unexpected();
        public object GetLocationInfos(int id) => throw Unexpected();
        public void SetUIGray(Object config, GameObject target, bool gray) => throw Unexpected();
        public void SetSoundSwitch(ProfessionItemSoundSwitch sound, GameObject emitter) => throw Unexpected();
        public GameObject Instantiate(GameObject prefab, Transform parent, EUIInstantiateFlag flag = EUIInstantiateFlag.All) => throw Unexpected();
        public void InstantiateAsync(string prefab, Transform parent, Action<GameObject> callback) => throw Unexpected();
        public void PopupInfoDialog(IProfessionItemData data, IWindowOperator owner, long required, Action<GameObject> callback) => throw Unexpected();
        public void PopupInfoDialog(IProfessionItemInfo info, IWindowOperator owner, long required, Action<GameObject> callback) => throw Unexpected();
    }
    sealed class SoundProbe : IProfessionSoundHost
    {
        public readonly List<(uint Event, GameObject Emitter)> Events = new List<(uint, GameObject)>();
        public uint PostEvent(uint id, GameObject emitter) { Events.Add((id, emitter)); return (uint)Events.Count; }
    }
    int checks, errors;
    string output;
    Camera renderCamera;
    RenderTexture target;
    OfflineHomeDecorationWindow window;
    ItemIconAttachmentManager attachments;
    FontAssetFontService fonts;
    SoundProbe sounds = new SoundProbe();
    void Require(bool result, string message) { if (!result) throw new InvalidDataException(message); Debug.Log("WINDOW_CHECK(" + (++checks) + "): " + message); }
    void Observe(string message, string stack, LogType type) { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    IEnumerator Start()
    {
        AudioListener.volume = 0; Application.runInBackground = true;
        Application.logMessageReceived += Observe;
        var steps = Check();
        while (true) {
            object current;
            try { if (!steps.MoveNext()) break; current = steps.Current; }
            catch (Exception error) { Application.logMessageReceived -= Observe; HomeDecorationWindowValidation.Finish(error); yield break; }
            yield return current;
        }
        Application.logMessageReceived -= Observe;
        HomeDecorationWindowValidation.Finish(errors == 0 ? null : new Exception("Unexpected native window errors: " + errors));
    }
    IEnumerator Wait(Func<bool> condition)
    {
        double deadline = Time.realtimeSinceStartupAsDouble + 12;
        while (!condition() && Time.realtimeSinceStartupAsDouble < deadline) yield return null;
        Require(condition(), "Native window reaches the requested controller state");
        for (int i = 0; i < 4; i++) yield return null;
    }
    HomeSkinItem[] Items() => window.Root.GetComponentsInChildren<HomeSkinItem>(false).Where(item => item.ItemInfo != null).ToArray();
    void Click(GameObject root)
    {
        var rect = root.GetComponent<RectTransform>();
        var data = new PointerEventData(EventSystem.current) { button = PointerEventData.InputButton.Left,
            position = RectTransformUtility.WorldToScreenPoint(renderCamera, rect.TransformPoint(rect.rect.center)) };
        var hits = new List<RaycastResult>(); EventSystem.current.RaycastAll(data, hits);
        Require(hits.Count > 0 && ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) == root,
            "Native graphic raycast reaches the visible control before injecting its click");
        var expected = root.GetComponents<UIClickSound>().Where(sound => sound.enabled).Select(sound => sound.AkEvent)
            .Concat(root.GetComponents<ButtonSound>().Where(sound => sound.enabled).Select(sound => sound.ClickEvent))
            .Where(sound => sound != null && sound.IsValid).ToArray();
        int previous = sounds.Events.Count;
        Require(ExecuteEvents.Execute(root, data, ExecuteEvents.pointerClickHandler), "Injected pointer click reaches the native control");
        Require(sounds.Events.Count == previous + expected.Length && expected.All(sound =>
            sounds.Events.Skip(previous).Contains((sound.Id, root)) && sound.PlayingId > 0),
            "Native click posts its original events/emitter and retains their playing IDs");
    }
    void Capture(string name)
    {
        Canvas.ForceUpdateCanvases();
        var previous = RenderTexture.active;
        var texture = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false);
        try {
            RenderTexture.active = target;
            texture.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0); texture.Apply();
            var pixels = texture.GetPixels32();
            Require(pixels.Count(p => p.r > 230 && p.b > 230 && p.g < 25) < 20, "Actual native window frame has no shader magenta");
            Require(pixels.Count(p => p.r > 50 || p.g > 50 || p.b > 50) > 10000, "Native window actually renders into the portrait target");
            File.WriteAllBytes(Path.Combine(output, name + ".png"), texture.EncodeToPNG());
        } finally { RenderTexture.active = previous; Destroy(texture); }
    }
    static OfflineHomeIncomeSession OpenHome(ProfileSlotCatalog slots, string slot) => OfflineHomeIncomeSession.Open(slots, slot,
        new[] { new OfflineHomeIncomeDefinition { HangUpId = 1, OutputItemId = 50, Rule = new HangUpIncomeRule { LevelNum = 1, MaxStoreHours = 36 } } },
        new Dictionary<int, long>(), new HashSet<int>(), Array.Empty<OfflineHomeRandomRewardDefinition>(), 1000000);
    IEnumerator Check()
    {
        output = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_DECORATION_OUTPUT"));
        var tables = OfficialCurrentHomeRuleAssetCatalog.LoadDefault();
        var rows = tables.Rows("item").ToDictionary(row => Convert.ToInt32(row["ClassId"]));
        var catalog = new OfflineHomeDecorationCatalog(tables, id => new Info(rows[id]));
        int bed = Convert.ToInt32(tables.Rows("furniture_skin").First(row => Convert.ToInt32(row["FurnitureType"]) == 0 && !(bool)row["IsDefault"])["SkinItemId"]);
        int preview = Convert.ToInt32(tables.Rows("furniture_skin").First(row => Convert.ToInt32(row["FurnitureType"]) == 0 && !(bool)row["IsDefault"] && Convert.ToInt32(row["SkinItemId"]) != bed)["SkinItemId"]);
        int theme = Convert.ToInt32(tables.Rows("home_theme_skin").First(row => !(bool)row["IsDefault"])["SkinItemId"]);
        int environment = Convert.ToInt32(tables.Rows("home_environment_skin").First(row => !(bool)row["IsDefault"])["SkinItemId"]);
        var slots = new ProfileSlotCatalog(Path.Combine(output, "saves")); string slot = slots.CreateSlot();
        var profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
        profile.ApplyInventoryTransaction("native-window:owned", save => {
            foreach (int id in new[] { bed, theme, environment, 4266 }) save.Player.Inventory.Add(new OfflineItemStack { ItemId = id, Count = 1 });
        });
        var home = OpenHome(slots, slot);
        var scene = new Scene();
        scene.Limit = type => !catalogItemType(type).HasValue || !profile.Save.Player.Inventory.Any(row => row.Count > 0 && catalog.GetItemType(catalog.GetItemInfo(row.ItemId)) == catalogItemType(type).Value);
        var cameraScope = new GameObject("Decoration camera boundary"); cameraScope.SetActive(false);
        var brain = cameraScope.AddComponent<CameraControlBrain>(); brain.CameraControlManager = scene; brain.InjectDependencies = _ => { };
        var follow = new GameObject("View bounds"); follow.transform.SetParent(cameraScope.transform);
        brain.MonoProxy = new CameraMonoProxy { CameraFollow = follow.transform };
        scene.Drag = cameraScope.AddComponent<HomeDecorationDragProbe>();
        scene.Drag.enabled = false; scene.Drag.Data = new DragControllerData();
        scene.Drag.Data.Target = follow.transform;
        scene.Drag.Data.BorderBounds = new Bounds(Vector3.zero, new Vector3(100, 100, 100));
        scene.Drag.Data.TargetBounds = new Bounds(Vector3.zero, new Vector3(12, 16, 1));
        cameraScope.SetActive(true); brain.SetController<HomeDecorationCameraProbe>(true);
        var services = new OfflineHomeDecorationPanelServices(catalog, slots, slot, profile, home, OfficialHomeRules.LoadDefault(), scene);
        renderCamera = new GameObject("Native window render camera", typeof(Camera)).GetComponent<Camera>(); renderCamera.tag = "MainCamera";
        renderCamera.orthographic = true; renderCamera.transform.position = new Vector3(0, 0, -10);
        renderCamera.clearFlags = CameraClearFlags.SolidColor; renderCamera.backgroundColor = new Color(.03f, .04f, .06f);
        target = new RenderTexture(720, 1280, 24); target.Create(); renderCamera.targetTexture = target;
        var assets = OfflineHomeCurrencyAssets.LoadDefault(); var hud = OfflineHomeHudAssets.LoadDefault();
        var screen = new ScreenAdaptService(); screen.Initialize();
        var frameStaging = new GameObject("Inactive native frame binding"); frameStaging.SetActive(false);
        var frame = Instantiate(hud.framePrefab, frameStaging.transform, false); frame.SetActive(false);
        var canvas = frame.GetComponent<Canvas>();
        foreach (var adjuster in frame.GetComponentsInChildren<CanvasWidthAdjuster>(true)) adjuster.ScreenAdaptService = screen;
        foreach (var area in frame.GetComponentsInChildren<SafeArea>(true)) area.ScreenAdaptService = screen;
        canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = renderCamera; canvas.planeDistance = 5;
        frame.transform.SetParent(null, false); frame.SetActive(true); Destroy(frameStaging);
        new GameObject("Native window injected events", typeof(EventSystem));
        fonts = hud.CreateFontService(); fonts.Initialize();
        var images = ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();
        var wearing = assets.attachmentConfig.Templates.Single(row => row.Type == ItemIconAttachmentType.WearingHomeSkin);
        images.Entries = Resources.Load<OfflineProfessionImageCatalog>("Home/Decoration/Images").Entries.Concat(assets.images.Entries).Concat(new[] {
            new OfflineProfessionImageCatalog.Entry { Path = "DecorationWearingAttachment", AssetGuid = wearing.GuidProxy.AssetGuid,
                Asset = Resources.Load<GameObject>("Home/Decoration/UI/HomeSkinWearingIconGo") } }).ToArray();
        var loader = new OfflineProfessionImageResourceLoader(images);
        attachments = new ItemIconAttachmentManager(loader, () => assets.attachmentConfig, new Zjcs.Official.ProfessionUI.GAction());
        var texts = OfflineHomeDecorationTexts.LoadDefault();
        var bindings = new OfflineHomeDecorationWindowBindings {
            Canvas = canvas, Fonts = fonts, LanguageFont = hud.defaultFont, Localize = texts.Text,
            Screen = screen, Images = loader, Attachments = attachments, Camera = scene, Input = scene,
            Icons = new Icons { Assets = assets, Catalog = catalog, Services = services, Texts = texts }, SoundBanks = sounds, PostSound = (_, __) => { }
        };
        window = new OfflineHomeDecorationWindow(bindings, services);
        scene.Window = window;
        yield return Wait(() => Items().Any(item => item.ItemInfo.ItemInfo.ClassId == bed));
        Require(scene.Calls.Contains("Player:PlayerReset:False") && scene.Calls.Contains("Pet:EditHomeSkin:False") && scene.Calls.Contains("block"),
            "Original panel enters actor behaviours and blocks scene input");
        Capture("furniture");
        Click(Items().Single(item => item.ItemInfo.ItemInfo.ClassId == bed).ItemIcon.Button.gameObject);
        yield return Wait(() => home.SkinOf(0, 0)?.SkinItemId == bed);
        Require(OpenHome(slots, slot).SkinOf(0, 0)?.SkinItemId == bed, "Native furniture click persists before feedback");
        Click(window.Root.GetComponentsInChildren<HomeSkinFurnitureSubTabItem>(false).Single(tab => tab.NameText.myKey == "Efurniture.Cart").ItemToggle.gameObject);
        yield return Wait(() => Items().Any(item => item.ItemInfo.ItemInfo.ClassId == 4266));
        Click(Items().Single(item => item.ItemInfo.ItemInfo.ClassId == 4266).ItemIcon.Button.gameObject);
        Require(home.SkinOf(0, (int)EFurniture.Cart) == null && scene.Calls.Contains("ui_preview_furniture_skin_not_unlock"),
            "Original furniture ownership guard blocks the native click and publishes its original message key");
        foreach (var pair in new[] { (HomeSkinType.Theme, theme, 1), (HomeSkinType.Environment, environment, 2) }) {
            Click(window.Panel.MainTabItems.Single(tab => tab.TabType == pair.Item1).gameObject);
            yield return Wait(() => Items().Any(item => item.ItemInfo.ItemInfo.ClassId == pair.Item2));
            Capture(pair.Item1.ToString());
            Click(Items().Single(item => item.ItemInfo.ItemInfo.ClassId == pair.Item2).ItemIcon.Button.gameObject);
            int type = pair.Item3 == 1 ? (int)catalog.ThemeParser.Get(pair.Item2).Type : (int)catalog.EnvironmentParser.Get(pair.Item2).Type;
            yield return Wait(() => home.SkinOf(pair.Item3, type)?.SkinItemId == pair.Item2);
            Require(OpenHome(slots, slot).SkinOf(pair.Item3, type)?.SkinItemId == pair.Item2, "Native category click survives cold reopen");
        }
        Click(window.Panel.CloseBtn.gameObject);
        yield return Wait(() => !window.IsOpen);
        Require(scene.Listeners == 0 && scene.Calls.Contains("unblock:941") && scene.Calls.Contains("Player:PlayerReset:True") && scene.Calls.Contains("Pet:EditHomeSkin:True"),
            "Native close completes camera return, releases input and finishes actor behaviours");
        Require(brain.GetViewPos() == new Vector3(2, 5, -10) && Mathf.Approximately(brain.GetViewSize(), 7), "Closing restores captured view state");
        var savedFiles = Directory.GetFiles(Path.Combine(output, "saves"), "*", SearchOption.AllDirectories).ToDictionary(path => path, File.ReadAllBytes);
        var previewServices = new OfflineHomeDecorationPanelServices(catalog, slots, slot, profile, home, OfficialHomeRules.LoadDefault(), scene);
        ((Icons)bindings.Icons).Services = previewServices;
        window = new OfflineHomeDecorationWindow(bindings, previewServices, previewItemId: preview); scene.Window = window;
        yield return Wait(() => scene.Previews.Any(data => data.ItemId == preview && !data.IsReset));
        Require(savedFiles.All(pair => File.ReadAllBytes(pair.Key).SequenceEqual(pair.Value)) &&
            Directory.GetFiles(Path.Combine(output, "saves"), "*", SearchOption.AllDirectories).Length == savedFiles.Count,
            "Opening a non-owned preview through the real native window does not change any durable save or backup");
        Capture("preview");
        int defaultBed = catalog.FurnitureParser.GetDefaultSkin(EFurniture.Bed).SkinItemId;
        Click(Items().Single(item => item.ItemInfo.ItemInfo.ClassId == defaultBed).ItemIcon.Button.gameObject);
        yield return Wait(() => home.SkinOf(0, 0)?.SkinItemId == defaultBed);
        Click(window.Panel.CloseBtn.gameObject); yield return Wait(() => !window.IsOpen);
        Require(scene.Previews.Last().IsReset && scene.Previews.Last().ItemId == defaultBed && OpenHome(slots, slot).SkinOf(0, 0)?.SkinItemId == defaultBed,
            "Native preview teardown restores the current saved selection after a selection change");
        Require(scene.Listeners == 0 && scene.Calls.Count(value => value == "block") == 2 && scene.Calls.Count(value => value == "unblock:941") == 2,
            "Repeated native window entry releases each view listener and scene input token");
        attachments.Dispose(); fonts.Dispose();
        screen.Dispose();
        Destroy(images); Destroy(cameraScope); Destroy(canvas.gameObject); Destroy(renderCamera.gameObject); target.Release(); Destroy(target);
        Debug.Log("HOME_DECORATION_WINDOW_CHECKS=" + checks);
    }
    static HomeDecorationItemType? catalogItemType(FunctionType type) => type == FunctionType.HomeFurnitureSkin ? HomeDecorationItemType.FurnitureSkin
        : type == FunctionType.HomeThemeSkin ? HomeDecorationItemType.HomeThemeSkin
        : type == FunctionType.HomeEnvironmentSkin ? HomeDecorationItemType.HomeEnvironmentSkin : (HomeDecorationItemType?)null;
}
