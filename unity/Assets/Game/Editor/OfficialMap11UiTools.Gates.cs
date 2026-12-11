using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Equipment;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Combat;
using Zjcs.Presentation.World;

namespace Zjcs.Editor
{
    public static partial class OfficialMap11UiTools
    {
        private const string Map11GateSourcePath = "Assets/Official/World/Map/11/UI/Mechanisms/map11-gate-ui.json";
        private const string Map11GateUiDestination = "Assets/Game/Resources/Map11/UI";
        private const string Map11GateCatalogPath = "Assets/Game/Resources/Map11/Native/gate-display-catalog.asset";

        [MenuItem("Zjcs/World/Map11/Import Official Map 11 Gate UI")]
        public static void ImportMap11Gates()
        {
            AssetDatabase.Refresh();
            string raw = File.ReadAllText(Map11GateSourcePath);
            var data = JsonUtility.FromJson<OfficialMap11UiData>(raw);
            if (data == null || string.IsNullOrEmpty(data.manifest) || data.mapClassId != 11
                || data.panels == null || data.panels.Length == 0
                || data.components == null || data.sprites == null)
                throw new InvalidDataException("Pinned official Map 11 gate UI payload is incomplete.");

            var document = (Dictionary<string, object>)OfficialEquipmentJson.Parse(raw, true);
            var rawComponents = ((List<object>)document["components"]).Cast<Dictionary<string, object>>().ToArray();
            var sprites = ImportSprites(data.sprites);
            var btnController = AssetDatabase.LoadAssetAtPath<AnimatorController>(
                "Assets/Game/Resources/World/Mainline/HandIn/Btn_Base_Click.controller");
            if (btnController == null)
                throw new InvalidDataException("Missing shared Btn_Base_Click.controller.");

            Directory.CreateDirectory(Map11GateUiDestination);
            Directory.CreateDirectory(Path.GetDirectoryName(Map11GateCatalogPath));

            var iconPrefabs = new Dictionary<int, GameObject>();
            var host = new GameObject("Map11GateUiRestoration", typeof(RectTransform));
            try
            {
                // Restore icon prefabs first, then dialog prefabs.
                foreach (var panel in data.panels.OrderBy(p => p.key.EndsWith("_DialogIcon", StringComparison.Ordinal) ? 0 : 1))
                {
                    if (!panel.key.EndsWith("_DialogIcon", StringComparison.Ordinal)
                        && panel.key != "RoadblockRankStageDialog"
                        && panel.key != "RoadblockCombatRatingDialog"
                        && panel.key != "RoadblockSubmitDialog")
                        continue;

                    var renderer = new OfficialBattleHudRenderer(OfficialBattleHudCatalog.LoadDefault(),
                        uri => sprites.TryGetValue(uri, out Sprite sprite) ? sprite : null);
                    GameObject root = renderer.CreateSubtree(panel.BuildRoot(), host.transform);

                    GameObject RequireGo(string path) => renderer.Find(path)
                        ?? throw new InvalidDataException($"Missing Map 11 gate UI node '{path}' in panel '{panel.key}'.");
                    Transform Require(string path) => RequireGo(path).transform;
                    T Comp<T>(string path) where T : Component => RequireGo(path).GetComponent<T>()
                        ?? throw new InvalidDataException($"Missing component {typeof(T).Name} at '{path}'.");
                    Dictionary<string, object> Fields(OfficialMap11UiComponent c) => (Dictionary<string, object>)
                        rawComponents.Single(v => (string)v["panel"] == c.panel && (string)v["path"] == c.path && (string)v["type"] == c.type)["fields"];

                    foreach (var node in panel.nodes.Where(n => n.scripts != null && n.scripts.Contains("NoDrawingRayCast")))
                    {
                        GameObject target = RequireGo(node.path);
                        var placeholder = target.GetComponent<Graphic>();
                        if (placeholder != null) UnityEngine.Object.DestroyImmediate(placeholder);
                        var ndr = target.AddComponent<Zjcs.Official.UI.NoDrawingRayCast>();
                        var btn = target.GetComponent<Button>();
                        if (btn != null) btn.targetGraphic = ndr;
                    }

                    BindSupportPrefab(root, panel.key, data, Require, sprites);

                    // Pass 1: Leaf / core UI components referenced by higher-level scripts.
                    foreach (var component in data.components.Where(c => c.panel == panel.key))
                    {
                        if (component.type == "MultiLanguageText")
                        {
                            var go = Require(component.path).gameObject;
                            var txt = go.GetComponent<WorldMultiLanguageText>() ?? go.AddComponent<WorldMultiLanguageText>();
                            txt.myKey = component.fields.myKey;
                        }
                        else if (component.type == "Image" || component.type == "MirrorImage")
                        {
                            var img = Require(component.path).GetComponent<Image>();
                            if (img != null) img.enabled = component.fields.m_Enabled != 0;
                        }
                        else if (component.type == "ScrollRect")
                        {
                            var scroll = Comp<ScrollRect>(component.path);
                            if (!string.IsNullOrEmpty(component.fields.m_Content))
                                scroll.content = (RectTransform)Require(component.fields.m_Content);
                            if (!string.IsNullOrEmpty(component.fields.m_Viewport))
                                scroll.viewport = (RectTransform)Require(component.fields.m_Viewport);
                        }
                        else if (component.type == "PopupWindow")
                        {
                            RestoreGatePopup(panel.key, component, Require, Map11GateUiDestination);
                        }
                        else if (component.type == "PreviewTool")
                        {
                            var go = Require(component.path).gameObject;
                            if (go.GetComponent<WorldPreviewTool>() == null) go.AddComponent<WorldPreviewTool>();
                        }
                        else if (component.type == "MaintainGlobalScaleUI")
                        {
                            var go = Require(component.path).gameObject;
                            if (go.GetComponent<WorldMaintainGlobalScaleUI>() == null) go.AddComponent<WorldMaintainGlobalScaleUI>();
                        }
                    }

                    // Pass 2: Composite scripts referencing WorldMultiLanguageText / Button / GameObjects.
                    foreach (var component in data.components.Where(c => c.panel == panel.key))
                    {
                        if (component.type == "WorldStageOperationWindowClickUi")
                        {
                            var fields = Fields(component);
                            var clickUi = Require(component.path).gameObject.AddComponent<WorldStageOperationWindowClickUi>();
                            var list = new List<WorldStageOperationWindowClickUi.ClickData>();
                            foreach (var entry in ((List<object>)fields["mDatas"]).Cast<Dictionary<string, object>>())
                            {
                                string btnPath = entry["Button"] as string;
                                if (string.IsNullOrEmpty(btnPath)) continue;
                                list.Add(new WorldStageOperationWindowClickUi.ClickData
                                {
                                    ClickType = Convert.ToInt32(entry["ClickType"]),
                                    Button = Comp<Button>(btnPath),
                                });
                            }
                            clickUi.mDatas = list.ToArray();
                        }
                        else if (component.type == "ConditionItem")
                        {
                            var fields = Fields(component);
                            var item = Require(component.path).gameObject.AddComponent<WorldConditionItem>();
                            if (fields["mDesc"] is string descPath && !string.IsNullOrEmpty(descPath))
                                item.mDesc = Comp<WorldMultiLanguageText>(descPath);
                            item.mStateSwitcher = BuildStateSwitcher(fields["mStateSwitcher"], fields["references"], Require);
                        }
                        else if (component.type == "CountRedDotImage")
                        {
                            var fields = Fields(component);
                            var redDot = Require(component.path).gameObject.AddComponent<WorldCountRedDotImage>();
                            if (fields["mCountLanguage"] is string cntPath && !string.IsNullOrEmpty(cntPath))
                                redDot.mCountLanguage = Comp<WorldMultiLanguageText>(cntPath);
                        }
                    }

                    // Bind Btn_Base_Click Animator on button nodes that use it.
                    foreach (var node in panel.nodes)
                    {
                        var go = RequireGo(node.path);
                        if (go.GetComponent<Button>() != null && go.name != "LimitTip" && go.GetComponent<Animator>() == null)
                        {
                            var anim = go.AddComponent<Animator>();
                            anim.runtimeAnimatorController = btnController;
                        }
                    }

                    // Attach runtime view MonoBehaviour for each of the 3 new Roadblock dialogs.
                    if (panel.key == "RoadblockRankStageDialog")
                        BindRankDialogView(root, panel.key, data.components, rawComponents, Require, RequireGo, Comp<Button>);
                    else if (panel.key == "RoadblockCombatRatingDialog")
                        BindCombatRatingDialogView(root, panel.key, data.components, rawComponents, Require, RequireGo, Comp<Button>);
                    else if (panel.key == "RoadblockSubmitDialog")
                        BindSubmitDialogView(root, panel.key, data.components, rawComponents, Require, RequireGo, Comp<Button>);

                    foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
                    {
                        if (GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject) != 0)
                            throw new InvalidDataException($"Restored Map 11 gate prefab '{panel.key}' has a missing script on '{t.name}'.");
                    }
                    foreach (MonoBehaviour mb in root.GetComponentsInChildren<MonoBehaviour>(true))
                    {
                        if (mb != null && mb.GetType().Assembly.GetName().Name == "Assembly-CSharp")
                            throw new InvalidDataException($"Dummy Assembly-CSharp script remains in '{panel.key}': {mb.GetType().FullName}");
                    }

                    string prefabPath = Map11GateUiDestination + "/" + panel.key + ".prefab";
                    var savedPrefab = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                    if (savedPrefab == null)
                        throw new InvalidOperationException("Failed to save Map 11 gate prefab: " + prefabPath);

                    if (panel.key.EndsWith("_11_DialogIcon", StringComparison.Ordinal))
                    {
                        int cid = int.Parse(panel.key.Split('_')[0]);
                        iconPrefabs[cid] = savedPrefab;
                    }

                    UnityEngine.Object.DestroyImmediate(root);
                }
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(host);
            }

