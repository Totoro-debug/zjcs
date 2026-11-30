using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.Progression;

namespace Zjcs.Presentation.Inventory
{
    public sealed partial class OfficialInventoryPanelView : MonoBehaviour
    {
        private const string PanelPath = "/PlayerBagPanel";
        private const string ScrollPath = "/PlayerBagPanel/BgPanel1/Content/MiddleGo/ScrollRect ";
        private const string ItemSourcePath = "/ItemDetailDialog/BgDialog1/Content/MiddleGo/ScrollRect/Viewport/Content/ItemDetailDialogGridLayout/ItemSourceGo";
        private static readonly string[] CountSuffixes = { "", "万", "亿", "兆", "京" };
        private static readonly Color ProgressEnoughColor = new Color(0.79607844f, 0.81176472f, 0.38039216f, 1f);
        private static readonly Color ProgressLackColor = new Color(0.96862745f, 0.32156864f, 0.21568628f, 1f);
        private readonly Dictionary<string, RectTransform> nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
        private readonly Dictionary<string, OfflineInventorySort> sortOptionPaths = new Dictionary<string, OfflineInventorySort>(StringComparer.Ordinal);
        private readonly Dictionary<string, OfflineInventorySort> sortByTab = new Dictionary<string, OfflineInventorySort>(StringComparer.Ordinal);
        private readonly List<OfflineInventoryItemView> displayedItems = new List<OfflineInventoryItemView>();
        private OfficialInventoryAssetCatalog assets;
        private OfficialEquipmentCatalog rules;
        private OfflineMainlineSave save;
        private IReadOnlyList<OfficialInventoryTab> tabs;
        private OfficialInventoryTab currentTab;
        private OfflineInventorySort sort = OfflineInventorySort.Type;
        private bool reverse;
        private GameObject detailWindow;
        private Func<OfflineInventoryItemView, IReadOnlyList<int>> itemSourceTypes;
        private Func<int, long, long> maxCookingUseCount;
        private IOfflineInventoryItemIndicators indicators;

        public event Action<OfflineInventoryItemView> ItemSelected;
        public event Action<OfflineInventoryItemView, int> TreasureGachaSourceSelected;
        public event Action<int, long> CookingUseRequested;
        public event Action Closed;

        public void Initialize(OfficialInventoryAssetCatalog assetCatalog,
            OfficialEquipmentCatalog equipmentCatalog, OfflineMainlineSave playerSave,
            IOfflineInventoryItemIndicators itemIndicators = null)
        {
            assets = assetCatalog ?? throw new ArgumentNullException(nameof(assetCatalog));
            rules = equipmentCatalog ?? throw new ArgumentNullException(nameof(equipmentCatalog));
            save = playerSave ?? throw new ArgumentNullException(nameof(playerSave));
            indicators = itemIndicators;
            assets.ValidateBindings();
            ClearView();
            ConfigureCanvas();

            Dictionary<string, object> panel = assets.LoadTemplate("bag");
            Dictionary<string, object> rootData = Object(panel, "root");
            RectTransform canvasRoot = (RectTransform)transform;
            BuildNode(rootData, canvasRoot, nodes);
            tabs = assets.LoadBagTabs();
            if (tabs.Count == 0) throw new FormatException("Original inventory tabs are missing.");
            currentTab = tabs[0];
            BindTabs(rootData);
            BindSortOptions(rootData);
            foreach (RectTransform node in nodes.Values)
            {
                if (node.name.IndexOf("Close", StringComparison.OrdinalIgnoreCase) < 0) continue;
                Button closeButton = node.GetComponent<Button>();
                if (closeButton != null) closeButton.onClick.AddListener(Close);
            }
            Refresh();
        }

        public void Refresh()
        {
            if (assets == null || save == null || currentTab == null) return;
            if (!nodes.TryGetValue(ScrollPath + "/Viewport/Content", out RectTransform content))
                throw new FormatException("Original inventory scroll content is missing.");

            for (int i = content.childCount - 1; i >= 0; i--) Destroy(content.GetChild(i).gameObject);
            displayedItems.Clear();
            IReadOnlyList<OfflineInventoryItemView> items = OfflineInventoryCatalog.Query(save, rules,
                currentTab.ItemTypes, sort, reverse, DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                assets.FindRandomTreasurePieceRequirements(), indicators);
            Dictionary<string, object> rowTemplate = assets.LoadRowTemplate("bag", ScrollPath);
            if (rowTemplate == null) throw new FormatException("Original inventory row template is missing.");
            Dictionary<string, object> rowRoot = Object(rowTemplate, "root");

            foreach (OfflineInventoryItemView item in items)
            {
                var rowNodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
                RectTransform row = BuildNode(rowRoot, content, rowNodes);
                if (rowNodes.TryGetValue("/PlayerBagPanelItem/Slot", out RectTransform slot))
                    BuildItemIcon(item, slot);
                Button button = row.gameObject.GetComponent<Button>();
                if (button == null)
                {
                    Image hitTarget = row.gameObject.AddComponent<Image>();
                    hitTarget.color = new Color(1f, 1f, 1f, 0f);
                    hitTarget.raycastTarget = true;
                    button = row.gameObject.AddComponent<Button>();
                    button.targetGraphic = hitTarget;
                }
                button.onClick.AddListener(() => OpenItem(item));
                displayedItems.Add(item);
            }
        }

        public void Refresh(OfflineMainlineSave playerSave)
        {
            save = playerSave ?? throw new ArgumentNullException(nameof(playerSave));
            Refresh();
        }

