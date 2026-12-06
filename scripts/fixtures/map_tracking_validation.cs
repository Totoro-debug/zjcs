using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.World.MapTracking;
using Zjcs.Offline.World.MainlinePlayerState;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Official.MapTracking;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.World;
using Zjcs.Offline.PartnersUI;
using P = Zjcs.Official.World.NativeTerrain.Common.Pos2d;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class MapTrackingValidation
{
    const string Key = "Zjcs.MapTrackingValidation";
    const string PlayKey = "Zjcs.MapTrackingPlayValidation";
    static MapTrackingValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Original map tracking checks").AddComponent<MapTrackingRunner>();
            if (state==PlayModeStateChange.EnteredEditMode && SessionState.GetBool(PlayKey,false)) {
                SessionState.SetBool(PlayKey,false);
                string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
                EditorApplication.Exit(File.Exists(Path.Combine(work,"passed.txt")) && !File.Exists(Path.Combine(work,"failed.txt")) ? 0 : 1);
            }
        };
    }
    public static void Run()
    {
        ConfigureBackgroundGameView();
        EditorApplication.update += RepaintBackgroundView;
        string prefix="Assets/Official/World/Shared/MapTrackingNativeCurrent";
        var scripts=new HashSet<string>();
        foreach(string path in Directory.GetFiles(prefix,"*",SearchOption.AllDirectories))
            if(Path.GetFullPath(path).Length < 248 && (path.EndsWith(".asset") || path.EndsWith(".prefab")))
                foreach(System.Text.RegularExpressions.Match match in System.Text.RegularExpressions.Regex.Matches(File.ReadAllText(path),@"m_Script: \{fileID: 11500000, guid: ([a-f0-9]{32})")) scripts.Add(match.Groups[1].Value);
        foreach(string guid in scripts) {
            string path=AssetDatabase.GUIDToAssetPath(guid);
            var script=AssetDatabase.LoadAssetAtPath<MonoScript>(path);
            if(!script || script.GetClass()==null) Debug.LogWarning("TRACKING_UNBOUND_SCRIPT: "+guid+" "+path);
        }
        SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode();
    }
    public static void RunMapPlay()
    {
        SessionState.SetBool(Key,false); SessionState.SetBool(PlayKey,true);
        UnityEditor.SceneManagement.EditorSceneManager.NewScene(UnityEditor.SceneManagement.NewSceneSetup.EmptyScene,
            UnityEditor.SceneManagement.NewSceneMode.Single);
        ConfigureBackgroundGameView(); EditorApplication.update+=RepaintBackgroundView;
        EditorApplication.EnterPlaymode();
    }
        private static void ConfigureBackgroundGameView()
        {
            const System.Reflection.BindingFlags flags = System.Reflection.BindingFlags.Instance
                | System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic;
            var editor = typeof(EditorWindow).Assembly;
            var sizesType = editor.GetType("UnityEditor.GameViewSizes", true);
            var singleton = typeof(ScriptableSingleton<>).MakeGenericType(sizesType);
            var sizes = singleton.GetProperty("instance").GetValue(null);
            var group = sizesType.GetMethod("GetGroup").Invoke(sizes, new[] {
                Enum.Parse(editor.GetType("UnityEditor.GameViewSizeGroupType", true), "Standalone") });
            int count = (int)group.GetType().GetMethod("GetTotalCount").Invoke(group, null), selected = -1;
            for (int i = 0; i < count; i++)
            {
                var size = group.GetType().GetMethod("GetGameViewSize").Invoke(group, new object[] { i });
                if ((int)size.GetType().GetProperty("width").GetValue(size) == 540
                    && (int)size.GetType().GetProperty("height").GetValue(size) == 960) { selected = i; break; }
            }
            if (selected < 0)
            {
                var size = Activator.CreateInstance(editor.GetType("UnityEditor.GameViewSize", true), flags,
                    null, new[] { Enum.ToObject(editor.GetType("UnityEditor.GameViewSizeType", true), 1),
                        (object)540, 960, "Mainline map verification" }, null);
                group.GetType().GetMethod("AddCustomSize").Invoke(group, new[] { size });
                selected = count;
            }
            var viewType = editor.GetType("UnityEditor.GameView", true);
            foreach (EditorWindow old in Resources.FindObjectsOfTypeAll(viewType)) old.Close();
            var view = (EditorWindow)ScriptableObject.CreateInstance(viewType);
            var behavior = viewType.GetProperty("enterPlayModeBehavior", flags);
            behavior.SetValue(view, Enum.Parse(behavior.PropertyType, "PlayUnfocused"));
            var bounds = EditorGUIUtility.GetMainWindowPosition();
            view.titleContent = new GUIContent("Mainline map verification");
            view.position = new Rect(bounds.x + 40, bounds.y + 40, 540, 981);
            var hostType = editor.GetType("UnityEditor.HostView", true);
            var host = ScriptableObject.CreateInstance(hostType);
            hostType.GetProperty("actualView", flags).SetValue(host, view);
            var containerType = editor.GetType("UnityEditor.ContainerWindow", true);
            var container = ScriptableObject.CreateInstance(containerType);
            containerType.GetProperty("position", flags).SetValue(container, view.position);
            containerType.GetProperty("rootView", flags).SetValue(container, host);
            typeof(EditorWindow).GetMethod("MakeParentsSettingsMatchMe", flags).Invoke(view, null);
            // The final parameter is setFocus. Never use EditorWindow.Show here.
            containerType.GetMethod("Show", flags).Invoke(container, new[] {
                Enum.Parse(editor.GetType("UnityEditor.ShowMode", true), "NormalWindow"),
                (object)false, true, false });
            viewType.GetProperty("selectedSizeIndex", flags).SetValue(view, selected);
            // A view opened without focus keeps PlayModeView's 640x480 default
            // until OnFocus/OnGUI publishes targetSize. Publish the selected
            // viewport directly, so UI layout and captures use the same size.
            editor.GetType("UnityEditor.PlayModeView", true).GetProperty("targetSize", flags)
                .SetValue(view, new Vector2(540, 960));
            typeof(EditorWindow).GetMethod("SetMainPlayModeViewSize", flags).Invoke(view, new object[] { new Vector2(540, 960) });
            view.Repaint();
        }

        private static void RepaintBackgroundView()
        {
            if (!EditorApplication.isPlaying) return;
            const System.Reflection.BindingFlags flags = System.Reflection.BindingFlags.Instance
                | System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic;
            var viewType = typeof(EditorWindow).Assembly.GetType("UnityEditor.GameView", true);
            foreach (EditorWindow view in Resources.FindObjectsOfTypeAll(viewType)) {
                typeof(EditorWindow).GetMethod("SetDisplayViewSize", flags).Invoke(view,new object[] { 0,new Vector2(540,960) });
                typeof(EditorWindow).GetMethod("RepaintImmediately", flags).Invoke(view, null);
            }
        }


    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        if (error == null) Debug.Log("MAP_TRACKING_PASSED"); else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class MapTrackingRunner : MonoBehaviour, ITrackingPanelServices, ITrackingPanelPlayer, ITrackingAutoInteraction, ITrackingCamera
{
    static object Get(object owner, string name) => SharedMapTrackingFacts.Get(owner, name);
    static void Need(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    Exception logged;
    long amount;
    Task task = new Task();
    Camera cameraWorld;
    MapTrackingItemIcons icons;
    SharedMapTrackingFacts facts;
    int focusCount, autoStopped, autoListeners;
    SharedMapAutoRules rules;
    public ITrackingFacts Facts => facts;
    public ITrackingPanelPlayer Player => this;
    public ITrackingAutoInteraction AutoInteraction => this;
    public ItemIconConfig ItemIconConfig => icons.Config;
    public IEnumerable<int> PublicMonsterEntities => new[] { 1101 };
    public bool AutoInteractionLimited => false;
    public bool IsStart => false;
    public long GetItemAmount(int id) => rules != null && id == rules.TiliId ? 100000 : amount;
    public ITrackingTask GetTaskData(long id) => task.TaskId == id ? task : null;
    public TrackingItemLocation ItemLocation(int id) => new TrackingItemLocation();
    public event Action<TrackingPlayerItem, long, object> OnItemCountUpdate;
    public event Action<ITrackingTask> OnTaskUpdate, OnTaskAdd;
    public event Action<long> OnTaskRemove;
    public event Action<ulong,int> OnItemLocked, OnItemUnlocked;
    public void Stop() => autoStopped++;
    public void OpenTouchDialog(TrackingAutoTouchRequest request, long total) => throw new Exception("No hosting click was injected");
    public void OpenKillDialog(TrackingAutoKillRequest request) => throw new Exception("No hosting click was injected");
    public IDisposable SubscribeAutoState(Action<AutoInteractionStatesUpdatedEventData> callback)
    { autoListeners++; return new Lease(() => autoListeners--); }
    public Vector3 GetViewPos() => cameraWorld.transform.position;
    public void SetViewPos(Vector3 pos) { focusCount++; pos.z=cameraWorld.transform.position.z; cameraWorld.transform.position = pos; }
    sealed class Lease : IDisposable { Action close; public Lease(Action close) => this.close = close; public void Dispose() { close?.Invoke(); close = null; } }
    sealed class Task : ITrackingTask { public long TaskId => 937; public long Current; public (long current, long target) GetProgress() => (Current, 5); }
    void OnEnable() => Application.logMessageReceived += Log;
    void OnDisable() => Application.logMessageReceived -= Log;
    void Log(string text, string stack, LogType type)
    { if (logged == null && (type == LogType.Error || type == LogType.Exception)) logged = new Exception(text + "\n" + stack); }
    IEnumerator Start()
    {
        AudioListener.volume = 0; Application.runInBackground = true;
        var steps = Check();
        while (true)
        {
            object next;
            try { if (!steps.MoveNext()) break; next = steps.Current; }
            catch (Exception error) { MapTrackingValidation.Finish(error); yield break; }
            yield return next;
        }
        MapTrackingValidation.Finish(logged);
    }
    IEnumerator Check()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        string saves = Path.Combine(work, "tracking-saves-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(saves);
        string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "地图追踪";
        Need(creation.TryCreateCharacter(slot, draft, out string error), error);
        Need(creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out error), error);
        var profile = OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(saves), slot);
        profile.EnsureLocalActorIdentities();
        var growth = new OfflineCharacterProgressionService(profile, OfficialCharacterAssetCatalog.LoadDefault().Load());
        var monsterChecks=CheckNativeMonster(profile.Save);
        while(monsterChecks.MoveNext()) yield return monsterChecks.Current;
        using var native = new MainlineSharedWorld(Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog"), 10, 20);
        var load = native.LoadClient(_ => 1, 21); while (load.MoveNext()) yield return load.Current;
        var regions = ((IDictionary)Get(native.Data.Placement, "MaxRegionProgressDict")).Keys.Cast<int>().ToDictionary(r => r, _ => 0);
        object player = MainlineSharedPlayerProjection.Create(native, profile.Save, 731, _ => regions);
        native.StartClient(player, 23, 22);
        facts = new SharedMapTrackingFacts(native, Resources.Load<TextAsset>("MapTracking/data"), (a,b,c,d) => null);
        int placement = ((IDictionary)SharedMapTrackingFacts.Call(facts.Singleton("MapRegionEntityInfoManager"), "GetContainerEntityInfos", 10)).Keys.Cast<int>().First();
        Need(facts.Item(1).ClassId == 1 && facts.EntityBody(10, placement) != null, "Actual current item and configured body tables load");
        var assets = Resources.Load<MapTrackingNativeAssets>("MapTracking/Assets");
        Need(assets && assets.Resources.Length > 600 && assets.ItemIconPrefab, "Complete current native arrow, icon and head closure");
        Need(assets.DisplayConfig && assets.AutoConfig && assets.InteractionTrackerConfig && assets.AutoWindowMask
            && assets.AutoTouchDialog && assets.AutoKillDialog && assets.Sounds.All(sound=>sound.Clip && sound.Clip.samples>0),
            "Typed original configuration, windows and decoded UI sound payloads load");
        Need(assets.ItemIconPrefab.GetComponent<ItemIcon>().FrameEffectInfo.Count == 0,
            "The original default tracking item icon has no frame sound switches");
        var pipeline = UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());
        GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = pipeline;
        cameraWorld = new GameObject("Original tracking camera").AddComponent<Camera>();
        cameraWorld.orthographic = true; cameraWorld.orthographicSize = 12; cameraWorld.transform.position = new Vector3(0, 0, -10);
        var canvasRoot = new GameObject("Tracking validation canvas", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
        var canvas = canvasRoot.GetComponent<Canvas>(); canvas.renderMode = RenderMode.ScreenSpaceOverlay; canvas.sortingOrder=100;
        var scaler = canvasRoot.GetComponent<CanvasScaler>(); scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1080, 1920); scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
        var inactive = new GameObject("Inactive native HUD"); inactive.SetActive(false);
        var hud = Object.Instantiate(Resources.Load<GameObject>("Map11/UI/WorldCanvas"), inactive.transform, false); hud.name = "WorldCanvas";
        hud.transform.SetParent(null, false);
        var nativeCanvas = hud.GetComponent<Canvas>(); nativeCanvas.renderMode = RenderMode.ScreenSpaceOverlay; nativeCanvas.sortingOrder=99;
        var nativeScaler = hud.AddComponent<CanvasScaler>(); nativeScaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        nativeScaler.referenceResolution = new Vector2(1080,1920); nativeScaler.screenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
        hud.GetComponent<WorldPanel>().Initialize(false);
        if (!hud.GetComponentInChildren<WorldSafeArea>(true)) hud.transform.Find("Content").gameObject.AddComponent<WorldSafeArea>();
        var eventSystem = new GameObject("Injected tracking input", typeof(EventSystem)).GetComponent<EventSystem>();
        var language=new OfflinePartnerLocalizationService();
        language.AddTexts(assets.Texts.Select(t=>new KeyValuePair<string,string>(t.Key,t.Value)));
        Zjcs.Official.World.NativeLabelUI.Framework.LanguageManager.Initialize(language);
        var trackingFont=Resources.Load<Zjcs.Offline.World.NativeMap13.NativeMap13AssetCatalog>("Map13/Native/native-text-catalog")
            .Load<TMPro.TMP_FontAsset>("Assets/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic.asset");
        using var ui = new MapTrackingUiResources(assets,languageFont:trackingFont);
        using var portrait = new MapTrackingPlayerPresentation(profile, growth, Path.Combine(work, "tracking-portrait-cache"), ui, () => true, () => { });
        ui.BindAdditional = portrait.Bind;
        icons = new MapTrackingItemIcons(canvasRoot.transform, assets, facts, this, ui, (_,__) => { }, (_,__) => { });
        using var world = new SharedMapTrackingWorld(native, facts, this, null, () => new P(23,22), () => new Vector3(23,22,0),
            p => new Vector3(p.X,p.Y,0), _ => new List<P> { new P(23,22) }, (_,__,___) => new P(23,22));
        using var view = new MapTrackingView(assets, 10, hud, path => path == "WorldCanvas" ? hud.transform : hud.transform.Find(path.Substring("WorldCanvas/".Length)),
            world, this, this, ui, icons, ui.Bind, cameraWorld);
        hud.SetActive(true);
        for (int frame = 0; frame < 90; frame++) { portrait.Tick(); view.Tick(); yield return null; }
        var playerArrow=hud.GetComponentsInChildren<PlayerDirectionGuiderItemUI>(true).Single(a=>a.Provider!=null);
        var raw = playerArrow.GetComponentsInChildren<RawImage>(true).FirstOrDefault(r => r.gameObject.activeInHierarchy && r.texture);
        Need(raw && raw.texture.name!="DisablePortrait" && VisiblePixels(raw.texture)>500, "Original player direction portrait actually renders");
        view.Data.AddData(DirectionGuiderDataType.MapPosListGuiderData, new MapFixedPosListGuiderData { Facts = facts, MapClassId = 10, Pos = new P(90,90), DirectionType = MapBasePosListGuiderData.MapDirectionType.MapRegion });
        view.Tick(); yield return null;
        var arrows = hud.GetComponentsInChildren<ADirectionGuiderItemUIBase>(true).Where(a => a.Provider != null).ToArray();
        var target = arrows.Single(a => a.Provider.ItemType == DirectionGuiderItemType.MapPosList);
        Need(target.ShowStatus == ADirectionGuiderItemUIBase.UIShowStatus.UI, "Offscreen target uses original safe-area arrow");
        Need(float.IsFinite(target.Button.transform.localPosition.x) && float.IsFinite(target.Button.transform.localPosition.y), "Original arrow geometry is finite");
        target.Button.onClick.Invoke(); Need(focusCount == 1, "Original arrow click focuses the actual camera adapter");
        view.Tick(); yield return null;
        var itemPanel = hud.GetComponentsInChildren<ShowMapRequireItemCount>(true).Single(p => p.Services != null);
        int itemId = 8101;
        bool completed = false;
        itemPanel.Show(new MapEntityGuiderItemData { Facts = facts, MapClassId = 10, ItemId = itemId, RequireCount = 5, AreaList = new List<int> { 1,2 } }, done => completed = done, () => { });
        Need(itemPanel.Content.activeInHierarchy, "Original item count panel activates");
        amount = 3; OnItemCountUpdate?.Invoke(new TrackingPlayerItem { Id = itemId, Info = facts.Item(itemId) }, 0, null);
        for (int frame = 0; frame < 20; frame++) { portrait.Tick(); view.Tick(); yield return null; }
        Need((long)GetPrivate(itemPanel, "mItemCount") == 3, "Panel follows actual injected inventory notification");
        Need(itemPanel.ItemCountText.Text.Contains("3") && itemPanel.ItemCountText.Text.Contains("5"),
            "Visible tracking count is formatted: key="+itemPanel.ItemCountText.myKey+"; text="+itemPanel.ItemCountText.Text);
        yield return Capture(work, "map-tracking.png", cameraWorld);
        amount = 5; OnItemCountUpdate?.Invoke(new TrackingPlayerItem { Id = itemId, Info = facts.Item(itemId) }, 3, null);
        Need(completed, "Original requirement completion callback is delivered");
        itemPanel.CancelBtn.onClick.Invoke(); Need(autoStopped > 0, "Cancel retains original stop order");
        // Wheat reward conditions belong to map 11, independently of the map 10 HUD fixture.
        rules = new SharedMapAutoRules(player, 11, this);
        rules.SynchronizeLevel(31, 1);
        using (var transfers = rules.CreateTransfer(player,native.ClientCharacter,
            () => world.Entities.Select(e => e.Native).ToArray(), id => world.FindPlacement(id)?.Native))
            foreach (var point in transfers.Arrivals()) Need(transfers.At(point[0],point[1]) != null, "Original transfer candidates retain eligible entities");
        var gatherLocation = facts.Data["ItemLocations"].First(row => (int)row["ItemId"] == 8101);
        var classes = new HashSet<int>(gatherLocation["EntityIds"].Select(v => (int)v));
        var request = new TrackingAutoTouchRequest(classes,5,8101,1,false);
        var supporter = rules.CreateTouch(request);
        Need(supporter.GetRemainCount() == 5 && supporter.GetEstimateAward(2) > 0 && supporter.GetTiliCost(2) >= 0,
            "Actual native reward estimates and configured gathering costs load");
        supporter.Init(); amount = 7;
        OnItemCountUpdate?.Invoke(new TrackingPlayerItem { Id = 8101, Info = facts.Item(8101) },5,null);
        Need(supporter.GetRemainCount() == 3, "Hosting counts gained inventory from its original subscription point");
        amount = 6; OnItemCountUpdate?.Invoke(new TrackingPlayerItem { Id = 8101, Info = facts.Item(8101) },7,null);
        Need(supporter.GetRemainCount() == 3, "Spending inventory preserves original positive-gain hosting progress");
        amount = 9; OnItemCountUpdate?.Invoke(new TrackingPlayerItem { Id = 8101, Info = facts.Item(8101) },6,null);
        Need(supporter.CheckAutoStop(), "Required gathering amount stops hosting"); supporter.Release();
        var byTimes = rules.CreateTouch(new TrackingAutoTouchRequest(classes,0,8101,1,false));
        byTimes.SetHostingTouchTimes(2); byTimes.Init(); byTimes.TouchTimesSuccess();
        Need(!byTimes.CheckAutoStop() && byTimes.RemainingTouchTimes == 1, "Count hosting waits for all configured interactions");
        byTimes.TouchTimesSuccess(); Need(byTimes.CheckAutoStop(), "Count hosting stops at its exact count"); byTimes.Release();
        var loopConfig = Object.Instantiate(assets.AutoConfig); loopConfig.IntervalTime=0; loopConfig.SafeIntervalTime=0.05f; loopConfig.AutoInteractionPlayable=null;
        var loopWorld = new LoopWorld();
        var nativeEntity = world.Entities.First(e => e.Native != null);
        TrackingWorldEntity Candidate(int id,int x,int area) => new TrackingWorldEntity {
            Native=nativeEntity.Native,ClassId=classes.First(),PlacementId=id,
            Id=new Zjcs.Official.StoryPlayables.EcEntityIdentifier(777,id),Grid=new P(x,area),Area=area };
        var near=Candidate(1,1,1);var far=Candidate(2,20,1);var otherArea=Candidate(3,30,2);
        loopWorld.Entities.AddRange(new[] { near,far,otherArea });
        using (var handler = new MapAutoInteractionHandler { World=loopWorld,Config=loopConfig })
        {
            var port = (IMapAutoInteractionHandler)handler;
            loopWorld.Handler=port;
            var twice = rules.CreateTouch(new TrackingAutoTouchRequest(classes,0,8101,1,false)); twice.SetHostingTouchTimes(2);
            port.Start(twice); loopWorld.Moving(true); handler.Update(); Need(loopWorld.Clicks.Count==0,"Movement suspends the original hosting loop");
            loopWorld.Moving(false); yield return null; handler.Update();
            Need(loopWorld.Clicks.SequenceEqual(new[] { 1 }),"Priority area and nearest reachable target select the first gathering entity");
            for(int frame=0;frame<20 && port.IsStart;frame++) { handler.Update();yield return null; }
            Need(loopWorld.Clicks.SequenceEqual(new[] { 1,2 }) && !port.IsStart,"Original loop advances through live removals and stops after two interactions");
            loopWorld.Entities.Clear();loopWorld.Entities.Add(near);loopWorld.HasCosts=false;
            port.Start(rules.CreateTouch(request));handler.Update();
            Need(!port.IsStart && loopWorld.LastBroadcast=="autoInteraction_lack_of_tili","Insufficient native interaction cost stops hosting and displays its original prompt");
            loopWorld.HasCosts=true;port.Start(rules.CreateTouch(request));loopWorld.ManualMove();Need(!port.IsStart,"Manual movement stops the original handler");
        }
        Object.Destroy(loopConfig);
        var monsterClasses = new HashSet<int>(((IEnumerable)Get(native.Configuration.Settings,"PublicMonsterEntities")).Cast<object>().Select(Convert.ToInt32));
        int monster = (int)facts.Data["Monsters"][0]["Id"];
        var kill = rules.CreateKill(new TrackingAutoKillRequest(monsterClasses,task.TaskId,5,monster,1));
        task.Current = 2; kill.Init(); task.Current = 4; OnTaskUpdate?.Invoke(task);
        Need(kill.GetRemainCount() == 3, "Monster hosting follows actual task progress deltas"); kill.Release();
        var capture = canvasRoot.AddComponent<MainlineMapTrackingBlurCapture>();
        capture.Initialize(OfficialPartnerFriendshipWindowAssetCatalog.LoadDefault().BlurMaterial);
        using (var hosting = new MapAutoInteractionSession(world,facts,rules,assets.AutoConfig,
            _ => false, _ => { }, _ => 1, _ => { }, _ => new Effect()))
        using (var windows = new MapAutoInteractionWindows(assets,hosting,this,rules.TiliId,ui,icons,canvasRoot.transform,capture))
        {
            windows.OpenTouchDialog(request,10);
            for (int frame=0;frame<50;frame++) { view.Tick(); yield return null; }
            var dialog = canvasRoot.GetComponentInChildren<AutoInteractionDialog>();
            Need(dialog && windows.WindowCount == 1, "Original hosting confirmation opens with native mask and controls");
            Debug.Log("TRACKING_WINDOW_RECT: " + dialog.GetComponent<RectTransform>().rect + "; scale=" + dialog.transform.lossyScale
                + "; mode=" + dialog.GetComponent<Canvas>().renderMode + "; alpha=" + dialog.GetComponent<CanvasGroup>().alpha);
            foreach(var graphic in dialog.GetComponentsInChildren<Graphic>().Take(12))
                Debug.Log("TRACKING_WINDOW_GRAPHIC: "+graphic.name+"; rect="+graphic.rectTransform.rect+"; position="+graphic.transform.position
                    +"; scale="+graphic.transform.lossyScale+"; alpha="+graphic.color.a+"; culled="+graphic.canvasRenderer.cull
                    +"; depth="+graphic.depth+"; canvas="+graphic.canvas.name+"; sorting="+graphic.canvas.sortingOrder);
            yield return Capture(work,"map-auto-gather.png",cameraWorld);
            var originalMask=canvasRoot.GetComponentInChildren<Zjcs.Official.World.Map13MiniMapWindows.WindowBlurMask>();
            originalMask.gameObject.SetActive(false);
            yield return Capture(work,"map-auto-gather-unmasked.png",cameraWorld);
            originalMask.gameObject.SetActive(true);
            ((Button)GetPrivate(dialog,"mStartAutoInteractionBtn")).onClick.Invoke();
            Need(hosting.Handler.IsStart,"Native confirmation starts the actual hosting session");
            hosting.NotifyManualMove(); Need(!hosting.Handler.IsStart,"Manual map movement cancels hosting");
            for (int frame=0;frame<40;frame++) yield return null;
            Need(windows.WindowCount == 0,"Native confirmation closes after start");
            windows.OpenKillDialog(new TrackingAutoKillRequest(monsterClasses,task.TaskId,5,monster,1));
            for (int frame=0;frame<50;frame++) yield return null;
            Need(canvasRoot.GetComponentInChildren<AutoInteractionKillMonsterDialog>(),"Original monster hosting window opens");
            yield return Capture(work,"map-auto-monster.png",cameraWorld);
        }
        var taskPanel = hud.GetComponentsInChildren<ShowMapRequireTaskProcess>(true).Single(p => p.Services != null);
        task.Current = 1;
        bool taskDone = false;
        taskPanel.Show(new MapEntityGuiderTaskMonsterData { Facts = facts, MapClassId = 10, MonsterId = monster,
            TaskData = task, AreaList = new List<int> { 1 } }, done => taskDone=done, () => { });
        task.Current = 5; OnTaskUpdate?.Invoke(task); Need(taskDone,"Original task panel completes from its task event");
        taskPanel.CancelBtn.onClick.Invoke();
        view.Dispose(); yield return null;
        Need(autoListeners == 0, "Map disposal unregisters original panel subscriptions");
        Need(!hud.GetComponentsInChildren<ADirectionGuiderItemUIBase>(true).Any(a => a.Provider != null), "Map disposal returns every live arrow");
        icons.Dispose(); Object.Destroy(hud); Object.Destroy(canvasRoot); Object.Destroy(cameraWorld.gameObject); Object.Destroy(eventSystem.gameObject); Object.Destroy(inactive);
        Debug.Log("MAP_TRACKING_CHECKS: current tables, original arrow/player portrait, safe-area geometry, camera focus, native item panel, inventory progress, completion, cancel and disposal.");
    }
    IEnumerator CheckNativeMonster(OfflineMainlineSave save)
    {
        using var native = new MainlineSharedWorld(Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog"),11,8120);
        var load=native.LoadClient(_=>2,8121); while(load.MoveNext()) yield return load.Current;
        object player=MainlineSharedPlayerProjection.Create(native,save,8122,
            mapId=>save.World.Maps.Single(m=>m.MapClassId==mapId).Regions.ToDictionary(r=>r.Region,_=>0));
        native.StartClient(player,167,133);
        facts=new SharedMapTrackingFacts(native,Resources.Load<TextAsset>("MapTracking/data"),(a,b,c,d)=>null);
        using var world=new SharedMapTrackingWorld(native,facts,this,null,()=>new P(167,133),()=>Vector3.zero,
            point=>new Vector3(point.X,point.Y,0),_=>new List<P>(),(_,__,___)=>P.Zero);
        var nativeRules=new SharedMapAutoRules(player,11,this);
        var classes=new HashSet<int>(((IEnumerable)Get(native.Configuration.Settings,"PublicMonsterEntities")).Cast<object>().Select(Convert.ToInt32));
        var candidates=world.Entities.Where(entity=>classes.Contains(entity.ClassId)).ToArray();
        Need(candidates.Length>0,"PublicMonsterEntities contains live entities in map 11");
        TrackingWorldEntity target=null; int monster=0;
        var diag=new List<string>();
        foreach(var candidate in candidates)
        {
            int m=nativeRules.EvaluateStageMainMonster(candidate);
            bool normal=m>0 && world.IsNormalMonster(m);
            var mapDict=m>0 ? (IDictionary)SharedMapTrackingFacts.Call(facts.Singleton("MapRegionEntityInfoManager"),"GetPublicMapAreaDictByMonsterId",m) : null;
            bool has11=mapDict!=null && mapDict.Contains(11);
            if(diag.Count<10) diag.Add($"({candidate.PlacementId},{candidate.ClassId},{m},{normal},{has11})");
            if(m>0 && normal && has11) { target=candidate; monster=m; break; }
        }
        Need(target!=null,"Live original stage bindings, monster roster and public monster locations agree: "+string.Join(",",diag));
        var supporter=nativeRules.CreateKill(new TrackingAutoKillRequest(classes,task.TaskId,1,monster,target.Area));
        Need(supporter.CheckIsAutoInteractionTarget(target) && supporter.TiliCost==nativeRules.Costs(target)[nativeRules.TiliId],
            "Original kill supporter recognizes the actual live monster and its configured cost");
        Debug.Log("MAP_TRACKING_NATIVE_MONSTER: placement="+target.PlacementId+"; monster="+monster+"; cost="+supporter.TiliCost);
        facts=null;
    }
    sealed class Effect : ITrackingAutoPlayable { public void Stop() { } }
    sealed class LoopWorld : IMapAutoInteractionWorld
    {
        public readonly List<TrackingWorldEntity> Entities=new List<TrackingWorldEntity>();
        public readonly List<int> Clicks=new List<int>();
        public bool HasCosts=true; public string LastBroadcast; public IMapAutoInteractionHandler Handler;
        public P PlayerGrid=>new P(0,0); public bool HasPlayer=>true; public bool HasContainer=>true;
        public bool GetEntitiesByClassId(int id,out IEnumerable<TrackingWorldEntity> result) { result=Entities.Where(e=>e.ClassId==id).ToArray();return result.Any(); }
        public int QueryArea(P point)=>point.Y;
        public bool CanClick(TrackingWorldEntity entity)=>true;
        public bool CheckCosts(TrackingWorldEntity entity)=>HasCosts;
        public bool IsCharacter(TrackingWorldEntity entity)=>false;
        public bool IsActivityRefresh(TrackingWorldEntity entity)=>false;
        public bool FunctionDisabled(int id)=>false;
        public float InteractionDuration(TrackingWorldEntity entity,int id)=>0;
        public void ClickStage(TrackingWorldEntity entity) { Clicks.Add(entity.PlacementId);StageInteracted?.Invoke(entity);Entities.Remove(entity);EntityRemoved?.Invoke(entity); }
        public void Broadcast(string key)=>LastBroadcast=key;
        public ITrackingAutoPlayable Play(GameObject prefab)=>new Effect();
        public event Action<TrackingWorldEntity> EntityStarted,EntityRemoved,StageInteracted,ManualEntityClick;
        public event Action ManualMoveClick;
        public event Action<MapAutoActionType,bool> ActionStarted;
        public event Action<MapAutoActionType> ActionEnded;
        public void Moving(bool value) { if(value)ActionStarted?.Invoke(MapAutoActionType.Move,false);else ActionEnded?.Invoke(MapAutoActionType.Move); }
        public void ManualMove()=>ManualMoveClick?.Invoke();
    }
    static object GetPrivate(object owner, string name) => owner.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).GetValue(owner);
    static int VisiblePixels(Texture source)
    {
        var target=RenderTexture.GetTemporary(256,256,0);var previous=RenderTexture.active;
        var pixels=new Texture2D(256,256,TextureFormat.RGBA32,false);
        try { Graphics.Blit(source,target);RenderTexture.active=target;pixels.ReadPixels(new Rect(0,0,256,256),0,0);pixels.Apply();return pixels.GetPixels32().Count(p=>p.a>0); }
        finally { RenderTexture.active=previous;RenderTexture.ReleaseTemporary(target);Object.Destroy(pixels); }
    }
    static IEnumerator Capture(string work, string name, Camera camera)
    {
        yield return new WaitForEndOfFrame();
        var pixels = new Texture2D(Screen.width, Screen.height, TextureFormat.RGBA32, false);
        pixels.ReadPixels(new Rect(0,0,Screen.width,Screen.height),0,0); pixels.Apply();
        File.WriteAllBytes(Path.Combine(work,name), pixels.EncodeToPNG()); Object.Destroy(pixels);
    }
}