            // Build & save OfficialMap11GateCatalog asset.
            var catalog = AssetDatabase.LoadAssetAtPath<OfficialMap11GateCatalog>(Map11GateCatalogPath);
            if (catalog == null)
            {
                catalog = ScriptableObject.CreateInstance<OfficialMap11GateCatalog>();
                AssetDatabase.CreateAsset(catalog, Map11GateCatalogPath);
            }
            catalog.manifest = data.manifest;

            string bgUri = (string)document["mapBackgroundSprite"];
            string item320Uri = (string)document["item320Sprite"];
            catalog.mapBackgroundSprite = sprites[bgUri];
            catalog.item320Sprite = sprites[item320Uri];
            if (document.TryGetValue("itemSprites", out var rawItemSprites) && rawItemSprites is List<object> itemSpriteList)
            {
                catalog.itemSprites = itemSpriteList
                    .Cast<Dictionary<string, object>>()
                    .Select(entry => new OfficialMap11GateCatalog.ItemSpriteEntry
                    {
                        itemId = Convert.ToInt32(entry["itemId"]),
                        sprite = sprites[(string)entry["sprite"]],
                    })
                    .ToArray();
            }

            catalog.dialogIcons = iconPrefabs.OrderBy(kv => kv.Key)
                .Select(kv => new OfficialMap11GateCatalog.IconEntry { entityClassId = kv.Key, dialogIcon = kv.Value })
                .ToArray();