        public void SetTreasureGachaSourceProvider(Func<OfflineInventoryItemView, IReadOnlyList<int>> provider)
        {
            itemSourceTypes = provider;
        }

        public void SetCookingUseHandler(Func<int, long, long> maxUseCount)
        {
            maxCookingUseCount = maxUseCount;
        }

        public bool ReopenItemDetail(int itemId)
        {
            OfflineInventoryItemView item = displayedItems.FirstOrDefault(value => value.ItemId == itemId);
            if (item == null) return false;
            ShowDetail(item);
            return true;
        }

        public void CloseItemDetail()
        {
            if (detailWindow != null) Destroy(detailWindow);
            detailWindow = null;
        }

        public void Close()
        {
            if (detailWindow != null) Destroy(detailWindow);
            detailWindow = null;
            gameObject.SetActive(false);
            Closed?.Invoke();
        }

        private void ClearView()
        {
            if (detailWindow != null) Destroy(detailWindow);
            detailWindow = null;
            nodes.Clear();
            sortOptionPaths.Clear();
            sortByTab.Clear();
            displayedItems.Clear();
            for (int i = transform.childCount - 1; i >= 0; i--) Destroy(transform.GetChild(i).gameObject);
        }

        private void ConfigureCanvas()
        {
            Canvas canvas = GetComponent<Canvas>();
            if (canvas == null) canvas = gameObject.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.pixelPerfect = true;
            CanvasScaler scaler = GetComponent<CanvasScaler>();
            if (scaler == null) scaler = gameObject.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1080f, 1920f);
            scaler.matchWidthOrHeight = 0.5f;
            if (GetComponent<GraphicRaycaster>() == null) gameObject.AddComponent<GraphicRaycaster>();
            if (GetComponent<RectTransform>() == null) gameObject.AddComponent<RectTransform>();
            RectTransform root = (RectTransform)transform;
            root.anchorMin = Vector2.zero;
            root.anchorMax = Vector2.one;
            root.offsetMin = Vector2.zero;
            root.offsetMax = Vector2.zero;
            if (EventSystem.current == null)
            {
                GameObject eventSystem = new GameObject("EventSystem", typeof(EventSystem), typeof(StandaloneInputModule));
                eventSystem.transform.SetParent(transform, false);
            }
        }

        private void BindTabs(Dictionary<string, object> panelRoot)
        {
            Dictionary<string, object> bindings = Object(Object(panelRoot, "original_bindings"), "PlayerBagPanel");
            string titlePath = Text(bindings, "TypeTitleTxt");
            ToggleGroup group = nodes.Values.Select(value => value.GetComponent<ToggleGroup>())
                .FirstOrDefault(value => value != null);
            foreach (OfficialInventoryTab tab in tabs)
            {
                if (!nodes.TryGetValue(tab.Path, out RectTransform rect)) continue;
                Toggle toggle = rect.GetComponent<Toggle>();
                if (toggle == null)
                {
                    Graphic graphic = rect.GetComponent<Graphic>();
                    if (graphic == null) graphic = rect.gameObject.AddComponent<Image>();
                    toggle = rect.gameObject.AddComponent<Toggle>();
                    toggle.targetGraphic = graphic;
                }
                toggle.group = group;
                Text label = rect.GetComponentsInChildren<Text>(true).FirstOrDefault();
                if (label != null) label.text = assets.FindText(tab.NameKey);
                toggle.onValueChanged.AddListener(isOn =>
                {
                    if (!isOn) return;
                    currentTab = tab;
                    sort = SortForTab(tab.NameKey);
                    RefreshSortOptionStates();
                    SetDetailText(nodes, titlePath, assets.FindText(tab.NameKey));
                    Refresh();
                });
            }
            SetDetailText(nodes, titlePath, assets.FindText(currentTab.NameKey));
            Toggle initial = nodes.TryGetValue(currentTab.Path, out RectTransform selected)
                ? selected.GetComponent<Toggle>() : null;
            if (initial != null) initial.isOn = true;
        }

        private void BindSortOptions(Dictionary<string, object> panelRoot)
        {
            Dictionary<string, object> bindings = Object(panelRoot, "original_bindings");
            Dictionary<string, object> playerBag = Object(bindings, "PlayerBagPanel");
            if (!(playerBag.TryGetValue("mSortToggleList", out object rawOptions) && rawOptions is List<object> options))
                return;
            foreach (object rawOption in options)
            {
                if (!(rawOption is Dictionary<string, object> option)) continue;
                string path = Text(option, "toggle");
                if (!nodes.TryGetValue(path, out RectTransform rect)) continue;
                OfflineInventorySort? selectedSort = path.EndsWith("ByType", StringComparison.Ordinal)
                    ? OfflineInventorySort.Type
                    : path.EndsWith("ByQuality", StringComparison.Ordinal)
                        ? OfflineInventorySort.Quality
                        : path.EndsWith("ByTime", StringComparison.Ordinal)
                            ? OfflineInventorySort.GetTime : (OfflineInventorySort?)null;
                if (!selectedSort.HasValue) continue;
                sortOptionPaths[path] = selectedSort.Value;
                Toggle toggle = rect.GetComponent<Toggle>();
                Button button = rect.GetComponent<Button>();
                if (button == null && toggle == null)
                {
                    Graphic graphic = rect.GetComponent<Graphic>();
                    if (graphic == null) graphic = rect.gameObject.AddComponent<Image>();
                    button = rect.gameObject.AddComponent<Button>();
                    button.targetGraphic = graphic;
                }
                OfflineInventorySort value = selectedSort.Value;
                string reversePath = path + "/Btn_Sel";
                Action select = () =>
                {
                    sort = value;
                    sortByTab[currentTab.NameKey] = value;
                    reverse = false;
                    RefreshSortOptionStates();
                    if (nodes.TryGetValue(reversePath, out RectTransform arrow)) SetSortArrow(arrow, false);
                    Refresh();
                };
                if (toggle != null) toggle.onValueChanged.AddListener(isOn => { if (isOn) select(); });
                else button.onClick.AddListener(() => select());
                if (nodes.TryGetValue(reversePath, out RectTransform reverseButtonNode))
                {
                    Button reverseButton = reverseButtonNode.GetComponent<Button>();
                    if (reverseButton != null)
                    {
                        SetSortArrow(reverseButtonNode, false);
                        reverseButton.onClick.AddListener(() =>
                        {
                            reverse = !reverse;
                            SetSortArrow(reverseButtonNode, reverse);
                            Refresh();
                        });
                    }
                }
            }
            RefreshSortOptionStates();
        }

