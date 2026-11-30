using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Offline.HomeNativeAssets;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeEntityRuntime;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class HomeRoomBindingValidation
{
    const string Key = "Zjcs.HomeRoomBindingValidation";
    static IEnumerator checks;
    static int frame = -1, errors;
    static Context context;
    static HomeNativeRoomBinding binding;
    static HomeRoomBindingValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false)) {
                Application.logMessageReceived += OnLog; checks = Check();
            }
        };
        EditorApplication.update += () => {
            if (checks == null || !EditorApplication.isPlaying || frame == Time.frameCount) return;
            frame = Time.frameCount;
            try { if (!checks.MoveNext()) Finish(errors == 0 ? null : new Exception("Unexpected Unity errors: " + errors)); }
            catch (Exception failure) { Finish(failure); }
        };
    }
    public static void Run()
    {
        string project = Environment.GetEnvironmentVariable("ZJCS_HOME_ROOM_BINDING_PROJECT");
        if (string.IsNullOrEmpty(project) || System.IO.Path.GetFullPath(Application.dataPath) != System.IO.Path.Combine(System.IO.Path.GetFullPath(project), "Assets"))
            throw new InvalidOperationException("Select the isolated room-binding project explicitly");
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        AudioListener.volume = 0; Application.runInBackground = true;
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode();
    }
    static void Require(bool condition, string text) { if (!condition) throw new Exception(text); Debug.Log("ROOM_CHECK: " + text); }
    static void OnLog(string text, string stack, LogType type) { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    static void Finish(Exception failure)
    {
        checks = null; SessionState.SetBool(Key, false);
        binding?.Dispose(); context?.Dispose();
        Application.logMessageReceived -= OnLog;
        if (failure == null) Debug.Log("HOME_ROOM_BINDING_PASSED: original theme/furniture creators, six real room hierarchies, slot rebinding, release ordering, stable addresses and teardown. Formal city UI/save verification remains separate.");
        else Debug.LogException(failure);
        EditorApplication.Exit(failure == null ? 0 : 1);
    }
    static IEnumerator Check()
    {
        context = new Context();
        var slots = new Dictionary<EFurniture, Transform> { { EFurniture.Cart, context.CartSlot } };
        var supported = new[] { EFurniture.Bed, EFurniture.StorageBox, EFurniture.DiningTable, EFurniture.Desk, EFurniture.Cart };
        binding = new HomeNativeRoomBinding(context, slots, supported, context.HouseSlot);
        var old = new List<GameObject>();
        foreach (int id in new[] { 4700, 4701, 4702, 4703, 4704, 4705, 4700 }) {
            context.Skin = id;
            context.Events.Clear();
            if (binding.House) binding.ChangeHouse(id); else binding.Open();
            Require(binding.House && binding.Room && binding.House.GetComponentsInChildren<Component>(true).All(value => value), "Complete real room is available for theme " + id);
            foreach (var type in supported) {
                var instance = binding.GetFurniture(type);
                Transform expected = type == EFurniture.Cart ? context.CartSlot : binding.Room.FurnitureDict[type];
                Require(instance && instance.transform.parent == expected && slots[type] == expected,
                    "Original furniture creator uses actual room/base slot: " + id + "/" + type);
            }
            if (old.Count != 0) {
                int remove = context.Events.IndexOf("remove-house");
                int create = context.Events.IndexOf("create-house");
                Require(remove == 0 && create > 0 && context.Events.Take(create).Count(value => value == "remove-furniture") == supported.Length,
                    "Old room callback precedes all furniture releases and new room registration");
                yield return null;
                Require(old.All(value => !value), "Previous room and furniture instances are destroyed after replacement");
            }
            old = new List<GameObject> { binding.House };
            old.AddRange(supported.Select(binding.GetFurniture));
            var before = binding.House;
            context.Events.Clear(); binding.ChangeHouse(id);
            Require(binding.House == before && context.Events.Count == 0, "Selecting the same original prefab preserves its instances and callbacks");
            yield return null;
        }
        binding.Dispose(); binding.Dispose();
        Require(binding.House == null && binding.Room == null && slots.Count == 1 && slots[EFurniture.Cart] == context.CartSlot,
            "Disposal restores base slots, removes room slots and is idempotent");
        yield return null;
        Require(old.All(value => !value) && context.Created.All(value => !value), "No owned room/furniture instances survive disposal");
    }
    sealed class Context : IHomeEntityManagerContext, IHomeEntitySkinData, IHomeEntityResourceLoader, IDisposable
    {
        public readonly List<string> Events = new List<string>();
        public readonly List<GameObject> Created = new List<GameObject>();
        readonly GameObject root;
        readonly HomeNativePrefabLoader loader = new HomeNativePrefabLoader();
        readonly Dictionary<string, GameObject> fixtureFurniture = new Dictionary<string, GameObject>();
        public readonly Transform HouseSlot, CartSlot;
        public int Skin = 4700;
        public Context()
        {
            root = new GameObject("InactiveRoomBindingFixture"); root.SetActive(false);
            HouseSlot = new GameObject("ExplicitHouseSlotFixture").transform; HouseSlot.SetParent(root.transform, false);
            CartSlot = new GameObject("ExplicitCartSlotFixture").transform; CartSlot.SetParent(root.transform, false);
            Tables = HomeEntityCreationCatalog.Load(); PrefabPaths = new HomeEntityPrefabPaths(Tables);
        }
        public IHomeEntityResourceLoader ResourceLoader => this;
        public IHomeFurnitureChangePublisher FurnitureChangePublisher => null;
        public IHomeEntitySkinData PlayerData => this;
        public IHomeEntityPrefabTables Tables { get; }
        public HomeEntityPrefabPaths PrefabPaths { get; }
        public int PreviewWeatherId => 0;
        public int GetThemeSkinId(HomeThemeType type) => Skin;
        public int GetEnvironmentSkinId(HomeEnvironmentType type) => 0;
        public int GetFurnitureSkinId(EFurniture type) => type == EFurniture.Bed ? 4201 : type == EFurniture.StorageBox ? 4210 : type == EFurniture.DiningTable ? 4205 : type == EFurniture.Desk ? 4202 : 4206;
        public IHomeEntityPrefabHandle LoadPrefab(string path)
        {
            if (path.StartsWith("Home/Dynamic/Theme/House/", StringComparison.Ordinal)) return loader.LoadPrefab(path);
            // Furniture controllers/UI are tested by their feature flows. This
            // fixture isolates creator ownership/parenting using inert models.
            if (!fixtureFurniture.TryGetValue(path, out var prefab)) {
                prefab = new GameObject("InertFurnitureLifetimeFixture"); prefab.SetActive(false);
                prefab.transform.SetParent(root.transform, false); fixtureFurniture[path] = prefab;
            }
            return new Handle { Result = prefab };
        }
        public GameObject Instantiate(GameObject prefab, Transform parent, bool worldPositionStays)
        { var value = Object.Instantiate(prefab, parent, worldPositionStays); Created.Add(value); return value; }
        public void OnEntityCreated(GameObject value) => Events.Add(value.GetComponent<HomeSlotEntityData>() ? "create-house" : "create-furniture");
        public void OnEntityWillDestroy(GameObject value) => Events.Add(value.GetComponent<HomeSlotEntityData>() ? "remove-house" : "remove-furniture");
        public void Dispose() { loader.Dispose(); if (root) Object.DestroyImmediate(root); }
        sealed class Handle : IHomeEntityPrefabHandle { public GameObject Result { get; set; } public void Release() { Result = null; } }
    }
}
