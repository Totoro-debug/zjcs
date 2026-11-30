using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using Cinemachine;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.Home;
using Zjcs.Offline.HomeCamera;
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
// Uses the current native camera hierarchy, manager, input operations and Bloom
// service. Scene/actor operations remain observed boundaries, not city acceptance.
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
    sealed class Scene : IOfflineHomeDecorationScene
    {
        public OfflineHomeDecorationWindow Window;
        public Func<FunctionType, bool> Limit;
        public OfflineHomeCameraRig Rig;
        public InputOperationModule Input;
        public IBloomIntensityService Bloom;
        public int BaselineListeners;
        public readonly List<string> Calls = new List<string>();
        public readonly List<HomeSkinPreviewData> Previews = new List<HomeSkinPreviewData>();
        public int Listeners => InputListeners(Input) - BaselineListeners;
        public DragControllerBase CurrentDragController => Rig.CurrentDragController;
        public HomeViewControlConfig ViewControlConfig => Resources.Load<HomeViewControlConfig>("Home/Decoration/HomeViewControlConfig");
        public bool BloomEnabled => Bloom.BloomEnabled;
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
    sealed class MapBoundary : IMapRootManagerProxy
    {
        public GameObject MapRoot => null;
        public CameraGridGround GridGround => null;
        public Task PrepareInstantly(Vector3 position) => throw new InvalidOperationException("The isolated Home is not a streamed map");
    }
    sealed class InputWorld : IEventSystemManager
    {
        public bool EventSystemValid => EventSystem.current;
        public bool TryGetFirstRaycastResult(Vector2 position, out RaycastResult result)
        {
            var hits = new List<RaycastResult>();
            EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = position }, hits);
            result = hits.Count > 0 ? hits[0] : default;
            return hits.Count > 0;
        }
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
    bool pointerDown, pointerHeld;
    Vector3 pointer;
    Action restorePointer;
    InputOperationModule activeInput;
    static int InputListeners(InputOperationModule input) => ((System.Collections.IDictionary)typeof(InputOperationModule)
        .GetField("mSignaturesMatcher", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(input)).Count;
    void Update() => activeInput?.Update();
    void OnDestroy() { activeInput = null; restorePointer?.Invoke(); restorePointer = null; }
    void BindPointer()
    {
        var down = CameraPointerInput.MouseButtonDown; var held = CameraPointerInput.MouseButton;
        var position = CameraPointerInput.Position; var touches = CameraPointerInput.Touches; var touch = CameraPointerInput.Touch;
        restorePointer = () => { CameraPointerInput.MouseButtonDown = down; CameraPointerInput.MouseButton = held;
            CameraPointerInput.Position = position; CameraPointerInput.Touches = touches; CameraPointerInput.Touch = touch; };
        CameraPointerInput.MouseButtonDown = button => button == 0 && pointerDown;
        CameraPointerInput.MouseButton = button => button == 0 && pointerHeld;
        CameraPointerInput.Position = () => pointer; CameraPointerInput.Touches = () => 0;
        CameraPointerInput.Touch = _ => throw new InvalidOperationException("No touches in this injected drag");
    }
    IEnumerator Drag(Vector2 start)
    {
        pointer = start; pointerDown = pointerHeld = true; yield return null;
        pointerDown = false; yield return null;
        pointer.x += 20; yield return null;
        pointer.x += 90; yield return null;
        pointerHeld = false; yield return null; yield return null;
    }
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
        var data = new PointerEventData(EventSystem.current) { button = PointerEventData.InputButton.Left };
        var hits = new List<RaycastResult>(); bool visible = false;
        // Loop-scroll focusing can leave the first card partly clipped. Pick a
        // genuinely visible point on its original button through actual raycasts.
        foreach (float x in new[] { .5f, .75f, .25f, .95f, .05f }) {
            foreach (float y in new[] { .5f, .75f, .25f, .95f, .05f }) {
                Vector2 local = rect.rect.min + Vector2.Scale(rect.rect.size, new Vector2(x, y));
                data.position = RectTransformUtility.WorldToScreenPoint(renderCamera, rect.TransformPoint(local));
                hits.Clear(); EventSystem.current.RaycastAll(data, hits);
                visible = hits.Count > 0 && ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) == root;
                if (visible) break;
            }
            if (visible) break;
        }
        Require(visible,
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
        var cameraScope = new GameObject("Native decoration camera owner");
        var services = new OfflineHomeDecorationPanelServices(catalog, slots, slot, profile, home, OfficialHomeRules.LoadDefault(), scene);
        renderCamera = new GameObject("Native window render camera", typeof(Camera)).GetComponent<Camera>(); renderCamera.tag = "MainCamera";
        renderCamera.orthographic = true; renderCamera.transform.position = new Vector3(0, 0, -10);
        renderCamera.clearFlags = CameraClearFlags.SolidColor; renderCamera.backgroundColor = new Color(.03f, .04f, .06f);
        target = new RenderTexture(720, 1280, 24); target.Create(); renderCamera.targetTexture = target;
        BindPointer();
        var inputWorld = new InputWorld();
        var input = new InputOperationModule(new IInputOperation[] { new GlobalZoomOperation(),
            new GlobalDragEndOperation(), new GlobalDragOperation(),
            new IgnoreUIDragBeginOperation { EventSystemManager = inputWorld },
            new IgnoreUIZoomBeginOperation { EventSystemManager = inputWorld } }) { Enable = true };
        activeInput = input;
        var dragManager = new DragControllerManager();
        var settings = new HomeCameraSettingsStore(Path.Combine(output, "camera-settings.json"));
        var bloom = new BloomIntensityService(settings.Current, settings.Legacy, new HomeCameraDesktopDevice());
        bloom.Initialize();
        int activated = 0, deactivated = 0;
        var rig = new OfflineHomeCameraRig(new OfflineHomeCameraRigBindings {
            Parent = cameraScope.transform, Output = renderCamera.gameObject.AddComponent<CinemachineBrain>(), Input = input,
            DragControllers = dragManager, Map = new MapBoundary(), Bloom = bloom, PointerPosition = () => pointer, TouchCount = () => 0,
            Activated = data => { Require(data.CameraControlManager.ControlBrain != null, "Activation publishes the initialized native camera manager"); activated++; },
            Deactivated = data => { Require(data.CameraControlManager != null, "Deactivation publishes the same native manager scope"); deactivated++; }
        });
        scene.Rig = rig; scene.Input = input; scene.Bloom = bloom; scene.BaselineListeners = InputListeners(input);
        var brain = rig.Brain;
        yield return null;
        Require(brain.CameraController is HomeCameraController && rig.Manager.ControlBrain == brain
            && rig.CurrentDragController is IgnoreUIDragController && activated == 1, "The original hierarchy initializes its real camera and drag controllers");
        Require(scene.BaselineListeners == 4, "The original drag controller subscribes to the four actual operation results");
        Require(rig.Root.GetComponentsInChildren<MonoBehaviour>(true).All(value => value), "Current native camera has no missing component scripts");
        Vector3 originalViewPos = brain.GetViewPos(); float originalViewSize = brain.GetViewSize();
        int viewPositions = 0, viewSizes = 0;
        rig.Manager.ViewPosUpdated.AddListener(_ => viewPositions++);
        rig.Manager.ViewSizeUpdated.AddListener(_ => viewSizes++);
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
            Screen = screen, Images = loader, Attachments = attachments, Camera = rig.Manager, Input = input,
            Icons = new Icons { Assets = assets, Catalog = catalog, Services = services, Texts = texts }, SoundBanks = sounds, PostSound = (_, __) => { }
        };
        window = new OfflineHomeDecorationWindow(bindings, services);
        scene.Window = window;
        yield return Wait(() => Items().Any(item => item.ItemInfo.ItemInfo.ClassId == bed));
        Require(scene.Calls.Contains("Player:PlayerReset:False") && scene.Calls.Contains("Pet:EditHomeSkin:False") && scene.Calls.Contains("block"),
            "Original panel enters actor behaviours and blocks scene input");
        yield return Wait(() => window.Root.GetComponentInChildren<HomeViewController>().Slider.interactable);
        Require(scene.Listeners == 1, "The native window subscribes its zoom listener to the real input module");
        Vector3 focusedPosition = brain.GetViewPos();
        var closeRect = window.Panel.CloseBtn.GetComponent<RectTransform>();
        yield return Drag(RectTransformUtility.WorldToScreenPoint(renderCamera, closeRect.TransformPoint(closeRect.rect.center)));
        Require((brain.GetViewPos() - focusedPosition).sqrMagnitude < .0001f, "Actual native UI raycasts prevent camera dragging through the decoration controls");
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
        Require((brain.GetViewPos() - originalViewPos).sqrMagnitude < .0001f && Mathf.Approximately(brain.GetViewSize(), originalViewSize), "Closing restores the actual native camera's captured position and size");
        Require(viewPositions > 0 && viewSizes > 0, "The original camera manager forwards focus and return view events");
        yield return Drag(new Vector2(Screen.width * .5f, Screen.height * .5f));
        Require(Mathf.Abs(brain.GetViewPos().x - originalViewPos.x) > .01f
            && Mathf.Abs(brain.GetViewPos().y - originalViewPos.y) < .001f, "After native close, original input operations pan the native camera horizontally");
        ((HomeCameraController)brain.CameraController).SetClampViewPosition(originalViewPos, true);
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
        rig.Dispose(); rig.Dispose();
        Require(InputListeners(input) == 0 && rig.Manager.ControlBrain == null && deactivated == 1
            && ((IDragControllerManager)dragManager).CurrentController == null, "Native camera disposal releases input subscriptions, drag registration and manager listeners once");
        yield return null;
        attachments.Dispose(); fonts.Dispose();
        screen.Dispose();
        Destroy(images); Destroy(cameraScope); Destroy(canvas.gameObject); Destroy(renderCamera.gameObject); target.Release(); Destroy(target);
        Debug.Log("HOME_DECORATION_WINDOW_CHECKS=" + checks);
    }
    static HomeDecorationItemType? catalogItemType(FunctionType type) => type == FunctionType.HomeFurnitureSkin ? HomeDecorationItemType.FurnitureSkin
        : type == FunctionType.HomeThemeSkin ? HomeDecorationItemType.HomeThemeSkin
        : type == FunctionType.HomeEnvironmentSkin ? HomeDecorationItemType.HomeEnvironmentSkin : (HomeDecorationItemType?)null;
}