        private OfflineInventorySort SortForTab(string tabName)
        {
            return sortByTab.TryGetValue(tabName, out OfflineInventorySort value)
                ? value : OfflineInventorySort.Type;
        }

        private void RefreshSortOptionStates()
        {
            foreach (KeyValuePair<string, OfflineInventorySort> option in sortOptionPaths)
            {
                if (!nodes.TryGetValue(option.Key, out RectTransform rect)) continue;
                Transform selected = rect.Find("Btn_Sel");
                Transform normal = rect.Find("Btn_Nor");
                if (selected != null) selected.gameObject.SetActive(option.Value == sort);
                if (normal != null) normal.gameObject.SetActive(option.Value != sort);
                Toggle toggle = rect.GetComponent<Toggle>();
                if (toggle != null) toggle.SetIsOnWithoutNotify(option.Value == sort);
            }
        }

        private void BuildItemIcon(OfflineInventoryItemView item, RectTransform parent)
        {
            string templateName = assets.FindItemIconTemplateName(item.ItemId, item.ItemType);
            Dictionary<string, object> template = assets.LoadTemplate(templateName);
            if (template == null || !template.TryGetValue("root", out object rawRoot))
                throw new FormatException("Original item icon template is missing: " + templateName);
            var iconNodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            RectTransform iconRoot = BuildNode(Object(rawRoot, "item icon root"), parent, iconNodes);
            iconRoot.anchorMin = new Vector2(0.5f, 0.5f);
            iconRoot.anchorMax = new Vector2(0.5f, 0.5f);
            iconRoot.anchoredPosition = Vector2.zero;

            Sprite itemSprite = assets.FindItemSprite(item.ItemId);
            RectTransform imageNode = iconNodes.Values.FirstOrDefault(node => node.name == "icon");
            if (imageNode != null)
            {
                Image image = imageNode.GetComponent<Image>();
                if (image != null) image.sprite = itemSprite;
            }
            RectTransform qualityNode = iconNodes.Values.FirstOrDefault(node => node.name == "QualityImg");
            if (qualityNode != null)
            {
                Image qualityImage = qualityNode.GetComponent<Image>();
                if (qualityImage != null) qualityImage.sprite = assets.FindQualityBackground(item.Quality);
            }
            RectTransform fakeIcon = iconNodes.Values.FirstOrDefault(node => node.name == "FakeIcon");
            if (fakeIcon != null)
            {
                Text label = fakeIcon.GetComponent<Text>();
                if (label != null) label.text = itemSprite == null ? OfficialItemName(item) : string.Empty;
                fakeIcon.gameObject.SetActive(itemSprite == null);
            }
            KeyValuePair<string, RectTransform> countEntry = iconNodes.FirstOrDefault(pair =>
                pair.Key.EndsWith("/BgCountText/CountText", StringComparison.Ordinal));
            RectTransform countNode = countEntry.Value;
            if (countNode != null)
            {
                SetDetailText(iconNodes, countEntry.Key, FormatCount(item.Count));
                bool showCount = item.Count > 0 && item.CanOverlap
                    && item.ItemType != 326 && item.ItemType != 334 && item.ItemType != 340 && item.ItemType != 402
                    && (item.DetailKind != OfflineInventoryDetailKind.Equipment || item.IsEquipped);
                countNode.gameObject.SetActive(showCount);
                countNode.parent.gameObject.SetActive(showCount);
            }
            ApplyMergeProgress(item, iconNodes);
            AddRedDot(item, iconNodes);
            Button iconButton = iconRoot.GetComponent<Button>();
            if (iconButton != null) iconButton.onClick.AddListener(() => OpenItem(item));
        }

        private static void ApplyMergeProgress(OfflineInventoryItemView item,
            Dictionary<string, RectTransform> iconNodes)
        {
            if (item.MergeRequiredCount <= 0 || item.ItemType != 326 && item.ItemType != 334 && item.ItemType != 340)
                return;
            RectTransform progress = iconNodes.Values.FirstOrDefault(node => node.name == "Progress");
            if (progress == null)
                throw new FormatException("Original item icon merge progress node is missing: " + item.ItemType);
            progress.gameObject.SetActive(true);
            RectTransform currentNode = iconNodes.Values.FirstOrDefault(node => node.name == "LeftTxt"
                && node.parent != null && node.parent.parent == progress);
            RectTransform requiredNode = iconNodes.Values.FirstOrDefault(node => node.name == "RightTxt"
                && node.parent != null && node.parent.parent == progress);
            TMP_Text current = currentNode == null ? null : currentNode.GetComponent<TMP_Text>();
            TMP_Text required = requiredNode == null ? null : requiredNode.GetComponent<TMP_Text>();
            if (current == null || required == null)
                throw new FormatException("Original item icon merge progress labels are missing: " + item.ItemType);
            current.text = FormatCount(item.Count);
            current.color = item.Count >= item.MergeRequiredCount ? ProgressEnoughColor : ProgressLackColor;
            required.text = FormatCount(item.MergeRequiredCount);
        }

