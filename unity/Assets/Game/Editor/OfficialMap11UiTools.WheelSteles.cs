using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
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
        private const string Map11WheelSteleSourcePath = "Assets/Official/World/Map/11/UI/Mechanisms/map11-wheel-stele-ui.json";
        private const string Map11WheelSteleCatalogPath = "Assets/Game/Resources/Map11/Native/wheel-stele-display-catalog.asset";

        [MenuItem("Zjcs/World/Map11/Import Official Map 11 Wheel and Stele UI")]
        public static void ImportMap11WheelSteles()
        {
            AssetDatabase.Refresh();
            string raw = File.ReadAllText(Map11WheelSteleSourcePath);
            var data = JsonUtility.FromJson<OfficialMap11UiData>(raw);
            if (data == null || string.IsNullOrEmpty(data.manifest) || data.mapClassId != 11
                || data.panels == null || data.panels.Length == 0
                || data.components == null || data.sprites == null)
                throw new InvalidDataException("Pinned official Map 11 wheel/stele UI payload is incomplete.");

            var document = (Dictionary<string, object>)OfficialEquipmentJson.Parse(raw, true);
            var rawComponents = ((List<object>)document["components"]).Cast<Dictionary<string, object>>().ToArray();
            var sprites = ImportSprites(data.sprites);
            var btnController = AssetDatabase.LoadAssetAtPath<AnimatorController>(
                "Assets/Game/Resources/World/Mainline/HandIn/Btn_Base_Click.controller");
            if (btnController == null)
                throw new InvalidDataException("Missing shared Btn_Base_Click.controller.");

            Directory.CreateDirectory(Map11GateUiDestination);
            Directory.CreateDirectory(Path.GetDirectoryName(Map11WheelSteleCatalogPath));

            var filteredSupportData = new OfficialMap11UiData
            {
                manifest = data.manifest,
                mapClassId = data.mapClassId,
                panels = data.panels,
                components = data.components.Where(c => !(c.panel == "WheelGachaPanel" && c.type == "ItemIcon")).ToArray(),
                sprites = data.sprites,
                texts = data.texts,
            };

            var savedPrefabs = new Dictionary<string, GameObject>(StringComparer.Ordinal);
            var iconPrefabs = new Dictionary<int, GameObject>();
            var host = new GameObject("Map11WheelSteleUiRestoration", typeof(RectTransform));
            try
            {
                foreach (var panel in data.panels)
                {
                    var renderer = new OfficialBattleHudRenderer(OfficialBattleHudCatalog.LoadDefault(),
                        uri => sprites.TryGetValue(uri, out Sprite sprite) ? sprite : null);
                    GameObject root = renderer.CreateSubtree(panel.BuildRoot(), host.transform);

                    GameObject RequireGo(string path) => renderer.Find(path)
                        ?? throw new InvalidDataException($"Missing Map 11 wheel/stele UI node '{path}' in panel '{panel.key}'.");
                    Transform Require(string path) => RequireGo(path).transform;
                    T Comp<T>(string path) where T : Component => RequireGo(path).GetComponent<T>()
                        ?? throw new InvalidDataException($"Missing component {typeof(T).Name} at '{path}' in '{panel.key}'.");

                    foreach (var node in panel.nodes.Where(n => n.scripts != null && n.scripts.Contains("NoDrawingRayCast")))
                    {
                        GameObject target = RequireGo(node.path);
                        var placeholder = target.GetComponent<Graphic>();
                        if (placeholder != null) UnityEngine.Object.DestroyImmediate(placeholder);
                        var ndr = target.AddComponent<Zjcs.Official.UI.NoDrawingRayCast>();
                        var btn = target.GetComponent<Button>();
                        if (btn != null) btn.targetGraphic = ndr;
                    }

                    BindSupportPrefab(root, panel.key, filteredSupportData, Require, sprites);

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
                    }

                    foreach (var node in panel.nodes)
                    {
                        var go = RequireGo(node.path);
                        if (go.GetComponent<Button>() != null && go.GetComponent<Animator>() == null)
                        {
                            var anim = go.AddComponent<Animator>();
                            anim.runtimeAnimatorController = btnController;
                        }
                    }

                    if (panel.key == "WheelGachaPanel")
                        BindWheelGachaView(root, rawComponents, Require, RequireGo);
                    else if (panel.key == "OptionStoryDialog")
                        BindOptionStoryView(root, rawComponents, Require, RequireGo);

                    foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
                    {
                        if (GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject) != 0)
                            throw new InvalidDataException($"Restored Map 11 wheel/stele prefab '{panel.key}' has a missing script on '{t.name}'.");
                    }
                    foreach (MonoBehaviour mb in root.GetComponentsInChildren<MonoBehaviour>(true))
                    {
                        if (mb != null && mb.GetType().Assembly.GetName().Name == "Assembly-CSharp")
                            throw new InvalidDataException($"Dummy Assembly-CSharp script remains in '{panel.key}': {mb.GetType().FullName}");
                    }

                    string prefabPath = Map11GateUiDestination + "/" + panel.key + ".prefab";
                    var savedPrefab = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                    if (savedPrefab == null)
                        throw new InvalidOperationException("Failed to save Map 11 wheel/stele prefab: " + prefabPath);

                    savedPrefabs[panel.key] = savedPrefab;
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

            // Build & save OfficialMap11WheelSteleCatalog asset.
            var catalog = AssetDatabase.LoadAssetAtPath<OfficialMap11WheelSteleCatalog>(Map11WheelSteleCatalogPath);
            if (catalog == null)
            {
                catalog = ScriptableObject.CreateInstance<OfficialMap11WheelSteleCatalog>();
                AssetDatabase.CreateAsset(catalog, Map11WheelSteleCatalogPath);
            }
            catalog.manifest = data.manifest;
            catalog.wheelGachaPanelPrefab = savedPrefabs["WheelGachaPanel"];
            catalog.stageEndTipPrefab = savedPrefabs["StageEndTipUI"];
            catalog.optionStoryDialogPrefab = savedPrefabs["OptionStoryDialog"];
            catalog.optionStoryAwardPreviewPrefab = savedPrefabs["OptionStoryAwardHorizontalPreview"];
            catalog.optionStoryItemPrefab = savedPrefabs["OptionStoryDialogItem"];
            catalog.optionStoryHighlightItemPrefab = savedPrefabs["OptionStoryDialogHightLightItem"];
            catalog.optionStoryRecordItemPrefab = savedPrefabs["OptionStoryDialogRecordItem"];
            catalog.optionStoryRecordNormalItemPrefab = savedPrefabs["OptionStoryDialogRecordNormalItem"];
            catalog.dialogIcons = iconPrefabs.OrderBy(kv => kv.Key)
                .Select(kv => new OfficialMap11WheelSteleCatalog.IconEntry { entityClassId = kv.Key, dialogIcon = kv.Value })
                .ToArray();

            var spriteByFile = new Dictionary<string, Sprite>(StringComparer.OrdinalIgnoreCase);
            foreach (var rec in data.sprites)
            {
                if (sprites.TryGetValue(rec.uri, out Sprite sp))
                    spriteByFile[rec.file] = sp;
            }

            catalog.itemSprites = ((List<object>)document["itemSprites"]).Cast<Dictionary<string, object>>()
                .Select(e => new OfficialMap11WheelSteleCatalog.ItemSpriteEntry
                {
                    itemId = Convert.ToInt32(e["itemId"]),
                    sprite = spriteByFile[(string)e["file"]],
                }).ToArray();

            catalog.qualitySprites = ((List<object>)document["qualitySprites"]).Cast<string>()
                .Select(f => spriteByFile[f]).ToArray();

            catalog.steleSprites = ((List<object>)document["steleSprites"]).Cast<Dictionary<string, object>>()
                .Select(e => new OfficialMap11WheelSteleCatalog.SteleSpriteEntry
                {
                    imagePath = (string)e["imagePath"],
                    sprite = spriteByFile[(string)e["file"]],
                }).ToArray();

            catalog.wheels = ((List<object>)document["wheels"]).Cast<Dictionary<string, object>>()
                .Select(w => new OfficialMap11WheelSteleCatalog.WheelConfig
                {
                    placementId = Convert.ToInt32(w["placementId"]),
                    wheelId = Convert.ToInt32(w["wheelId"]),
                    firstRewardIndexs = ((List<object>)w["firstRewardIndexs"]).Select(Convert.ToInt32).ToArray(),
                    consumeItemId = Convert.ToInt32(w["consumeItemId"]),
                    consumeCount = Convert.ToInt32(w["consumeCount"]),
                    slots = ((List<object>)w["slots"]).Cast<Dictionary<string, object>>()
                        .Select(s => new OfficialMap11WheelSteleCatalog.WheelSlot
                        {
                            index = Convert.ToInt32(s["index"]),
                            rewardRuleId = Convert.ToInt32(s["rewardRuleId"]),
                            itemId = Convert.ToInt32(s["itemId"]),
                            count = Convert.ToInt32(s["count"]),
                            quality = Convert.ToInt32(s["quality"]),
                            weight = Convert.ToInt32(s["weight"]),
                        }).ToArray(),
                }).ToArray();

            catalog.storyNodes = ((List<object>)document["storyNodes"]).Cast<Dictionary<string, object>>()
                .Select(n =>
                {
                    string imgFile = n["imageSprite"] as string;
                    return new OfficialMap11WheelSteleCatalog.StoryNode
                    {
                        id = Convert.ToInt32(n["id"]),
                        nodeType = Convert.ToInt32(n["nodeType"]),
                        nodeParam = Convert.ToInt32(n["nodeParam"]),
                        imagePath = (string)n["imagePath"],
                        imageSprite = !string.IsNullOrEmpty(imgFile) && spriteByFile.TryGetValue(imgFile, out Sprite sp) ? sp : null,
                        titleKey = (string)n["titleKey"],
                        contentKey = (string)n["contentKey"],
                        optionTitleKey = (string)n["optionTitleKey"],
                        options = ((List<object>)n["options"]).Cast<Dictionary<string, object>>()
                            .Select(o => new OfficialMap11WheelSteleCatalog.StoryOption
                            {
                                optionId = Convert.ToInt32(o["optionId"]),
                                storyName = (string)o["storyName"],
                                textKey = (string)o["textKey"],
                                resultType = Convert.ToInt32(o["resultType"]),
                                param = Convert.ToInt32(o["param"]),
                            }).ToArray(),
                    };
                }).ToArray();

            catalog.steles = ((List<object>)document["steles"]).Cast<Dictionary<string, object>>()
                .Select(st => new OfficialMap11WheelSteleCatalog.SteleConfig
                {
                    placementId = Convert.ToInt32(st["placementId"]),
                    entityClassId = Convert.ToInt32(st["entityClassId"]),
                    storyKey = Convert.ToInt32(st["storyKey"]),
                    rewards = ((List<object>)st["rewards"]).Cast<Dictionary<string, object>>()
                        .Select(r => new OfficialMap11WheelSteleCatalog.SteleReward
                        {
                            rewardRuleId = Convert.ToInt32(r["rewardRuleId"]),
                            itemId = Convert.ToInt32(r["itemId"]),
                            baseCount = Convert.ToSingle(r["baseCount"]),
                            subRankCountId = Convert.ToInt32(r["subRankCountId"]),
                            quality = Convert.ToInt32(r["quality"]),
                        }).ToArray(),
                }).ToArray();

            catalog.subRankScales = ((List<object>)document["subRankScales"]).Select(Convert.ToSingle).ToArray();
            catalog.texts = data.texts.Select(t => new OfficialMap11WheelSteleCatalog.TextEntry { key = t.key, value = t.value }).ToArray();

            EditorUtility.SetDirty(catalog);
            AssetDatabase.SaveAssets();
            Debug.Log($"Imported Map 11 wheel/stele UI: {savedPrefabs.Count} prefabs, {catalog.wheels.Length} wheels, {catalog.storyNodes.Length} story nodes, {catalog.steles.Length} steles.");
        }

        private static void BindWheelGachaView(
            GameObject root, Dictionary<string, object>[] raw, Func<string, Transform> require, Func<string, GameObject> requireGo)
        {
            var wp = RawFields(raw, "WheelGachaPanel", "WheelGachaPanel");
            var sw = RawFields(raw, "WheelGachaPanel", "SpinWheel");
            var cost = RawFields(raw, "WheelGachaPanel", "PlayerCostMoneyContent");

            var view = root.AddComponent<OfficialWheelGachaDialogView>();
            view.returnBtn = require((string)wp["mReturnBtn"]).GetComponent<Button>();
            view.tipTextGo = requireGo((string)wp["mTipTextGo"]);
            view.tipText = view.tipTextGo.GetComponent<TMP_Text>();

            view.centerGear = require((string)sw["mCenterBg"]);
            view.centerIconNull = requireGo((string)sw["mCenterIconNull"]);
            string centerItemPath = (string)sw["mCenterItem"];
            view.centerIcon = require(centerItemPath + "/Content/mask/icon").GetComponent<Image>();
            view.centerEffectGo = TryFindPath(requireGo, (string)sw["mCenterEffectGo"]);

            var colors = ((List<object>)sw["mSelectedQualityColors"]).Cast<Dictionary<string, object>>()
                .Select(c => new Color(
                    Convert.ToSingle(c["r"]),
                    Convert.ToSingle(c["g"]),
                    Convert.ToSingle(c["b"]),
                    Convert.ToSingle(c["a"])))
                .ToArray();
            view.selectedQualityColors = colors;

            var slotPaths = ((List<object>)sw["mItemIconLotteries"]).Cast<string>().ToArray();
            var slotBindings = new OfficialWheelGachaDialogView.SlotBinding[slotPaths.Length];
            for (int i = 0; i < slotPaths.Length; i++)
            {
                string sp = slotPaths[i];
                slotBindings[i] = new OfficialWheelGachaDialogView.SlotBinding
                {
                    root = requireGo(sp),
                    qualityBg = require(sp + "/Content/QualityImg").GetComponent<Image>(),
                    icon = require(sp + "/Content/mask/icon").GetComponent<Image>(),
                    fakeIcon = TryFindPath(requireGo, sp + "/Content/mask/FakeIcon"),
                    countBgGo = TryFindPath(requireGo, sp + "/Content/BgCountText"),
                    countText = TryFindPath(requireGo, sp + "/Content/BgCountText/CountText")?.GetComponent<TMP_Text>(),
                    nullPrizeMask = TryFindPath(requireGo, sp + "/Content/NullMask"),
                    selectImg = TryFindPath(requireGo, sp + "/Content/SelectImg"),
                    selectLightWhite = TryFindPath(requireGo, sp + "/Content/SelectImg/Light_White")?.GetComponent<Image>(),
                    selectLightMulti = TryFindPath(requireGo, sp + "/Content/SelectImg/Light_Multicolour"),
                    bottomTextGo = TryFindPath(requireGo, sp + "/Content/BottomText"),
                    slotButton = requireGo(sp).GetComponent<Button>(),
                };
            }
            view.slots = slotBindings;

            string gachaBtnPath = (string)cost["Btn"];
            view.gachaBtnGo = requireGo(gachaBtnPath);
            view.gachaBtn = view.gachaBtnGo.GetComponent<Button>();
            view.gachaBtnLabel = require(gachaBtnPath + "/Content/Layout/Text").GetComponent<TMP_Text>();
            view.moneyContent = requireGo((string)cost["MoneyContent"]);
            view.costItemIcon = require((string)cost["CostItemIcon"]).GetComponent<Image>();
            view.costText = require((string)cost["CostText"]).GetComponent<TMP_Text>();
            view.levelUpMark = TryFindPath(requireGo, gachaBtnPath + "/Content/LevelUpMark");
            view.redDot = TryFindPath(requireGo, gachaBtnPath + "/Content/RedDot");
            view.newMark = TryFindPath(requireGo, gachaBtnPath + "/Content/NewMark");
            view.rotateTipGo = TryFindPath(requireGo, "/WheelGachaPanel/Content/SpinWheel /Arrow/Rotate");

            const string togglePath = "/WheelGachaPanel/Content/SpinWheel /SkipAnimGo/Option1";
            GameObject toggleGo = requireGo(togglePath);
            view.skipToggle = toggleGo.GetComponent<Toggle>() ?? toggleGo.AddComponent<Toggle>();
            view.skipUnselectImg = TryFindPath(requireGo, togglePath + "/PinGo/ImgUnselect");
            view.skipSelectedImg = TryFindPath(requireGo, togglePath + "/PinGo/ImgSelected");
        }

        private static void BindOptionStoryView(
            GameObject root, Dictionary<string, object>[] raw, Func<string, Transform> require, Func<string, GameObject> requireGo)
        {
            var osd = RawFields(raw, "OptionStoryDialog", "OptionStoryDialog");
            var pt = RawFields(raw, "OptionStoryDialog", "PanelTitle");
            var slot = RawFields(raw, "OptionStoryDialog", "OptionSlot");

            var view = root.AddComponent<OfficialOptionStoryDialogView>();
            view.titleText = require((string)pt["TitleTxt"]).GetComponent<TMP_Text>();
            view.storyImage = require((string)osd["mStoryImage"]).GetComponent<Image>();
            view.contentText = require((string)osd["mContent"]).GetComponent<TMP_Text>();
            view.optionTitleText = require((string)slot["mOptionSlotTitle"]).GetComponent<TMP_Text>();
            view.optionSlotContent = require((string)slot["mSlot"]);
            view.resultContent = require((string)osd["mAwardPrviewParent"]);
            view.downArrowGo = TryFindPath(requireGo, "/OptionStoryDialog/Content/MiddleGo/DownArrow");
            view.closeBtn = require((string)osd["mCloseBtn"]).GetComponent<Button>();
        }
    }
}