            catalog.texts = data.texts.Select(t => new OfficialMap11GateCatalog.TextEntry { key = t.key, value = t.value }).ToArray();

            var rawGates = ((List<object>)document["gates"]).Cast<Dictionary<string, object>>().ToArray();
            var rules = new List<OfficialMap11GateCatalog.GateRule>(rawGates.Length);
            foreach (var g in rawGates)
            {
                string kindStr = (string)g["gateKind"];
                OfficialMap11GateKind kind = kindStr switch
                {
                    "Rank" => OfficialMap11GateKind.Rank,
                    "CombatRating" => OfficialMap11GateKind.CombatRating,
                    "PropStandard" => OfficialMap11GateKind.PropStandard,
                    "SubmitItem" => OfficialMap11GateKind.SubmitItem,
                    _ => throw new InvalidDataException("Unknown gateKind: " + kindStr),
                };
                var gridList = ((List<object>)g["grid"]).Select(Convert.ToInt32).ToArray();
                var baseCells = ParseCells((List<object>)g["baseBodyCells"]);
                var blockedCells = ParseCells((List<object>)g["blockedBodyCells"]);
                int costItemId = 0, costItemAmount = 0;
                if (g.TryGetValue("costItems", out var rawCost) && rawCost is List<object> costList && costList.Count > 0)
                {
                    var firstCost = (Dictionary<string, object>)costList[0];
                    costItemId = Convert.ToInt32(firstCost["itemId"]);
                    costItemAmount = Convert.ToInt32(firstCost["amount"]);
                }
                rules.Add(new OfficialMap11GateCatalog.GateRule
                {
                    placementId = Convert.ToInt32(g["placementId"]),
                    entityClassId = Convert.ToInt32(g["entityClassId"]),
                    region = Convert.ToInt32(g["region"]),
                    regionLevel = Convert.ToInt32(g["regionLevel"]),
                    regionSubRank = Convert.ToInt32(g["regionSubRank"]),
                    gridX = gridList[0],
                    gridY = gridList[1],
                    gateKind = kind,
                    targetLevel = g.TryGetValue("targetLevel", out var tl) ? Convert.ToInt32(tl) : 0,
                    targetSubRank = g.TryGetValue("targetSubRank", out var tsr) ? Convert.ToInt32(tsr) : 0,
                    levelNumberId = g.TryGetValue("levelNumberId", out var ln) ? Convert.ToInt32(ln) : 0,
                    targetCombatRating = g.TryGetValue("targetCombatRating", out var tcr) ? Convert.ToInt32(tcr) : 0,
                    propType = g.TryGetValue("propType", out var pt) ? Convert.ToInt32(pt) : 0,
                    propertyStandard = g.TryGetValue("propertyStandard", out var ps) ? Convert.ToInt32(ps) : 0,
                    costItemId = costItemId,
                    costItemAmount = costItemAmount,
                    baseBodyCells = baseCells,
                    blockedBodyCells = blockedCells,
                });
            }
            catalog.rules = rules.ToArray();
            EditorUtility.SetDirty(catalog);
            AssetDatabase.SaveAssets();
            Debug.Log($"Imported Map 11 gate UI: {iconPrefabs.Count} icons, 3 dialogs, {rules.Count} gate rules, {catalog.texts.Length} texts.");
        }