        private void AddRedDot(OfflineInventoryItemView item, Dictionary<string, RectTransform> iconNodes)
        {
            if (item.CanUseRedDot != true) return;
            int attachmentId = item.RedDotType == 2 ? 8 : item.RedDotType == 1 ? 15 : 0;
            if (attachmentId == 0) return;
            RectTransform attachmentParent = iconNodes.Values.FirstOrDefault(node => node.name == "ItemIconAttachment");
            Dictionary<string, object> template = assets.LoadAttachmentTemplate(attachmentId);
            if (attachmentParent == null || template == null || !template.TryGetValue("root", out object rawRoot))
                throw new FormatException("Official inventory red-dot attachment is incomplete.");
            var attachmentNodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            RectTransform root = BuildNode(Object(rawRoot, "item icon attachment"), attachmentParent, attachmentNodes);
            int layer = assets.FindAttachmentLayer(attachmentId);
            root.SetSiblingIndex(Mathf.Clamp(layer, 0, attachmentParent.childCount - 1));
        }

        private void OpenItem(OfflineInventoryItemView item)
        {
            ItemSelected?.Invoke(item);
            ShowDetail(item);
        }

        private void ShowDetail(OfflineInventoryItemView item)
        {
            CloseItemDetail();
            bool isCooking = item.ItemType == 323;
            string dialogPath = isCooking ? "/CookingUseDetailDialog" : "/ItemDetailDialog";
            Dictionary<string, object> template = assets.LoadTemplate(isCooking ? "cooking_detail" : "item_detail");
            if (template == null || !template.TryGetValue("root", out object rawRoot)) return;
            detailWindow = new GameObject("InventoryItemDetail", typeof(RectTransform));
            detailWindow.transform.SetParent(transform, false);
            RectTransform root = (RectTransform)detailWindow.transform;
            root.anchorMin = Vector2.zero;
            root.anchorMax = Vector2.one;
            root.offsetMin = Vector2.zero;
            root.offsetMax = Vector2.zero;
            var detailNodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            BuildNode(Object(rawRoot, "item detail root"), root, detailNodes);
            SetDetailText(detailNodes, dialogPath + "/BgDialog1/Content/TopGo/NameGo/NameText", OfficialItemName(item));
            SetDetailText(detailNodes, dialogPath + "/BgDialog1/Content/TopGo/TypeText",
                assets.FindItemTypeText(item.ItemType));
            SetDetailText(detailNodes, dialogPath + "/BgDialog1/Content/TopGo/CountGo/CountContent/CountText",
                FormatCount(item.Count));
            SetDetailText(detailNodes, dialogPath + "/BgDialog1/Content/TopGo/CountGo/CountContent/MaxCountText", string.Empty);
            Sprite sprite = assets.FindItemSprite(item.ItemId);
            if (detailNodes.TryGetValue(dialogPath + "/BgDialog1/Content/TopGo/IconSlot/Icon", out RectTransform icon))
            {
                Image image = icon.GetComponent<Image>();
                if (image != null) image.sprite = sprite;
            }
            if (detailNodes.TryGetValue(dialogPath + "/BgDialog1/Content/TopGo/IconSlot/FakeIcon", out RectTransform fakeIcon))
            {
                SetDetailText(detailNodes, dialogPath + "/BgDialog1/Content/TopGo/IconSlot/FakeIcon",
                    sprite == null ? OfficialItemName(item) : string.Empty);
                fakeIcon.gameObject.SetActive(sprite == null);
            }
            foreach (RectTransform node in detailNodes.Values)
            {
                Button action = node.GetComponent<Button>();
                if (action == null) continue;
                bool closeAction = node.name == "ShareBtn" || node.name == "CommonBtn_11";
                action.interactable = closeAction;
                if (closeAction) action.onClick.AddListener(CloseItemDetail);
            }
            if (isCooking)
            {
                BindCookingUse(item, dialogPath, detailNodes);
            }

            if (!isCooking && detailNodes.TryGetValue(ItemSourcePath, out RectTransform sourceContainer))
                BuildTreasureGachaSourceRows(item, sourceContainer);
        }

