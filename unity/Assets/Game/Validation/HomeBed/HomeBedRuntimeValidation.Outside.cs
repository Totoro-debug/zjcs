using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeEntityRuntime;
using Zjcs.Official.HomeSceneUiControls;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.Progression;
using Zjcs.Presentation.Home;
using Object = UnityEngine.Object;
#if UNITY_EDITOR
using UnityEditor;
#endif

public static partial class HomeBedRuntimeValidation
{
#if UNITY_EDITOR
    static void ValidateNativeOutsideFields()
    {
        int fields = 0;
        var metadata = new HashSet<string> { "m_ObjectHideFlags", "m_CorrespondingSourceObject", "m_PrefabInstance", "m_PrefabAsset",
            "m_GameObject", "m_Enabled", "m_EditorHideFlags", "m_Script", "m_Name", "m_EditorClassIdentifier", "references" };
        foreach (string path in AssetDatabase.FindAssets("t:Prefab", new[] { "Assets/Official/Home/HouseOutside/Current" })
            .Select(AssetDatabase.GUIDToAssetPath)) {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            Require(prefab, "Import original exterior: " + path);
            foreach (Transform child in prefab.GetComponentsInChildren<Transform>(true))
                Require(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(child.gameObject) == 0,
                    "Original exterior has bound scripts: " + prefab.name + "/" + child.name);
            string yaml = File.ReadAllText(path).Replace("\r\n", "\n");
            foreach (var component in prefab.GetComponentsInChildren<MonoBehaviour>(true)) {
                if (!(component.GetType().Namespace ?? "").StartsWith("Zjcs.", StringComparison.Ordinal)) continue;
                Require(AssetDatabase.TryGetGUIDAndLocalFileIdentifier(component, out string _, out long id), "Exterior component retains local identity");
                var block = System.Text.RegularExpressions.Regex.Match(yaml,
                    "(?ms)^--- !u!114 &" + id + "\\nMonoBehaviour:\\n(.*?)(?=^--- !u!|\\z)");
                Require(block.Success, "Find serialized exterior controller: " + component.GetType().Name);
                var serialized = new SerializedObject(component);
                foreach (System.Text.RegularExpressions.Match field in System.Text.RegularExpressions.Regex.Matches(block.Groups[1].Value, "(?m)^  ([A-Za-z_][A-Za-z0-9_]*):")) {
                    string key = field.Groups[1].Value;
                    if (metadata.Contains(key)) continue;
                    Require(serialized.FindProperty(key) != null, "Retain exterior field " + prefab.name + "/" + component.GetType().Name + "." + key);
                    fields++;
                }
            }
        }
        Debug.Log("HOME_OUTSIDE_NATIVE_FIELDS_PASSED: " + fields);
    }
#endif

    static void CheckOutside(string expected)
    {
        var live = home.NativeHouseOutsideInstance;
        Require(live && live.name == expected + "(Clone)" && live.activeInHierarchy
            && live.transform.parent.name == "HouseOutsideSlot", "Live exterior uses original prefab and slot: " + expected);
        Require(live.GetComponentsInChildren<Component>(true).All(c => c), "Exterior has zero missing components: " + expected);
        Require(live.GetComponentsInChildren<Renderer>(true).Any(r => r.sharedMaterials.Any(m => m && m.shader && m.shader.isSupported)),
            "Exterior uses supported native materials: " + expected);
        var owner = Field<object>(home, "storage");
        var registry = (Zjcs.Official.HomeEntityRuntime.IHomeEntityManager)Field<object>(owner, "entityRegistry");
        Require(registry.GetThemeGameObject(new ThemeBindInfo { ThemeType = HomeThemeType.HouseOutside }) == live,
            "Shared entity lookup returns live exterior: " + expected);
        // Provider types are queried by their original concrete type.
        var providers = live.GetComponent<HomeEntityDataProvider>();
        Require(providers && providers.DataDic.Count > 0, "Exterior retains navigation/binding data: " + expected);
        foreach (var follower in live.GetComponentsInChildren<HomeCameraFollower>(true))
            Require(follower.Target == home.Scene.Camera.transform, "Original exterior follower uses actual scene camera");
        foreach (var follower in live.GetComponentsInChildren<SkeletonRendererFollower>(true))
            Require(follower.SkeletonRenderer is IProfessionFollowerRenderer, "Exterior bone follower uses live Spine adapter");
        CheckNativeRoomEnvironment(live, expected);
        home.Scene.SetLayerGroupVisible("/HouseOutside/", true);
        Require(Field<Dictionary<int, List<GameObject>>>(home.Scene, "themeBaseObjects")[3].All(go => !go.activeInHierarchy),
            "Environment refresh leaves retained exterior layers hidden: " + expected);
        var states = Field<IDictionary>(owner, "instances");
        var state = states[live];
        var binding = live.GetComponent<HomePlayableClipBind>();
        if (binding && binding.ClipDatas.Count > 0) {
            var graph = Field<UnityEngine.Playables.PlayableGraph>(state, "Timeline");
            Require(graph.IsValid() && graph.GetOutputCount() == binding.ClipDatas.Count, "All exterior timeline outputs are live: " + expected);
            double expectedTime = Resources.Load<HomeNativeEnvironmentAssets>("Home/HomeNativeEnvironmentAssets").Duration
                * (double)Prop<float>(home.Environment, "DayPhase");
            foreach (var clip in Field<List<UnityEngine.Animations.AnimationClipPlayable>>(state, "Clips"))
                Require(Math.Abs(UnityEngine.Playables.PlayableExtensions.GetTime(clip) - expectedTime) < .00001,
                    "Exterior samples original shared timeline: " + expected);
        }
        Require(states.Keys.Cast<GameObject>().Count(go => go && go.transform.parent == live.transform.parent) == 1,
            "Old exterior and timeline ownership are released: " + expected);
    }