        private static void RestoreGatePopup(
            string panelKey, OfficialMap11UiComponent component, Func<string, Transform> require, string destination)
        {
            var popup = require(component.path).gameObject.AddComponent<WorldPopupWindow>();
            foreach (var sourceClip in component.fields.clips)
            {
                if (sourceClip.unknown != null && sourceClip.unknown.Any(v => v.reason != "target_absent"))
                    throw new InvalidDataException("Unresolved official popup animation bindings: " + sourceClip.name);
                var clip = new AnimationClip { name = sourceClip.name, frameRate = 30, wrapMode = sourceClip.loop ? WrapMode.Loop : WrapMode.Once };
                foreach (var track in sourceClip.tracks)
                {
                    string relative = track.path == component.path ? string.Empty : track.path.Substring(component.path.Length + 1);
                    bool scale = track.property.StartsWith("scale.", StringComparison.Ordinal);
                    bool active = track.property == "m_IsActive";
                    bool position = track.property.StartsWith("m_AnchoredPosition.", StringComparison.Ordinal);
                    bool size = track.property.StartsWith("m_SizeDelta.", StringComparison.Ordinal);
                    bool rotation = track.property.StartsWith("rotation.", StringComparison.Ordinal);
                    bool color = track.property.StartsWith("m_Color.", StringComparison.Ordinal);
                    bool fontColor = track.property.StartsWith("m_fontColor.", StringComparison.Ordinal);
                    bool enabled = track.property == "m_Enabled";
                    Type enabledTarget = !enabled ? null : track.componentType == "CanvasGroup" ? typeof(CanvasGroup)
                        : track.componentType == "Button" ? typeof(Button)
                        : track.componentType == "NoDrawingRayCast" ? typeof(Zjcs.Official.UI.NoDrawingRayCast)
                        : throw new InvalidDataException("Unknown official UI enabled target: " + track.componentType);
                    if (!scale && !active && !position && !size && !rotation && !color && !fontColor && !enabled && track.property != "m_Alpha")
                        throw new InvalidDataException("Unimplemented official popup curve: " + track.property);
                    AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve(relative,
                        enabled ? enabledTarget : scale || rotation ? typeof(Transform) : active ? typeof(GameObject) : position || size ? typeof(RectTransform)
                            : fontColor ? typeof(TextMeshProUGUI) : color ? require(track.path).GetComponent<Graphic>().GetType() : typeof(CanvasGroup),
                        scale ? "m_LocalScale." + track.property.Substring(6)
                            : rotation ? "localEulerAnglesRaw." + track.property.Substring(9) : track.property),
                        new AnimationCurve(track.keyframes.Select(k => new Keyframe(k.time, k.value,
                            active || enabled ? float.PositiveInfinity : k.inTangent,
                            active || enabled ? float.PositiveInfinity : k.outTangent)).ToArray()));
                }
                string clipPath = destination + "/" + panelKey + "-" + sourceClip.name + ".anim";
                var existing = AssetDatabase.LoadAssetAtPath<AnimationClip>(clipPath);
                if (existing == null) AssetDatabase.CreateAsset(clip, clipPath);
                else { EditorUtility.CopySerialized(clip, existing); UnityEngine.Object.DestroyImmediate(clip); clip = existing; }
                if (sourceClip.field == "mShowClip") popup.mShowClip = clip;
                else if (sourceClip.field == "mHideClip") popup.mHideClip = clip;
                else if (sourceClip.field == "mLoopClip") popup.mLoopClip = clip;
            }
        }

        private static OfficialMap11GateCatalog.OffsetCell[] ParseCells(List<object> rawCells)
        {
            var result = new OfficialMap11GateCatalog.OffsetCell[rawCells.Count];
            for (int i = 0; i < rawCells.Count; i++)
            {
                var c = ((List<object>)rawCells[i]).Select(Convert.ToInt32).ToArray();
                result[i] = new OfficialMap11GateCatalog.OffsetCell { x = c[0], y = c[1], groundType = c[2] };
            }
            return result;
        }

        private static WorldStateSwitcher<bool> BuildStateSwitcher(
            object switcherObj, object refsObj, Func<string, Transform> require, string ridFilter = null)
        {
            var swDict = (Dictionary<string, object>)switcherObj;
            string ownerPath = swDict["mOwner"] as string;
            GameObject owner = !string.IsNullOrEmpty(ownerPath) ? require(ownerPath).gameObject : null;
            var ridSet = new HashSet<long>();
            if (swDict["mStateConfigs"] is List<object> cfgs)
                foreach (var item in cfgs.Cast<Dictionary<string, object>>())
                    if (item.TryGetValue("rid", out var ridVal))
                        ridSet.Add(Convert.ToInt64(ridVal));

            var refIds = ((List<object>)((Dictionary<string, object>)refsObj)["RefIds"]).Cast<Dictionary<string, object>>();
            var stateConfigs = new List<IWorldStateConfig>();
            var goConfigField = typeof(WorldStateGameObjectConfig).GetField(
                "mStateGameObjectData", BindingFlags.NonPublic | BindingFlags.Instance);
            foreach (var rec in refIds)
            {
                long rid = Convert.ToInt64(rec["rid"]);
                if (!ridSet.Contains(rid)) continue;
                var typeClass = (string)((Dictionary<string, object>)rec["type"])["class"];
                if (typeClass != "StateGameObjectConfig") continue;
                var dataDict = (Dictionary<string, object>)((Dictionary<string, object>)rec["data"])["mStateGameObjectData"];
                var kvList = new List<WorldStateGameObjectData.StateGameObjectKV>();
                foreach (var kv in ((List<object>)dataDict["GoConfig"]).Cast<Dictionary<string, object>>())
                {
                    int stateVal = Convert.ToInt32(((Dictionary<string, object>)kv["State"])["mValue"]);
                    var gos = ((List<object>)kv["GameObjects"]).Cast<string>()
                        .Where(p => !string.IsNullOrEmpty(p))
                        .Select(p => require(p).gameObject)
                        .ToList();
                    kvList.Add(new WorldStateGameObjectData.StateGameObjectKV { State = stateVal, GameObjects = gos });
                }
                var cfg = new WorldStateGameObjectConfig();
                goConfigField.SetValue(cfg, new WorldStateGameObjectData { GoConfig = kvList });
                stateConfigs.Add(cfg);
            }
            return WorldStateSwitcher<bool>.FromBindings(owner, stateConfigs);
        }

        private static Dictionary<string, object> RawFields(
            Dictionary<string, object>[] rawComponents, string panel, string type) =>
            (Dictionary<string, object>)rawComponents.Single(c => (string)c["panel"] == panel && (string)c["type"] == type)["fields"];

        private static GameObject TryFindPath(Func<string, GameObject> find, string path)
        {
            try { return string.IsNullOrEmpty(path) ? null : find(path); }
            catch { return null; }
        }

        private static void BindRankDialogView(
            GameObject root, string panelKey, OfficialMap11UiComponent[] comps, Dictionary<string, object>[] raw,
            Func<string, Transform> require, Func<string, GameObject> requireGo, Func<string, Button> unused)
        {
            var sd = RawFields(raw, panelKey, "StageDialog");
            var content = RawFields(raw, panelKey, "WorldDialogEntityContent");
            var touch = RawFields(raw, panelKey, "RoadblockRankStageTouchUI");
            var view = root.AddComponent<OfficialRoadblockRankDialogView>();
            view.StageName = require((string)sd["myStageName"]).GetComponent<WorldMultiLanguageText>();
            view.StageIcon = require((string)sd["myStageIcon"]).GetComponent<Image>();
            view.BgIcon = require((string)sd["myBgIcon"]).GetComponent<Image>();
            var slotDict = (Dictionary<string, object>)content["mIconSlot"];
            view.IconSlot = require((string)slotDict["mPreviewSlot"]);
            view.FuncDescText = require((string)touch["myFuncDescText"]).GetComponent<WorldMultiLanguageText>();
            view.TouchBtn = require((string)touch["myTouchBtn"]).GetComponent<Button>();
            view.TouchBtnText = require((string)touch["myBtnText"]).GetComponent<WorldMultiLanguageText>();
            view.LimitTouchBtn = require((string)touch["myLimitTouchBtn"]).GetComponent<Button>();
            view.LimitTouchBtnText = require((string)touch["myLimitTouchBtnTetx"]).GetComponent<WorldMultiLanguageText>();
            view.RankCondition = require((string)touch["RankCondition"]).GetComponent<WorldConditionItem>();
            view.LevelCondition = TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/LockGo/ConditionGo/DialogContentConditionItem1")
                ?.GetComponent<WorldConditionItem>();
            view.InactiveSections = new[]
            {
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/BonusGo"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/LockGo/BonusGo"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/UnlockGo"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/BottomContent"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/TitleGo/GradeRangeGo"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/TitleGo/LayerInfo"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/TitleGo/TitleGo/CommonBtn_LookFor"),
            }.Where(x => x != null).ToArray();
            view.ClickUi = root.GetComponent<WorldStageOperationWindowClickUi>();
            view.PopupWindow = root.GetComponent<WorldPopupWindow>();
        }

        private static void BindCombatRatingDialogView(
            GameObject root, string panelKey, OfficialMap11UiComponent[] comps, Dictionary<string, object>[] raw,
            Func<string, Transform> require, Func<string, GameObject> requireGo, Func<string, Button> unused)
        {
            var sd = RawFields(raw, panelKey, "StageDialog");
            var content = RawFields(raw, panelKey, "WorldDialogEntityContent");
            var touch = RawFields(raw, panelKey, "RoadblockCombatRatingTouchUI");
            var view = root.AddComponent<OfficialRoadblockCombatRatingDialogView>();
            view.StageName = require((string)sd["myStageName"]).GetComponent<WorldMultiLanguageText>();
            view.StageIcon = require((string)sd["myStageIcon"]).GetComponent<Image>();
            view.BgIcon = require((string)sd["myBgIcon"]).GetComponent<Image>();
            var slotDict = (Dictionary<string, object>)content["mIconSlot"];
            view.IconSlot = require((string)slotDict["mPreviewSlot"]);
            view.FuncDescText = require((string)touch["myFuncDescText"]).GetComponent<WorldMultiLanguageText>();
            view.TouchBtn = require((string)touch["myTouchBtn"]).GetComponent<Button>();
            view.TouchBtnText = require((string)touch["myBtnText"]).GetComponent<WorldMultiLanguageText>();
            view.LimitTipBtn = TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/LockGo/BtnContent/LimitTip")?.GetComponent<Button>();
            view.CombatRatingDesc = require((string)touch["mCombatRatingDesc"]).GetComponent<WorldMultiLanguageText>();
            view.RankSuppressionDesc = require((string)touch["mRankSuppressionDesc"]).GetComponent<WorldMultiLanguageText>();
            view.RankSuppressionSwitcher = BuildStateSwitcher(touch["mRankSuppressionSwitcher"], touch["references"], require);
            view.ConditionMetSwitcher = BuildStateSwitcher(touch["mConditionMetSwitcher"], touch["references"], require);
            view.InactiveSections = new[]
            {
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/BonusGo"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/LockGo/BonusGo"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/UnlockGo"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/LockGo/ConditionGo/DialogContentConditionItem1"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/TitleGo/GradeRangeGo"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/TitleGo/LayerInfo"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/TitleGo/TitleGo/CommonBtn_LookFor"),
            }.Where(x => x != null).ToArray();
            view.ClickUi = root.GetComponent<WorldStageOperationWindowClickUi>();
            view.PopupWindow = root.GetComponent<WorldPopupWindow>();
        }

        private static void BindSubmitDialogView(
            GameObject root, string panelKey, OfficialMap11UiComponent[] comps, Dictionary<string, object>[] raw,
            Func<string, Transform> require, Func<string, GameObject> requireGo, Func<string, Button> unused)
        {
            var sd = RawFields(raw, panelKey, "StageDialog");
            var content = RawFields(raw, panelKey, "WorldDialogEntityContent");
            var touch = RawFields(raw, panelKey, "RoadblockSubmitStageTouchUI");
            var view = root.AddComponent<OfficialRoadblockSubmitDialogView>();
            view.StageName = require((string)sd["myStageName"]).GetComponent<WorldMultiLanguageText>();
            view.StageIcon = require((string)sd["myStageIcon"]).GetComponent<Image>();
            view.BgIcon = require((string)sd["myBgIcon"]).GetComponent<Image>();
            var slotDict = (Dictionary<string, object>)content["mIconSlot"];
            view.IconSlot = require((string)slotDict["mPreviewSlot"]);
            view.FuncDescText = require((string)touch["myFuncDescText"]).GetComponent<WorldMultiLanguageText>();
            view.TouchBtn = require((string)touch["myTouchBtn"]).GetComponent<Button>();
            view.LimitTipBtn = TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/LockGo/BtnContent/LimitTip")?.GetComponent<Button>();
            view.CanUnlockSwitch = BuildStateSwitcher(touch["mCanUnlockSwitch"], touch["references"], require);
            view.SubmitItemSlot = require((string)touch["mSubmitItemSlot"]);
            view.InactiveSections = new[]
            {
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/TitleGo/GradeRangeGo"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/TitleGo/LayerInfo"),
                TryFindPath(requireGo, $"/{panelKey}/BgDialog3/Content/DialogContent (1)/TitleGo/TitleGo/CommonBtn_LookFor"),
            }.Where(x => x != null).ToArray();
            view.ClickUi = root.GetComponent<WorldStageOperationWindowClickUi>();
            view.PopupWindow = root.GetComponent<WorldPopupWindow>();
        }
    }
}