        private void BindCookingUse(OfflineInventoryItemView item, string dialogPath,
            Dictionary<string, RectTransform> detailNodes)
        {
            string contentPath = dialogPath + "/BgDialog1/Content/BottomGo/ItemUseContent";
            if (!detailNodes.TryGetValue(contentPath, out RectTransform useContent)) return;
            long maxCount = Math.Max(0, maxCookingUseCount?.Invoke(item.ItemId, item.Count) ?? 0);
            useContent.gameObject.SetActive(maxCount > 0);
            if (maxCount <= 0) return;

            string sliderRootPath = contentPath + "/Content/SliderGo";
            if (detailNodes.TryGetValue(sliderRootPath, out RectTransform sliderRoot))
                sliderRoot.gameObject.SetActive(maxCount > 1);
            string sliderPath = sliderRootPath + "/Slider";
            Slider slider = detailNodes.TryGetValue(sliderPath, out RectTransform sliderNode)
                ? sliderNode.GetComponent<Slider>() : null;
            if (maxCount > 1 && slider == null)
                throw new FormatException("The official cooking item-use slider is missing.");
            if (slider != null)
            {
                slider.minValue = 1;
                slider.maxValue = Math.Max(1, maxCount);
                slider.wholeNumbers = true;
                slider.value = 1;
                slider.interactable = maxCount > 1;
            }

            BindCookingCountButton(detailNodes, sliderRootPath + "/ReduceButton", slider, -1, maxCount);
            BindCookingCountButton(detailNodes, sliderRootPath + "/AddButton", slider, 1, maxCount);
            string usePath = contentPath + "/ButtonsGo/CommonBtn_12";
            if (!detailNodes.TryGetValue(usePath, out RectTransform useNode))
                throw new FormatException("The original cooking item-use button is missing.");
            Button useButton = useNode.GetComponent<Button>();
            if (useButton == null) throw new FormatException("The original cooking item-use button has no Button component.");
            useButton.interactable = true;
            SetDetailText(detailNodes, usePath + "/Content/Text", assets.FindText("ui_item_use_btn_text"));
            useButton.onClick.AddListener(() =>
            {
                long count = slider == null ? 1 : Math.Max(1, Mathf.RoundToInt(slider.value));
                CookingUseRequested?.Invoke(item.ItemId, count);
            });
        }

        private static void BindCookingCountButton(Dictionary<string, RectTransform> detailNodes,
            string path, Slider slider, int change, long maxCount)
        {
            if (slider == null || !detailNodes.TryGetValue(path, out RectTransform node)) return;
            Button button = node.GetComponent<Button>();
            if (button == null) return;
            button.interactable = maxCount > 1;
            button.onClick.AddListener(() =>
            {
                float next = Mathf.Clamp(Mathf.Round(slider.value) + change, 1f, (float)maxCount);
                slider.value = next;
            });
        }

        private void BuildTreasureGachaSourceRows(OfflineInventoryItemView item, RectTransform sourceContainer)
        {
            IReadOnlyList<int> sourceTypes = itemSourceTypes?.Invoke(item);
            if (sourceTypes == null || sourceTypes.Count == 0) return;
            Dictionary<string, object> sourceTemplate = assets.LoadItemSourceTemplate();
            foreach (int sourceType in sourceTypes)
            {
                var rowNodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
                RectTransform row = BuildNode(sourceTemplate, sourceContainer, rowNodes);
                string key = sourceType == 0
                    ? "ItemSourceType.PreciousChestGacha" : "ItemSourceType.ElementChestGacha";
                if (rowNodes.TryGetValue("/ItemSourceItem/Text", out RectTransform textNode))
                {
                    TMP_Text text = textNode.GetComponent<TMP_Text>();
                    if (text != null) text.text = assets.FindItemSourceText(key);
                }

                bool bound = false;
                foreach (RectTransform node in rowNodes.Values)
                {
                    if (node.name != "On" && node.name != "Off") continue;
                    Button button = node.GetComponent<Button>();
                    if (button == null) continue;
                    int selectedSourceType = sourceType;
                    button.onClick.AddListener(() => TreasureGachaSourceSelected?.Invoke(item, selectedSourceType));
                    bound = true;
                }
                if (!bound)
                {
                    Destroy(row.gameObject);
                    throw new FormatException("Official item-source row buttons are missing.");
                }
            }
        }

        private static void SetDetailText(Dictionary<string, RectTransform> detailNodes, string path, string value)
        {
            if (!detailNodes.TryGetValue(path, out RectTransform rect)) return;
            string textValue = value ?? string.Empty;
            Text text = rect.GetComponent<Text>();
            if (text != null) text.text = textValue;
            TextMeshProUGUI tmp = rect.GetComponent<TextMeshProUGUI>();
            if (tmp != null) tmp.text = textValue;
        }

        private string OfficialItemName(OfflineInventoryItemView item)
        {
            string name = assets.FindText(item.NameKey);
            return string.IsNullOrEmpty(name) ? item.NameKey : name;
        }