    static void OwnOutsideItem(int id)
    {
        if (home.Profile.InventoryCount(id) > 0) return;
        Require(home.Profile.ApplyInventoryTransaction("outside-test:own:" + id, save => {
            if (!OfflineInventoryOperations.Grant(save.Player, id, 1, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                throw new InvalidOperationException("Cannot seed isolated exterior item: " + id);
        }).IsApplied, "Own item only in isolated inventory: " + id);
    }

    static IEnumerator SelectOutsideItem(int id)
    {
        home.Hud.ShowHomeSkins();
        HomeSkinPanel panel = null;
        yield return WaitForDialogReady<HomeSkinPanel>(value => panel = value);
        Require(panel, "Native decoration entry opens requested item: " + id);
        var main = panel.MainTabItems.Single(tab => tab.TabType == (id < 4900 ? HomeSkinType.Theme : HomeSkinType.Environment));
        Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(main.GetComponent<WorldTabItem>(), Require);
        yield return WaitFrames(4);
        Toggle sub = id < 4900
            ? panel.GetComponentsInChildren<HomeSkinThemeSubTabItem>(false)
                .Single(tab => Field<HomeThemeType>(tab, "mEnumType") == HomeThemeType.HouseOutside).ItemToggle
            : panel.GetComponentsInChildren<HomeSkinEnvironmentSubTabItem>(false)
                .Single(tab => Field<HomeEnvironmentType>(tab, "mEnumType") == HomeEnvironmentType.Weather).ItemToggle;
        Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(sub, Require);
        yield return WaitFrames(3);
        Button FindItem() => panel.GetComponentsInChildren<HomeSkinItem>(false)
            .FirstOrDefault(item => item.ItemInfo != null && item.ItemInfo.ItemInfo.ClassId == id)?.ItemIcon.Button;
        var list = id < 4900 ? panel.GetComponentInChildren<HomeSkinThemeContent>().HomeSkinItemScrollRect
            : panel.GetComponentInChildren<HomeSkinEnvironmentContent>().HomeSkinItemScrollRect;
        yield return Zjcs.Validation.HomeCommon.HomeValidationInput.ScrollLoopIntoView(list, FindItem, Require);
        Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(FindItem(), Require);
        yield return WaitFrames(4);
        int selected = home.Session.SkinOf(id < 4900 ? 1 : 2, id < 4900 ? 3 : 1)?.SkinItemId
            ?? (id < 4900 ? 4600 : 4900);
        Require(selected == id,
            "Original card saves selected theme/weather: " + id);
        yield return CloseRoomDecoration(panel);
    }

    static IEnumerator CheckNativeOutsideThemes(string slot, string saveRoot, NativePointer pointer)
    {
        var themes = JsonUtility.FromJson<HomeEntityCreationCatalog.Payload>(Resources.Load<TextAsset>("Home/EntityCreation/catalog").text)
            .ThemeSkins.Where(row => row.ThemeType == HomeThemeType.HouseOutside)
            .OrderBy(row => row.IsDefault).ThenBy(row => row.Order).ToArray();
        foreach (var theme in themes) {
            int id = theme.SkinItemId;
            if (!theme.IsDefault) {
                var committed = home.NativeHouseOutsideInstance;
                var committedTimeline = Field<UnityEngine.Playables.PlayableGraph>(
                    Field<IDictionary>(Field<object>(home, "storage"), "instances")[committed], "Timeline");
                string committedName = committed.name;
                int committedId = home.Session.SkinOf(1, 3)?.SkinItemId ?? 4600;
                Require(home.Profile.InventoryCount(id) == 0, "Preview unowned original exterior: " + id);
                home.Hud.ShowHomeSkins(previewItemId: id);
                HomeSkinPanel preview = null;
                yield return WaitForDialogReady<HomeSkinPanel>(value => preview = value);
                yield return WaitFrames(4);
                Require(preview && !committed, "Unowned exterior preview replaces actual instance: " + id);
                Require(!committedTimeline.IsValid(), "Preview releases the previous exterior animation graph: " + id);
                CheckOutside(theme.PrefabName);
                Require((home.Session.SkinOf(1, 3)?.SkinItemId ?? 4600) == committedId && home.Profile.InventoryCount(id) == 0,
                    "Preview preserves saved selection and inventory: " + id);
                yield return Capture("outside-preview-" + id + ".png");
                yield return CloseRoomDecoration(preview);
                Require(home.NativeHouseOutsideInstance.name == committedName, "Closing preview restores saved exterior: " + id);
                OwnOutsideItem(id);
            }
            yield return SelectOutsideItem(id);
            CheckOutside(theme.PrefabName);
            yield return CaptureOutside("outside-" + id + ".png");
            OwnOutsideItem(4901);
            yield return SelectOutsideItem(4901);
            CheckOutside(theme.PrefabName + "Snow");
            yield return CaptureOutside("outside-" + id + "-snow.png");
            home.Close(); home = null;
            yield return WaitFrames(4);
            home = OpenHome(slot, saveRoot, pointer);
            yield return WaitFrames(8);
            Require(home.Session.SkinOf(1, 3)?.SkinItemId == id && home.Session.SkinOf(2, 1)?.SkinItemId == 4901,
                "Cold restore retains exterior and snow selections: " + id);
            CheckOutside(theme.PrefabName + "Snow");
            yield return CaptureOutside("outside-" + id + "-restored.png");
            yield return SelectOutsideItem(4900);
            CheckOutside(theme.PrefabName);
        }
    }

    static IEnumerator CheckNativeOutsideViews()
    {
        var themes = JsonUtility.FromJson<HomeEntityCreationCatalog.Payload>(Resources.Load<TextAsset>("Home/EntityCreation/catalog").text)
            .ThemeSkins.Where(row => row.ThemeType == HomeThemeType.HouseOutside)
            .OrderBy(row => row.IsDefault).ThenBy(row => row.Order).ToArray();
        OwnOutsideItem(4901);
        foreach (var theme in themes) {
            if (!theme.IsDefault) OwnOutsideItem(theme.SkinItemId);
            yield return SelectOutsideItem(theme.SkinItemId);
            yield return SelectOutsideItem(4900);
            CheckOutside(theme.PrefabName);
            yield return CaptureOutside("outside-" + theme.SkinItemId + ".png");
            yield return SelectOutsideItem(4901);
            CheckOutside(theme.PrefabName + "Snow");
            yield return CaptureOutside("outside-" + theme.SkinItemId + "-snow.png");
        }
    }

    static IEnumerator CaptureOutside(string filename)
    {
        home.Hud.ShowHomeSkins();
        HomeSkinPanel panel = null;
        yield return WaitForDialogReady<HomeSkinPanel>(value => panel = value);
        Require(panel, "Open original exterior view for rendered verification: " + filename);
        var main = panel.MainTabItems.Single(tab => tab.TabType == HomeSkinType.Theme);
        Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(main.GetComponent<WorldTabItem>(), Require);
        yield return WaitFrames(4);
        var sub = panel.GetComponentsInChildren<HomeSkinThemeSubTabItem>(false)
            .Single(tab => Field<HomeThemeType>(tab, "mEnumType") == HomeThemeType.HouseOutside).ItemToggle;
        Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(sub, Require);
        float deadline = Time.realtimeSinceStartup + 120;
        while (Field<bool>(panel.ViewController, "mInFocusing") && Time.realtimeSinceStartup < deadline) yield return null;
        Require(!Field<bool>(panel.ViewController, "mInFocusing"), "Original exterior focus animation completes before capture");
        yield return WaitFrames(3);
        yield return Capture(filename);
        yield return CloseRoomDecoration(panel);
    }
}
