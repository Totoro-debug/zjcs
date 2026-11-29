using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class HomeDecorationContentValidation
{
    const string Active = "Zjcs.HomeDecorationContentValidation.Active";
    static HomeDecorationContentValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false)) {
                SessionState.SetFloat(Active + ".Deadline", (float)EditorApplication.timeSinceStartup + 180);
                new GameObject("Decoration content rules").AddComponent<HomeDecorationContentChecks>();
            }
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Active, false) && EditorApplication.timeSinceStartup >
                SessionState.GetFloat(Active + ".Deadline", float.MaxValue)) Finish(new TimeoutException("Decoration content validation timed out"));
        };
    }
    public static void Run()
    {
        string project = Environment.GetEnvironmentVariable("ZJCS_DECORATION_PROJECT");
        if (string.IsNullOrEmpty(project) || !Path.GetFullPath(Application.dataPath).Equals(
            Path.Combine(Path.GetFullPath(project), "Assets"), StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Use the owning independent validation project");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); SessionState.SetFloat(Active + ".Deadline", float.MaxValue);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Active, false);
        if (error == null) Debug.Log("HOME_DECORATION_CONTENT_PASSED"); else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class HomeDecorationContentChecks : MonoBehaviour
{
    sealed class Info : IProfessionItemInfo
    {
        public int ClassId { get; set; }
        public string Icon => ""; public string IconEffect => "";
        public Quality Quality => (Quality)0; public bool CanOverlap => false;
        public object GetFakeIcon() => this;
    }
    sealed class Item : IProfessionItemData
    {
        public int Id => Info.ClassId; public long Count => 1; public IProfessionItemInfo Info { get; set; }
        public Quality GetQuality() => Info.Quality; public bool CanExpire() => false;
    }
    sealed class Player : IProfessionItemPlayer
    {
        public event Action<IProfessionItemData,long,object> OnItemCountUpdate;
        public int Listeners => OnItemCountUpdate?.GetInvocationList().Length ?? 0;
        public long GetItemAmount(int id) => throw new InvalidOperationException("Unexpected quantity lookup");
        public bool CanGetItemFromMapLocation(object location) => false;
        public void Push(IProfessionItemInfo info) => OnItemCountUpdate?.Invoke(new Item { Info = info }, 1, null);
    }
    sealed class Parser<T> : IHomeDecorationSkinParser<T> where T : Enum
    {
        public readonly Dictionary<int, HomeDecorationSkinInfo<T>> Items = new Dictionary<int, HomeDecorationSkinInfo<T>>();
        public readonly Dictionary<T, HomeDecorationSkinInfo<T>> Defaults = new Dictionary<T, HomeDecorationSkinInfo<T>>();
        public HomeDecorationSkinInfo<T> Get(int id) => Items.TryGetValue(id, out var value) ? value : null;
        public HomeDecorationSkinInfo<T> GetDefaultSkin(T type) => Defaults[type];
        public void Add(int id, T type, int order, bool defaultSkin = false) {
            var value = new HomeDecorationSkinInfo<T> { SkinItemId = id, Type = type, Order = order,
                IsDefault = defaultSkin, ItemInfo = new Info { ClassId = id } };
            Items.Add(id, value); if (defaultSkin) Defaults.Add(type, value);
        }
    }
    sealed class Services : IHomeDecorationContentServices
    {
        public readonly Player Player = new Player();
        public readonly Parser<EFurniture> Furniture = new Parser<EFurniture>();
        public readonly Parser<HomeThemeType> Theme = new Parser<HomeThemeType>();
        public readonly Parser<HomeEnvironmentType> Environment = new Parser<HomeEnvironmentType>();
        public readonly Dictionary<HomeDecorationItemType,List<int>> Owned = new Dictionary<HomeDecorationItemType,List<int>>();
        public readonly Dictionary<EFurniture,int> FurnitureEquipped = new Dictionary<EFurniture,int>();
        public readonly Dictionary<HomeThemeType,int> ThemeEquipped = new Dictionary<HomeThemeType,int>();
        public readonly Dictionary<HomeEnvironmentType,int> EnvironmentEquipped = new Dictionary<HomeEnvironmentType,int>();
        public readonly List<HomeSkinPreviewData> Previews = new List<HomeSkinPreviewData>();
        public readonly List<string> Messages = new List<string>();
        public bool BuildingOwned = true; public int Reads, EquipCalls; public Action Pending;
        public Action<HomeSkinPreviewData> OnPreview;
        public IProfessionItemPlayer MainPlayer => Player;
        public List<EFurniture> FurnitureSortOrder { get; set; } = new List<EFurniture> { EFurniture.Desk, EFurniture.Bed };
        public List<HomeThemeType> ThemeSortOrder { get; } = new List<HomeThemeType> { HomeThemeType.Background, HomeThemeType.House };
        public List<HomeEnvironmentType> EnvironmentSortOrder { get; } = new List<HomeEnvironmentType> { HomeEnvironmentType.Weather };
        public IHomeDecorationSkinParser<EFurniture> FurnitureParser => Furniture;
        public IHomeDecorationSkinParser<HomeThemeType> ThemeParser => Theme;
        public IHomeDecorationSkinParser<HomeEnvironmentType> EnvironmentParser => Environment;
        public IProfessionItemInfo GetItemInfo(int id) => Furniture.Get(id)?.ItemInfo ?? Theme.Get(id)?.ItemInfo ?? Environment.Get(id)?.ItemInfo;
        public HomeDecorationItemType GetItemType(IProfessionItemInfo info) => Furniture.Get(info.ClassId) != null ? HomeDecorationItemType.FurnitureSkin
            : Theme.Get(info.ClassId) != null ? HomeDecorationItemType.HomeThemeSkin : HomeDecorationItemType.HomeEnvironmentSkin;
        public IEnumerable<IProfessionItemData> FindItemsByItemType(HomeDecorationItemType type) {
            Reads++; if (Owned.TryGetValue(type, out var ids)) foreach (int id in ids) yield return new Item { Info = GetItemInfo(id) ?? new Info { ClassId = id } };
        }
        public EFurniture GetSkinItemFurnitureType(IProfessionItemInfo info) => Furniture.Get(info.ClassId).Type;
        public HomeThemeType GetThemeType(int id) => Theme.Get(id).Type;
        public HomeEnvironmentType GetEnvironmentType(int id) => Environment.Get(id).Type;
        public bool HasFurniture(EFurniture type) => BuildingOwned;
        public int GetCurFurnitureSkinId(EFurniture type) => FurnitureEquipped[type];
        public int GetCurHomeThemeSkinId(HomeThemeType type) => ThemeEquipped[type];
        public int GetCurEnvironmentSkinId(HomeEnvironmentType type) => EnvironmentEquipped[type];
        public void EquipFurnitureSkin(int id, Action success) { EquipCalls++; Pending = () => { FurnitureEquipped[Furniture.Get(id).Type] = id; success(); }; }
        public void EquipHomeTheme(int id, Action success) { EquipCalls++; Pending = () => { ThemeEquipped[Theme.Get(id).Type] = id; success(); }; }
        public void EquipHomeEnvironment(int id, Action success) { EquipCalls++; Pending = () => { EnvironmentEquipped[Environment.Get(id).Type] = id; success(); }; }
        public void PublishPreview(HomeSkinPreviewData data) { Previews.Add(data); OnPreview?.Invoke(data); }
        public void SystemMessage(string key) => Messages.Add(key);
        public bool CanShowNewMark(IProfessionItemInfo info) => true;
        public void Register(IHomeDecorationItemNewMark marker) { }
        public void UnRegister(IHomeDecorationItemNewMark marker) { }
        public IEnumerable<IProfessionItemData> FindItemsById(int id) => throw new InvalidOperationException("Unexpected card mark query");
        public void RemoveNewItem(IProfessionItemData data) => throw new InvalidOperationException("Unexpected card mark removal");
    }
    int checks, errors;
    const BindingFlags Hidden = BindingFlags.Instance | BindingFlags.NonPublic;
    void Require(bool value, string message) { if (!value) throw new Exception(message); Debug.Log("CONTENT_CHECK(" + (++checks) + "): " + message); }
    static Type Base<T,TTab>() where T : Enum where TTab : HomeSkinSubTabItem<T> => typeof(HomeSkinContent<T,TTab>);
    static object Call(Type type, object target, string name, params object[] args) => type.GetMethod(name, Hidden).Invoke(target, args);
    static object Field(Type type, object target, string name) => type.GetField(name, Hidden).GetValue(target);
    IEnumerator Start()
    {
        AudioListener.volume = 0; Application.runInBackground = true; Application.logMessageReceived += Observe;
        var previous = ProfessionGameObjectPoolBridge.Provider;
        var routines = new Stack<IEnumerator>(); routines.Push(Check());
        while (routines.Count > 0) {
            object current;
            try {
                if (!routines.Peek().MoveNext()) { routines.Pop(); continue; }
                current = routines.Peek().Current;
                if (current is IEnumerator nested) { routines.Push(nested); continue; }
            }
            catch (Exception error) { ProfessionGameObjectPoolBridge.Provider = previous; Application.logMessageReceived -= Observe;
                HomeDecorationContentValidation.Finish(error); yield break; }
            yield return current;
        }
        ProfessionGameObjectPoolBridge.Provider = previous; Application.logMessageReceived -= Observe;
        HomeDecorationContentValidation.Finish(errors == 0 ? null : new Exception("Unexpected content errors: " + errors));
    }
    void Observe(string message, string stack, LogType type) { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    Services Data()
    {
        var s = new Services();
        s.Furniture.Add(10, EFurniture.Bed, 0, true); s.Furniture.Add(11, EFurniture.Bed, 20); s.Furniture.Add(12, EFurniture.Bed, 5);
        s.Furniture.Add(20, EFurniture.Desk, 0, true); s.Furniture.Add(21, EFurniture.Desk, 10);
        s.Theme.Add(100, HomeThemeType.House, 0, true); s.Theme.Add(101, HomeThemeType.House, 20); s.Theme.Add(102, HomeThemeType.House, 5);
        s.Theme.Add(200, HomeThemeType.Background, 0, true); s.Theme.Add(201, HomeThemeType.Background, 5);
        s.Environment.Add(300, HomeEnvironmentType.Weather, 0, true); s.Environment.Add(301, HomeEnvironmentType.Weather, 20);
        s.Environment.Add(302, HomeEnvironmentType.Weather, 5);
        s.Owned[HomeDecorationItemType.FurnitureSkin] = new List<int> { 11, 11, 21, 999 };
        s.Owned[HomeDecorationItemType.HomeThemeSkin] = new List<int> { 101, 101, 201, 999 };
        s.Owned[HomeDecorationItemType.HomeEnvironmentSkin] = new List<int> { 301, 301, 999 };
        s.FurnitureEquipped[EFurniture.Bed] = 10; s.FurnitureEquipped[EFurniture.Desk] = 20;
        s.ThemeEquipped[HomeThemeType.House] = 100; s.ThemeEquipped[HomeThemeType.Background] = 200;
        s.EnvironmentEquipped[HomeEnvironmentType.Weather] = 300;
        return s;
    }
    void Collections()
    {
        var s = Data();
        var furniture = HomeDecorationData.GetPlayerAllFurnitureSkinInfo(s, new[] { 12, 11 });
        Require(furniture.Keys.SequenceEqual(new[] { EFurniture.Desk, EFurniture.Bed }), "Furniture groups follow the official configured category order");
        Require(furniture[EFurniture.Bed].Select(value => value.SkinItemId).SequenceEqual(new[] { 10, 12, 11 }),
            "Owned stacks and preview IDs deduplicate, default appends once, and item Order sorts the group");
        Require(ReferenceEquals(furniture[EFurniture.Bed][1], s.Furniture.Get(12)), "Collection preserves original parser and ItemInfo identity");
        furniture[EFurniture.Bed].Clear();
        Require(HomeDecorationData.GetPlayerAllFurnitureSkinInfo(s)[EFurniture.Bed].Count == 2, "Clearing an old UI list cannot clear catalog records or inventory");
        s.Owned[HomeDecorationItemType.FurnitureSkin] = new List<int>();
        Require(HomeDecorationData.GetPlayerAllFurnitureSkinInfo(s).Count == 0, "Empty inventory does not invent default-only categories");
        var previewOnly = HomeDecorationData.GetPlayerAllFurnitureSkinInfo(s, new[] { 12 });
        Require(previewOnly.Count == 1 && previewOnly[EFurniture.Bed].Select(value => value.SkinItemId).SequenceEqual(new[] { 10, 12 }),
            "An unowned preview introduces its category and its original default");
        s.Owned[HomeDecorationItemType.FurnitureSkin].Add(10);
        Require(HomeDecorationData.GetPlayerAllFurnitureSkinInfo(s)[EFurniture.Bed].Count == 1, "An owned default is not appended twice");
        var theme = HomeDecorationData.GetPlayerAllHomeThemeSkinInfo(s, new[] { 102 });
        Require(theme.Keys.SequenceEqual(new[] { HomeThemeType.Background, HomeThemeType.House })
            && theme[HomeThemeType.House].Select(value => value.SkinItemId).SequenceEqual(new[] { 100, 102, 101 }),
            "Theme collections preserve category order, defaults, deduplication and item order");
        var environment = HomeDecorationData.GetPlayerAllEnvironmentSkinInfo(s, new[] { 302 });
        Require(environment[HomeEnvironmentType.Weather].Select(value => value.SkinItemId).SequenceEqual(new[] { 300, 302, 301 }),
            "Environment collections preserve defaults, deduplication and item order");
        var comparer = new HomeDecorationData.EFurnitureComparer(() => s.FurnitureSortOrder);
        s.FurnitureSortOrder = new List<EFurniture> { EFurniture.Bed, EFurniture.Desk };
        Require(comparer.Compare(EFurniture.Bed, EFurniture.Desk) < 0 && comparer.Compare(EFurniture.Airship, (EFurniture)9000) < 0,
            "Comparer reads current configured order and retains the numeric fallback");
    }
    IEnumerator Flow<T,TTab>(HomeSkinContent<T,TTab> content, Services services, HomeDecorationItemType itemType,
        T category, int ownedId, int previewId, int secondId, T secondCategory) where T : Enum where TTab : HomeSkinSubTabItem<T>
    {
        var type = Base<T,TTab>(); var scope = content.gameObject;
        var viewConfig = ScriptableObject.CreateInstance<HomeViewControlConfig>();
        content.Services = services; content.ViewConfig = viewConfig;
        var tab = new GameObject("Subtab template", typeof(RectTransform)); tab.transform.SetParent(scope.transform, false);
        content.SubTabItem = tab.AddComponent<TTab>(); content.SubTabItem.ItemToggle = tab.AddComponent<Toggle>(); tab.SetActive(false);
        var slot = new GameObject("Subtab slot", typeof(RectTransform)); slot.transform.SetParent(scope.transform, false);
        content.SubTabItemSlot = slot.transform; content.ToggleGroup = slot.AddComponent<ToggleGroup>();
        var scroll = slot.AddComponent<ScrollRect>(); scroll.viewport = (RectTransform)slot.transform; scroll.content = (RectTransform)slot.transform;
        type.GetField("mScrollRect", Hidden).SetValue(content, scroll);
        content.HomeSkinItemScrollRect = slot.AddComponent<LoopHorizontalScrollRect>();
        // This state/controller check has no visible cells. Give the real loop
        // control a zero-size viewport and a distinct empty content node.
        // Native row creation and rendered layout belong to the full UI flow.
        var cells = new GameObject("Empty loop content", typeof(RectTransform)); cells.transform.SetParent(slot.transform, false);
        ((RectTransform)slot.transform).sizeDelta = Vector2.zero;
        ((RectTransform)cells.transform).sizeDelta = Vector2.zero;
        content.HomeSkinItemScrollRect.viewport = (RectTransform)slot.transform;
        content.HomeSkinItemScrollRect.content = (RectTransform)cells.transform;
        ProfessionGameObjectPoolBridge.Provider = (owner, prefab, parent, stays) => {
            var clone = Instantiate(prefab, parent, stays); clone.GetComponent<TTab>().Services = services; return clone;
        };
        if (Field(type, content, "mItemSkinDict") == null) Call(type, content, "Awake");
        content.Init(itemType, previewId);
        Call(type, content, "OnEnableAndInited");
        var selection = (SortedDictionary<T,HomeSkinItemInfo>)Field(type, content, "mSelectDict");
        Require(services.Player.Listeners == 1 && Equals(Field(type, content, "mSelectType"), category),
            "Original content subscribes once and the requested preview chooses its category");
        Require(selection[category].IsPreview && selection[category].ItemInfo.ClassId == previewId
            && services.Previews.Last().ItemId == previewId && !services.Previews.Last().IsReset && services.EquipCalls == 0,
            "Opening an unowned preview changes display without an equip request");
        yield return null;
        int reads = services.Reads; services.Player.Push(new Info { ClassId = itemType == HomeDecorationItemType.FurnitureSkin ? 100 : 10 });
        Require(services.Reads == reads, "Inventory events from another item family leave this content unchanged");
        services.Player.Push(services.GetItemInfo(ownedId));
        Require(services.Reads > reads && Equals(Field(type, content, "mSelectType"), category), "Matching inventory events refresh data while keeping the selected category");
        yield return null;
        var owned = new HomeSkinItemInfo { ItemInfo = services.GetItemInfo(ownedId) };
        Call(type, content, "OnSelectSkinItem", owned);
        Require(services.EquipCalls == 1 && selection[category].IsPreview, "Owned selection waits for successful persistence before changing selected data");
        services.Pending(); services.Pending = null;
        Require(selection[category] == owned, "Successful equip callback selects the owned item");
        int equips = services.EquipCalls;
        Call(type, content, "OnSelectSkinItem", owned);
        Require(services.EquipCalls == equips && services.Previews.Last().ItemId == ownedId,
            "Selecting the currently equipped item follows the original preview branch without another write");
        if (secondId > 0) {
            type.GetField("mSelectType", Hidden).SetValue(content, secondCategory);
            Call(type, content, "OnSelectSkinItem", new HomeSkinItemInfo { ItemInfo = services.GetItemInfo(secondId) });
        }
        int beforeReset = services.Previews.Count;
        services.OnPreview = data => { if (data.IsReset) Require(selection.Count > 0, "Preview restore publishes before clearing selected data"); };
        content.Close(); Call(type, content, "OnDisableAndInited");
        var resets = services.Previews.Skip(beforeReset).ToArray();
        Require(resets.Length == (secondId > 0 ? 2 : 1) && resets.All(value => value.IsReset)
            && resets.Any(value => value.ItemId == ownedId), "Disable restores each previewed slot using its current saved skin, including a selection saved after opening");
        Require(services.Player.Listeners == 0 && selection.Count == 0, "Disable releases inventory subscription and selected state");
        beforeReset = services.Previews.Count; Call(type, content, "ResetPreviewSkinItems");
        Require(services.Previews.Count == beforeReset, "Repeated reset cannot replay old previews");
        Destroy(viewConfig); Destroy(scope); yield return null;
    }
    IEnumerator Check()
    {
        Collections();
        var s = Data(); var root = new GameObject("Furniture content controller"); root.SetActive(false);
        var furniture = root.AddComponent<HomeSkinFurnitureContent>();
        furniture.Services = s;
        s.BuildingOwned = false;
        bool allowed = (bool)Call(typeof(HomeSkinFurnitureContent), furniture, "OnCanSelectSkinItem", new HomeSkinItemInfo { ItemInfo = s.GetItemInfo(12), IsPreview = true });
        Require(!allowed && s.Messages.Single() == "ui_preview_furniture_skin_not_unlock", "Unowned furniture rejects selection with its original message key");
        s.BuildingOwned = true;
        yield return Flow(furniture, s, HomeDecorationItemType.FurnitureSkin, EFurniture.Bed, 11, 12, 20, EFurniture.Desk);
        s = Data(); root = new GameObject("Theme content controller"); root.SetActive(false);
        yield return Flow(root.AddComponent<HomeSkinThemeContent>(), s, HomeDecorationItemType.HomeThemeSkin, HomeThemeType.House, 101, 102, 200, HomeThemeType.Background);
        s = Data(); root = new GameObject("Environment content controller"); root.SetActive(false);
        yield return Flow(root.AddComponent<HomeSkinEnvironmentContent>(), s, HomeDecorationItemType.HomeEnvironmentSkin, HomeEnvironmentType.Weather, 301, 302, 0, HomeEnvironmentType.None);
        Debug.Log("HOME_DECORATION_CONTENT_CHECKS=" + checks);
    }
}