        private RectTransform BuildNode(Dictionary<string, object> data, Transform parent,
            Dictionary<string, RectTransform> targetNodes)
        {
            string name = Text(data, "name");
            string path = Text(data, "path");
            GameObject instance = new GameObject(name, typeof(RectTransform));
            instance.layer = parent.gameObject.layer;
            instance.transform.SetParent(parent, false);
            RectTransform rect = (RectTransform)instance.transform;
            rect.anchorMin = Vector(data, "anchor_min", Vector2.zero);
            rect.anchorMax = Vector(data, "anchor_max", Vector2.zero);
            rect.anchoredPosition = Vector(data, "anchored_position", Vector2.zero);
            rect.sizeDelta = Vector(data, "size_delta", Vector2.zero);
            rect.pivot = Vector(data, "pivot", new Vector2(0.5f, 0.5f));
            rect.localScale = Vector3Value(data, "scale", Vector3.one);
            rect.localRotation = Quaternion.Euler(0f, 0f, Number(data, "rotation", 0f));
            instance.SetActive(Boolean(data, "active", true));
            targetNodes[path] = rect;
            if (HasScript(data, "SafeArea"))
            {
                var safeArea = instance.AddComponent<Zjcs.Official.HomeScreenUI.SafeArea>();
                List<object> padding = Array(data, "safe_area");
                safeArea.PaddingTop = Number(padding, 0, 0f);
                safeArea.PaddingBottom = Number(padding, 1, 0f);
            }

            if (data.TryGetValue("image", out object rawImage) && rawImage is Dictionary<string, object> imageData)
            {
                Image image = instance.AddComponent<Image>();
                image.color = ColorValue(imageData, Color.white);
                image.type = (Image.Type)Mathf.Clamp(Integer(imageData, "type", 0), 0, 3);
                image.preserveAspect = Boolean(imageData, "preserve_aspect", false);
                if (imageData.TryGetValue("sprite", out object rawSprite) && rawSprite is Dictionary<string, object> spriteData)
                    image.sprite = assets.FindSprite(Text(spriteData, "file"));
                image.raycastTarget = HasScript(data, "Button") || Boolean(data, "button", false);
            }
            if (data.TryGetValue("text", out object rawText) && rawText is Dictionary<string, object> textData)
            {
                if (HasScript(data, "TextMeshProUGUI"))
                {
                    TextMeshProUGUI text = instance.AddComponent<TextMeshProUGUI>();
                    text.font = Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic") ?? TMP_Settings.defaultFontAsset;
                    text.text = Text(textData, "value");
                    text.color = ColorValue(textData, Color.black);
                    text.fontSize = Mathf.Max(1f, Number(textData, "font_size", 16f));
                    text.alignment = (TextAlignmentOptions)(Integer(textData, "horizontal", 1)
                        | Integer(textData, "vertical", 512));
                    text.enableWordWrapping = Boolean(textData, "word_wrap", true);
                    text.overflowMode = (TextOverflowModes)Mathf.Clamp(Integer(textData, "overflow", 0), 0, 6);
                    List<object> margin = Array(textData, "margin");
                    if (margin.Count >= 4)
                        text.margin = new Vector4(Number(margin, 0, 0f), Number(margin, 1, 0f),
                            Number(margin, 2, 0f), Number(margin, 3, 0f));
                    text.raycastTarget = false;
                }
                else
                {
                    Text text = instance.AddComponent<Text>();
                    text.font = Resources.GetBuiltinResource<Font>("Arial.ttf");
                    text.text = Text(textData, "value");
                    text.color = ColorValue(textData, Color.black);
                    text.fontSize = Mathf.Max(1, Mathf.RoundToInt(Number(textData, "font_size", 16f)));
                    text.alignment = TextAlignment(Integer(textData, "horizontal", 1), Integer(textData, "vertical", 512));
                    text.horizontalOverflow = Boolean(textData, "word_wrap", true)
                        ? HorizontalWrapMode.Wrap : HorizontalWrapMode.Overflow;
                    text.verticalOverflow = Integer(textData, "overflow", 0) == 1
                        ? VerticalWrapMode.Overflow : VerticalWrapMode.Truncate;
                    text.supportRichText = true;
                    text.raycastTarget = false;
                }
            }

            foreach (object rawChild in Array(data, "children"))
                if (rawChild is Dictionary<string, object> child)
                    BuildNode(child, rect, targetNodes);

            if (Boolean(data, "mask", false))
            {
                Mask mask = instance.AddComponent<Mask>();
                mask.showMaskGraphic = instance.GetComponent<Graphic>() != null;
            }
            if (Boolean(data, "rectmask2d", false)) instance.AddComponent<RectMask2D>();
            if (HasScript(data, "ToggleGroup")) instance.AddComponent<ToggleGroup>();
            if (HasScript(data, "TabItem") || HasScript(data, "Toggle"))
            {
                Graphic graphic = instance.GetComponent<Graphic>();
                if (graphic == null) graphic = instance.AddComponent<Zjcs.Official.WorldUI.NoDrawingRayCast>();
                graphic.raycastTarget = true;
                Toggle toggle = instance.AddComponent<Toggle>();
                toggle.targetGraphic = graphic;
                toggle.graphic = instance.GetComponentsInChildren<Graphic>(true)
                    .FirstOrDefault(value => value.gameObject != instance);
            }
            if (HasScript(data, "Button") || Boolean(data, "button", false))
            {
                Graphic graphic = instance.GetComponent<Graphic>();
                if (graphic == null)
                {
                    Image hitTarget = instance.AddComponent<Image>();
                    hitTarget.color = Color.clear;
                    hitTarget.raycastTarget = true;
                    graphic = hitTarget;
                }
                Button button = instance.AddComponent<Button>();
                button.targetGraphic = graphic;
            }
            if (HasScript(data, "Slider"))
            {
                Slider slider = instance.AddComponent<Slider>();
                slider.targetGraphic = instance.GetComponent<Graphic>();
                if (slider.targetGraphic != null) slider.targetGraphic.raycastTarget = true;
                if (data.TryGetValue("original_bindings", out object rawBindings)
                    && rawBindings is Dictionary<string, object> bindings
                    && bindings.TryGetValue("Slider", out object rawSlider)
                    && rawSlider is Dictionary<string, object> sliderBindings)
                {
                    string fillPath = Text(sliderBindings, "mFillRect");
                    string handlePath = Text(sliderBindings, "mHandleRect");
                    if (targetNodes.TryGetValue(fillPath, out RectTransform fill)) slider.fillRect = fill;
                    if (targetNodes.TryGetValue(handlePath, out RectTransform handle)) slider.handleRect = handle;
                    slider.direction = (Slider.Direction)Mathf.Clamp(Integer(sliderBindings, "mDirection", 0), 0, 3);
                    slider.minValue = Number(sliderBindings, "mMinValue", 0f);
                    slider.maxValue = Number(sliderBindings, "mMaxValue", 1f);
                    slider.wholeNumbers = Boolean(sliderBindings, "mWholeNumbers", false);
                    slider.value = Mathf.Clamp(Number(sliderBindings, "mValue", 0f), slider.minValue, slider.maxValue);
                }
            }
            if (data.TryGetValue("grid", out object rawGrid) && rawGrid is Dictionary<string, object> gridData)
                ApplyGrid(instance, gridData);
            if (data.TryGetValue("size_fitter", out object rawFitter) && rawFitter is List<object> fitterData
                && fitterData.Count >= 2)
            {
                ContentSizeFitter fitter = instance.AddComponent<ContentSizeFitter>();
                fitter.horizontalFit = (ContentSizeFitter.FitMode)Mathf.Clamp(Integer(fitterData, 0), 0, 2);
                fitter.verticalFit = (ContentSizeFitter.FitMode)Mathf.Clamp(Integer(fitterData, 1), 0, 2);
            }
            ApplyLayoutElement(instance, data);
            ApplyLayoutGroup(instance, data);
            if (data.TryGetValue("scroll", out object rawScroll) && rawScroll is Dictionary<string, object> scrollData)
                ApplyScroll(instance, rect, path, targetNodes, scrollData);
            return rect;
        }

        private static void ApplyLayoutElement(GameObject instance, Dictionary<string, object> data)
        {
            if (!(data.TryGetValue("layout_element", out object rawElement)
                && rawElement is Dictionary<string, object> elementData)) return;
            LayoutElement element = instance.AddComponent<LayoutElement>();
            element.ignoreLayout = Boolean(elementData, "ignore", false);
            List<object> min = Array(elementData, "min");
            List<object> preferred = Array(elementData, "preferred");
            List<object> flexible = Array(elementData, "flexible");
            element.minWidth = Number(min, 0, -1f);
            element.minHeight = Number(min, 1, -1f);
            element.preferredWidth = Number(preferred, 0, -1f);
            element.preferredHeight = Number(preferred, 1, -1f);
            element.flexibleWidth = Number(flexible, 0, -1f);
            element.flexibleHeight = Number(flexible, 1, -1f);
        }

        private static void ApplyLayoutGroup(GameObject instance, Dictionary<string, object> data)
        {
            if (!(data.TryGetValue("layout", out object rawLayout)
                && rawLayout is Dictionary<string, object> layoutData)
                || !Array(data, "scripts").Any(value =>
                    Convert.ToString(value, CultureInfo.InvariantCulture).IndexOf("LayoutGroup", StringComparison.Ordinal) >= 0))
                return;
            bool horizontal = Integer(layoutData, "axis", 1) == 0;
            HorizontalOrVerticalLayoutGroup group = horizontal
                ? (HorizontalOrVerticalLayoutGroup)instance.AddComponent<HorizontalLayoutGroup>()
                : instance.AddComponent<VerticalLayoutGroup>();
            List<object> padding = Array(layoutData, "padding");
            List<object> control = Array(layoutData, "control");
            List<object> expand = Array(layoutData, "expand");
            List<object> childScale = Array(layoutData, "child_scale");
            group.padding = new RectOffset(Integer(padding, 0), Integer(padding, 1),
                Integer(padding, 2), Integer(padding, 3));
            group.spacing = Number(layoutData, "spacing", 0f);
            group.childAlignment = (TextAnchor)Mathf.Clamp(Integer(layoutData, "alignment", 0), 0, 8);
            group.childControlWidth = Boolean(control, 0, true);
            group.childControlHeight = Boolean(control, 1, true);
            group.childForceExpandWidth = Boolean(expand, 0, true);
            group.childForceExpandHeight = Boolean(expand, 1, true);
            group.childScaleWidth = Boolean(childScale, 0, false);
            group.childScaleHeight = Boolean(childScale, 1, false);
            group.reverseArrangement = Boolean(layoutData, "reverse", false);
        }

        private static void ApplyGrid(GameObject instance, Dictionary<string, object> data)
        {
            GridLayoutGroup grid = instance.AddComponent<GridLayoutGroup>();
            List<object> padding = Array(data, "padding");
            grid.padding = new RectOffset(Integer(padding, 0), Integer(padding, 1), Integer(padding, 2), Integer(padding, 3));
            grid.cellSize = Vector(data, "cell", Vector2.zero);
            grid.spacing = Vector(data, "spacing", Vector2.zero);
            grid.startCorner = (GridLayoutGroup.Corner)Mathf.Clamp(Integer(data, "corner", 0), 0, 3);
            grid.startAxis = (GridLayoutGroup.Axis)Mathf.Clamp(Integer(data, "axis", 0), 0, 1);
            grid.childAlignment = (TextAnchor)Mathf.Clamp(Integer(data, "alignment", 0), 0, 8);
            int constraint = Integer(data, "constraint", 0);
            grid.constraint = constraint == 1 ? GridLayoutGroup.Constraint.FixedColumnCount
                : constraint == 2 ? GridLayoutGroup.Constraint.FixedRowCount : GridLayoutGroup.Constraint.Flexible;
            grid.constraintCount = Mathf.Max(1, Integer(data, "count", 1));
        }

        private static void SetSortArrow(RectTransform button, bool isReverse)
        {
            RectTransform ascending = button.Find("Sort") as RectTransform;
            RectTransform descending = button.Find("Sort (1)") as RectTransform;
            if (ascending != null) ascending.gameObject.SetActive(isReverse);
            if (descending != null) descending.gameObject.SetActive(!isReverse);
        }

        private static void ApplyScroll(GameObject instance, RectTransform rect, string path,
            Dictionary<string, RectTransform> targetNodes, Dictionary<string, object> data)
        {
            ScrollRect scroll = instance.GetComponent<ScrollRect>();
            if (scroll == null) scroll = instance.AddComponent<ScrollRect>();
            scroll.horizontal = Boolean(data, "horizontal", false);
            scroll.vertical = Boolean(data, "vertical", true);
            scroll.scrollSensitivity = Number(data, "sensitivity", 1f);
            if (targetNodes.TryGetValue(path + "/Viewport", out RectTransform viewport)) scroll.viewport = viewport;
            if (targetNodes.TryGetValue(path + "/Viewport/Content", out RectTransform content)) scroll.content = content;
        }

        private static bool HasScript(Dictionary<string, object> data, string name) =>
            Array(data, "scripts").Any(value => string.Equals(Convert.ToString(value, CultureInfo.InvariantCulture), name,
                StringComparison.Ordinal));

        private static Dictionary<string, object> Object(Dictionary<string, object> data, string key) =>
            data.TryGetValue(key, out object value) && value is Dictionary<string, object> result
                ? result : throw new FormatException("Official inventory data is missing: " + key);

        private static Dictionary<string, object> Object(object value, string context) =>
            value as Dictionary<string, object> ?? throw new FormatException("Official inventory data is missing: " + context);

        private static List<object> Array(Dictionary<string, object> data, string key) =>
            data.TryGetValue(key, out object value) && value is List<object> result ? result : new List<object>();

        private static Vector2 Vector(Dictionary<string, object> data, string key, Vector2 fallback) =>
            data.TryGetValue(key, out object raw) && raw is List<object> values && values.Count >= 2
                ? new Vector2(Float(values[0]), Float(values[1])) : fallback;

        private static Vector3 Vector3Value(Dictionary<string, object> data, string key, Vector3 fallback) =>
            data.TryGetValue(key, out object raw) && raw is List<object> values && values.Count >= 3
                ? new Vector3(Float(values[0]), Float(values[1]), Float(values[2])) : fallback;

        private static Color ColorValue(Dictionary<string, object> data, Color fallback) =>
            data.TryGetValue("color", out object raw) && raw is List<object> values && values.Count >= 4
                ? new Color(Float(values[0]), Float(values[1]), Float(values[2]), Float(values[3])) : fallback;

        private static string Text(Dictionary<string, object> data, string key) =>
            data.TryGetValue(key, out object value) ? Convert.ToString(value, CultureInfo.InvariantCulture) : string.Empty;

        private static bool Boolean(Dictionary<string, object> data, string key, bool fallback) =>
            data.TryGetValue(key, out object value) && value != null ? Convert.ToBoolean(value, CultureInfo.InvariantCulture) : fallback;

        private static int Integer(Dictionary<string, object> data, string key, int fallback) =>
            data.TryGetValue(key, out object value) && value != null ? Convert.ToInt32(value, CultureInfo.InvariantCulture) : fallback;

        private static int Integer(List<object> values, int index) =>
            values != null && index < values.Count ? Convert.ToInt32(values[index], CultureInfo.InvariantCulture) : 0;

        private static bool Boolean(List<object> values, int index, bool fallback) =>
            values != null && index < values.Count
                ? Convert.ToBoolean(values[index], CultureInfo.InvariantCulture) : fallback;

        private static float Number(Dictionary<string, object> data, string key, float fallback) =>
            data.TryGetValue(key, out object value) && value != null ? Convert.ToSingle(value, CultureInfo.InvariantCulture) : fallback;

        private static float Number(List<object> values, int index, float fallback) =>
            values != null && index < values.Count
                ? Convert.ToSingle(values[index], CultureInfo.InvariantCulture) : fallback;

        private static float Float(object value) => Convert.ToSingle(value, CultureInfo.InvariantCulture);

        private static TextAnchor TextAlignment(int horizontal, int vertical)
        {
            bool left = (horizontal & 1) != 0;
            bool right = (horizontal & 4) != 0;
            if (left && right) left = right = false;
            bool top = (vertical & 256) != 0;
            bool bottom = (vertical & 1024) != 0;
            if (top && bottom) top = bottom = false;
            if (top) return left ? TextAnchor.UpperLeft : right ? TextAnchor.UpperRight : TextAnchor.UpperCenter;
            if (bottom) return left ? TextAnchor.LowerLeft : right ? TextAnchor.LowerRight : TextAnchor.LowerCenter;
            return left ? TextAnchor.MiddleLeft : right ? TextAnchor.MiddleRight : TextAnchor.MiddleCenter;
        }

        private static string FormatCount(long count)
        {
            double value = count;
            int symbolIndex = 0;
            while (value >= 10000d && symbolIndex < CountSuffixes.Length - 1)
            {
                value /= 10000d;
                symbolIndex++;
            }

            string number = value.ToString(CultureInfo.InvariantCulture);
            int decimalPoint = number.IndexOf('.');
            if (decimalPoint >= 0)
                number = decimalPoint >= 3
                    ? number.Substring(0, decimalPoint)
                    : number.Substring(0, Math.Min(4, number.Length));
            return double.Parse(number, CultureInfo.InvariantCulture).ToString(CultureInfo.InvariantCulture)
                + CountSuffixes[symbolIndex];
        }
    }
}
