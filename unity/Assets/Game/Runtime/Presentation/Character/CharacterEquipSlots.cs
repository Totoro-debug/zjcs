using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.Progression;

namespace Zjcs.Presentation.Character
{
    /// <summary>
    /// Original five character equipment slots (<c>CharacterPanelEquipItem</c>): equipped item icon,
    /// secondary-weapon unlock state and the <c>CharacterPanelEquipListPanel</c> candidate list.
    /// </summary>
    public sealed class CharacterEquipSlots : MonoBehaviour
    {
        private static readonly (int Position, string Node)[] Slots =
        {
            (10, "WeaponEquipItem"), (14, "SecondWeaponEquipItem"), (11, "HelmetEquipItem"),
            (12, "ClothesEquipItem"), (13, "BootEquipItem")
        };

        [Serializable] private sealed class EmptyEquipmentIconBinding
        {
            public string Manifest, Empty;
        }

        private GameObject emptyIconPrefab;
        private Zjcs.Offline.EquipmentUI.IOfflineCharacterEquipmentWindows nativeWindows;
        public void BindNativeWindows(Zjcs.Offline.EquipmentUI.IOfflineCharacterEquipmentWindows windows)
        {
            nativeWindows = windows ?? throw new ArgumentNullException(nameof(windows));
            if (slotRoot) Refresh(slotRoot);
        }
        private OfficialCharacterAssetCatalog assets;
        private OfflineCharacterProgressionService progression;
        private OfficialEquipmentCatalog equipment;
        private OfflineEquipmentPropSource propSource;
        private CharacterPanelNodeFactory factory;
        private Dictionary<string, object> itemTemplate;
        private Dictionary<string, object> rowTemplate;
        private Dictionary<string, object> listTemplate;
        private Dictionary<string, object> compareTemplate;
        private Dictionary<string, object> detailTemplate;
        private Dictionary<string, object> propRowTemplate;
        private Dictionary<string, object> promoteTemplate;
        private Dictionary<string, object> gemForgeTemplate;
        private Dictionary<string, object> gemForgeNormalTemplate;
        private Dictionary<string, object> gemForgeConfirmTemplate;
        private Dictionary<string, object> gemForgeResultTemplate;
        private GameObject listDialog;
        private GameObject compareDialog;
        private GameObject detailDialog;
        private GameObject promoteDialog;
        private GameObject gemDialog;
        private GameObject inheritDialog;
        private GameObject purifyDialog;
        private long purifyInstanceId;
        private GameObject termInheritDialog;
        private long termSourceId;
        private long termTargetId;
        private readonly HashSet<int> termInheritKeep = new HashSet<int>();
        private Text termInheritCostText;
        private GameObject pieceDialog;
        private RectTransform pieceContent;
        private readonly HashSet<int> purifyKeep = new HashSet<int>();
        private Text purifyCostText;
        private long gemInstanceId;
        private int promotePosition;
        private Transform slotRoot;
        private Text statusText;
        private long pendingDecomposeId;
        private long compareInstanceId;
        private readonly Dictionary<string, RectTransform> listNodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
        private readonly Dictionary<string, Button> listButtons = new Dictionary<string, Button>(StringComparer.Ordinal);
        private RectTransform listContent;
        private GameObject emptyTip;
        private readonly List<GameObject> rows = new List<GameObject>();
        private int selectedPosition;

        public event Action Changed;
        public string LastMessage { get; private set; } = string.Empty;

        public bool IsOpen => listDialog != null || nativeWindows != null && nativeWindows.HasWindows;
        internal bool HasStoryPopup => listDialog || compareDialog || detailDialog || promoteDialog
            || gemDialog || inheritDialog || purifyDialog || termInheritDialog || pieceDialog
            || nativeWindows != null && nativeWindows.HasWindows;

        public void Initialize(OfficialCharacterAssetCatalog assetCatalog,
            OfflineCharacterProgressionService characterProgression, OfficialEquipmentCatalog equipmentCatalog)
        {
            nativeWindows = null;
            assets = assetCatalog ?? throw new ArgumentNullException(nameof(assetCatalog));
            progression = characterProgression ?? throw new ArgumentNullException(nameof(characterProgression));
            equipment = equipmentCatalog;
            propSource = equipment == null ? null : new OfflineEquipmentPropSource(equipment,
                progression.Catalog.RankOfSubRank);
            factory = new CharacterPanelNodeFactory(assets);
            var emptyBinding = Resources.Load<TextAsset>("Character/initial-equipment-icons");
            var empty = emptyBinding ? JsonUtility.FromJson<EmptyEquipmentIconBinding>(emptyBinding.text) : null;
            if (empty == null || string.IsNullOrEmpty(empty.Manifest) || string.IsNullOrEmpty(empty.Empty))
                throw new InvalidOperationException("The original empty equipment icon binding is unavailable.");
            emptyIconPrefab = Resources.Load<GameObject>(empty.Empty);
            if (!emptyIconPrefab || !emptyIconPrefab.GetComponent<Zjcs.Official.ProfessionUI.ItemIcon>())
                throw new InvalidOperationException("The original native empty equipment icon is unavailable.");
            Dictionary<string, object> panels = CharacterModelPackage.AsObject(
                OfficialEquipmentJson.Parse(assets.CharacterPanels.text), "panels");
            Dictionary<string, object> screens = CharacterModelPackage.AsObject(panels["screens"], "screens");
            itemTemplate = CharacterModelPackage.AsObject(screens["item"], "item");
            rowTemplate = CharacterModelPackage.AsObject(screens["equip_row"], "equip_row");
            listTemplate = CharacterModelPackage.AsObject(screens["equipment"], "equipment");
            compareTemplate = CharacterModelPackage.AsObject(screens["equip_compare"], "equip_compare");
            detailTemplate = CharacterModelPackage.AsObject(screens["equip_detail"], "equip_detail");
            propRowTemplate = CharacterModelPackage.AsObject(screens["character_prop_row"], "character_prop_row");
            promoteTemplate = CharacterModelPackage.AsObject(screens["equip_promote"], "equip_promote");
            TextAsset gemForgeUi = Resources.Load<TextAsset>("Equipment/gem-forge-ui");
            if (gemForgeUi != null)
            {
                Dictionary<string, object> forgeRoot = CharacterModelPackage.AsObject(
                    OfficialEquipmentJson.Parse(gemForgeUi.text), "gem forge UI");
                Dictionary<string, object> forgePanels = CharacterModelPackage.AsObject(forgeRoot["panels"], "gem forge panels");
                gemForgeTemplate = CharacterModelPackage.AsObject(forgePanels["mechanical"], "mechanical furnace");
                gemForgeNormalTemplate = CharacterModelPackage.AsObject(forgePanels["normal"], "normal gem merge panel");
                gemForgeConfirmTemplate = CharacterModelPackage.AsObject(forgePanels["gem_confirm"], "gem merge confirmation");
                gemForgeResultTemplate = CharacterModelPackage.AsObject(forgePanels["gem_result"], "gem merge result");
            }
            var statusObject = new GameObject("EquipSlotsStatus", typeof(RectTransform), typeof(Text));
            statusObject.transform.SetParent(transform, false);
            RectTransform statusRect = (RectTransform)statusObject.transform;
            statusRect.anchorMin = new Vector2(0.5f, 0f);
            statusRect.anchorMax = new Vector2(0.5f, 0f);
            statusRect.pivot = new Vector2(0.5f, 0f);
            statusRect.sizeDelta = new Vector2(900f, 40f);
            statusRect.anchoredPosition = new Vector2(0f, 8f);
            statusText = statusObject.GetComponent<Text>();
            statusText.font = CharacterPanelNodeFactory.UiFont;
            statusText.fontSize = 20;
            statusText.alignment = TextAnchor.MiddleCenter;
            statusText.color = new Color(1f, 0.85f, 0.5f);
            statusText.raycastTarget = false;
        }

        public void Refresh(Transform characterRoot)
        {
            if (characterRoot == null) return;
            slotRoot = characterRoot;
            foreach ((int position, string nodeName) in Slots)
            {
                Transform slot = FindDeep(characterRoot, nodeName);
                if (slot == null) continue;
                RectTransform mount = FindDeep(slot, "Slot") as RectTransform;
                if (mount == null) continue;
                for (int i = mount.childCount - 1; i >= 0; i--)
                {
                    var previous = mount.GetChild(i).gameObject;
                    previous.SetActive(false);
                    Destroy(previous);
                }
                OfflineEquippedSlot equipped = progression.Player.Equipment.Equipped
                    .FirstOrDefault(value => value.Position == position);
                OfflineEquipmentInstance instance = equipped == null ? null
                    : progression.Player.Equipment.Instances
                        .FirstOrDefault(value => value.InstanceId == equipped.InstanceId);
                if (instance != null)
                {
                    GameObject icon = BuildItemIcon(instance, mount);
                    if (icon != null) icon.transform.SetParent(mount, false);
                }
                else
                {
                    // CharacterPanelEquipItem.Refresh -> ItemIconManager.GetIcon(null):
                    // keep the native empty icon, including its disabled Button and
                    // raycastable quality image, so input reaches the slot's Button.
                    var icon = Instantiate(emptyIconPrefab, mount, false);
                    icon.GetComponent<Zjcs.Official.ProfessionUI.ItemIcon>()
                        .Init((Zjcs.Official.ProfessionUI.IProfessionItemData)null);
                }
                GameObject locked = FindDeep(slot, "Lock")?.gameObject;
                if (locked != null) locked.SetActive(!IsUnlocked(position));
                Button button = slot.GetComponentInChildren<Button>(true);
                if (button != null)
                {
                    button.onClick.RemoveAllListeners();
                    int captured = position;
                    long capturedInstance = instance == null ? 0 : instance.InstanceId;
                    button.onClick.AddListener(() =>
                    {
                        if (capturedInstance != 0) OpenDetail(characterRoot, capturedInstance);
                        else OpenList(characterRoot, captured);
                    });
                }
            }
        }

        private bool IsUnlocked(int position)
        {
            if (position != 14) return true;
            int profession = progression.Player.Wardrobe.Profession;
            List<Dictionary<string, object>> rows = progression.Catalog.Rows("profession_base")
                .Where(row => Integer(row, "Profession") == profession).ToList();
            int rank = rows.Count == 0 ? 1 : rows.Max(row => Integer(row, "Rank"));
            return rank > 1;
        }

        private GameObject BuildItemIcon(OfflineEquipmentInstance instance, Transform parent)
        {
            if (nativeWindows != null) return nativeWindows.CreateEquippedIcon(instance, parent);
            OfficialCharacterPanelNode node = CharacterPanelNodeFactory.ReadRoot(itemTemplate);
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            RectTransform root = factory.Build(node, parent, nodes, buttons);
            Dictionary<string, object> item = progression.Catalog.FindItem(instance.ItemId);
            int quality = item == null ? 0 : Integer(item, "Quality");
            foreach (RectTransform rect in nodes.Values)
            {
                if (rect.name == "QualityImg")
                {
                    Image image = rect.GetComponent<Image>();
                    if (image != null) image.sprite = QualityBackground(quality);
                }
                if (rect.name == "LevelLimit")
                {
                    Text text = rect.GetComponentInChildren<Text>(true);
                    if (text != null) text.text = instance.ItemLevel.ToString(CultureInfo.InvariantCulture);
                }
            }
            SetIcon(nodes, instance.ItemId, item);
            RectTransform bottom = nodes.Values.FirstOrDefault(value => value.name == "BottomText");
            if (bottom != null)
            {
                Text text = bottom.GetComponent<Text>();
                if (text != null)
                {
                    text.gameObject.SetActive(instance.BlessLevel > 0);
                    text.text = instance.BlessLevel > 0
                        ? "祝福+" + instance.BlessLevel.ToString(CultureInfo.InvariantCulture)
                        : string.Empty;
                }
            }
            string marker = SlotMarker(instance);
            if (!string.IsNullOrEmpty(marker))
            {
                var badge = new GameObject("SlotMarker", typeof(RectTransform), typeof(Text));
                badge.transform.SetParent(root, false);
                RectTransform badgeRect = (RectTransform)badge.transform;
                badgeRect.anchorMin = new Vector2(0f, 1f);
                badgeRect.anchorMax = new Vector2(0f, 1f);
                badgeRect.pivot = new Vector2(0f, 1f);
                badgeRect.sizeDelta = new Vector2(120f, 24f);
                badgeRect.anchoredPosition = new Vector2(4f, -2f);
                Text badgeText = badge.GetComponent<Text>();
                badgeText.font = CharacterPanelNodeFactory.UiFont;
                badgeText.fontSize = 14;
                badgeText.color = new Color(1f, 0.85f, 0.4f);
                badgeText.text = marker;
                badgeText.raycastTarget = false;
            }
            DisableInteraction(root.gameObject);
            return root.gameObject;
        }

        private void SetIcon(Dictionary<string, RectTransform> nodes, int itemId, Dictionary<string, object> item)
        {
            RectTransform iconRect = nodes.Values.FirstOrDefault(value => value.name == "icon");
            string uri = progression.Catalog.ItemIconUri(itemId);
            Sprite sprite = string.IsNullOrEmpty(uri) ? null : assets.FindSprite(uri);
            if (iconRect != null)
            {
                Image image = iconRect.GetComponent<Image>();
                if (image != null)
                {
                    image.sprite = sprite;
                    image.enabled = sprite != null;
                }
            }
            RectTransform fake = nodes.Values.FirstOrDefault(value => value.name == "FakeIcon");
            if (fake != null)
            {
                Text text = fake.GetComponent<Text>();
                if (text != null)
                {
                    text.gameObject.SetActive(sprite == null);
                    text.text = sprite == null && item != null
                        ? MissingIconText(Convert.ToString(item["Name"], CultureInfo.InvariantCulture)) : string.Empty;
                }
            }
        }

        private string SlotMarker(OfflineEquipmentInstance instance)
        {
            if (equipment == null) return string.Empty;
            int position = OfflineEquipmentOperations.PositionForItem(equipment, instance.ItemId);
            var markers = new List<string>();
            int skinType = position == 10 ? 7 : position == 14 ? 8 : position == 12 ? 5 : 0;
            if (skinType != 0 && progression.Player.Wardrobe.WornItems.Any(value => value.Type == skinType))
                markers.Add("幻装");
            if (instance.Gems != null && instance.Gems.Count > 0)
                markers.Add("宝石" + instance.Gems.Count.ToString(CultureInfo.InvariantCulture));
            EquipmentUpgradeQuote quote = OfflineEquipmentOperations.QuoteUpgrade(progression.Player, equipment,
                position, progression.Player.SeasonRank, BlessLevel(), progression.Player.Level,
                progression.Player.MaxProfessionRank);
            if (quote.CanUpgrade) markers.Add("可强化");
            return string.Join("·", markers);
        }

        private int BlessLevel()
        {
            CharacterExperienceSnapshot experience = progression.Experience();
            return experience.BlessLevel;
        }

        private static string MissingIconText(string name)
        {
            if (string.IsNullOrEmpty(name)) return string.Empty;
            return name.Substring(Math.Max(0, name.Length - 4));
        }

        private Sprite QualityBackground(int quality)
        {
            string[] files =
            {
                "ImgQuality_White-031a03cab0.png", "ImgQuality_White-031a03cab0.png",
                "ImgQuality_Blue-42b8cb9630.png", "ImgQuality_Purple-0b40a53021.png",
                "ImgQuality_Orange-78887320b0.png", "ImgQuality_Gold-5f018c42e0.png",
                "ImgQuality_Red-caa09e6943.png", "ImgQuality_Multicolour-93374ebc65.png"
            };
            return assets.FindSprite("res://assets/official/sprites/" +
                files[Mathf.Clamp(quality, 0, files.Length - 1)]);
        }

        private static void DisableInteraction(GameObject root)
        {
            foreach (Button button in root.GetComponentsInChildren<Button>(true)) button.enabled = false;
            foreach (Graphic graphic in root.GetComponentsInChildren<Graphic>(true)) graphic.raycastTarget = false;
        }

        private void OpenList(Transform characterRoot, int position)
        {
            if (nativeWindows != null) { nativeWindows.OpenList(position); return; }
            if (equipment == null || propSource == null)
            {
                LastMessage = "Official equipment catalog is unavailable.";
                return;
            }
            if (listDialog != null) CloseList();
            selectedPosition = position;
            rows.Clear();
            listNodes.Clear();
            listButtons.Clear();
            listDialog = new GameObject("CharacterPanelEquipListPanel", typeof(RectTransform));
            listDialog.transform.SetParent(characterRoot, false);
            RectTransform rect = (RectTransform)listDialog.transform;
            rect.anchorMin = Vector2.zero;
            rect.anchorMax = Vector2.one;
            rect.offsetMin = Vector2.zero;
            rect.offsetMax = Vector2.zero;
            var blocker = new GameObject("DialogBlocker", typeof(RectTransform), typeof(Image), typeof(Button));
            blocker.transform.SetParent(rect, false);
            RectTransform blockerRect = (RectTransform)blocker.transform;
            blockerRect.anchorMin = Vector2.zero;
            blockerRect.anchorMax = Vector2.one;
            blockerRect.offsetMin = Vector2.zero;
            blockerRect.offsetMax = Vector2.zero;
            blocker.GetComponent<Image>().color = new Color(0f, 0f, 0f, 0.55f);
            blocker.GetComponent<Button>().onClick.AddListener(CloseList);
            var panel = new GameObject(CharacterPanelNodeFactory.ReadRoot(listTemplate).name, typeof(RectTransform));
            panel.transform.SetParent(rect, false);
            RectTransform panelRect = (RectTransform)panel.transform;
            panelRect.anchorMin = Vector2.zero;
            panelRect.anchorMax = Vector2.one;
            panelRect.offsetMin = Vector2.zero;
            panelRect.offsetMax = Vector2.zero;
            factory.Build(CharacterPanelNodeFactory.ReadRoot(listTemplate), panelRect, listNodes, listButtons);
            listContent = listNodes.Values.FirstOrDefault(value => value.name == "Content"
                && value.GetComponent<GridLayoutGroup>() != null);
            emptyTip = FindDeep(panelRect, "EmptyTip")?.gameObject;
            if (listContent == null) throw new FormatException("The original equipment list has no grid content.");
            RefreshList();
        }

        private void RefreshList()
        {
            foreach (GameObject row in rows) if (row != null) Destroy(row);
            rows.Clear();
            OfflinePlayerProgress player = progression.Player;
            var available = new List<(OfflineEquipmentInstance Instance, long Score)>();
            foreach (OfflineEquipmentInstance instance in player.Equipment.Instances)
            {
                if (OfflineEquipmentOperations.PositionForItem(equipment, instance.ItemId) != selectedPosition) continue;
                if (!OfflineEquipmentOperations.CanWear(equipment, instance.ItemId, player.Wardrobe.Profession)) continue;
                available.Add((instance, ItemScore(player, instance)));
            }
            available.Sort((left, right) =>
            {
                int score = right.Score.CompareTo(left.Score);
                if (score != 0) return score;
                int quality = ItemQuality(right.Instance.ItemId).CompareTo(ItemQuality(left.Instance.ItemId));
                return quality != 0 ? quality : right.Instance.ItemId.CompareTo(left.Instance.ItemId);
            });
            foreach ((OfflineEquipmentInstance instance, long score) in available)
            {
                if (listContent == null) break;
                OfficialCharacterPanelNode rowNode = CharacterPanelNodeFactory.ReadRoot(rowTemplate);
                var rowNodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
                var rowButtons = new Dictionary<string, Button>(StringComparer.Ordinal);
                RectTransform row = factory.Build(rowNode, listContent, rowNodes, rowButtons);
                RectTransform mount = rowNodes.Values.FirstOrDefault(value => value.name == "Slot");
                if (mount != null)
                {
                    GameObject icon = BuildItemIcon(instance, mount);
                    if (icon != null) icon.transform.SetParent(mount, false);
                }
                Button button = row.GetComponent<Button>();
                if (button == null)
                {
                    Image graphic = row.GetComponent<Image>() ?? row.gameObject.AddComponent<Image>();
                    graphic.color = new Color(1f, 1f, 1f, 0f);
                    button = row.gameObject.AddComponent<Button>();
                    button.targetGraphic = graphic;
                }
                long instanceId = instance.InstanceId;
                button.onClick.AddListener(() => SelectCandidate(instanceId));
                OfflineEquippedSlot worn = player.Equipment.Equipped
                    .FirstOrDefault(value => value.Position == selectedPosition);
                OfflineEquipmentInstance current = worn == null ? null
                    : player.Equipment.Instances.FirstOrDefault(value => value.InstanceId == worn.InstanceId);
                if (current != null && score > ItemScore(player, current))
                {
                    var better = new GameObject("BetterMark", typeof(RectTransform), typeof(Text));
                    better.transform.SetParent(row, false);
                    RectTransform betterRect = (RectTransform)better.transform;
                    betterRect.anchorMin = new Vector2(0f, 1f);
                    betterRect.anchorMax = new Vector2(0f, 1f);
                    betterRect.pivot = new Vector2(0f, 1f);
                    betterRect.sizeDelta = new Vector2(100f, 24f);
                    betterRect.anchoredPosition = new Vector2(6f, -4f);
                    Text betterText = better.GetComponent<Text>();
                    betterText.font = CharacterPanelNodeFactory.UiFont;
                    betterText.fontSize = 16;
                    betterText.color = new Color(0.55f, 1f, 0.55f);
                    betterText.text = "\u66f4\u4f18";
                    betterText.raycastTarget = false;
                }
                rows.Add(row.gameObject);
            }
            if (emptyTip != null) emptyTip.SetActive(rows.Count == 0);
        }

        private long ItemScore(OfflinePlayerProgress player, OfflineEquipmentInstance instance)
        {
            CharacterPropBasicRef reference = CharacterPropBasicRef.Build(player.Level, player.SubRank,
                progression.Catalog.Props, progression.Catalog.GetLevelProps);
            return CharacterPropFormula.CombatRatingCommon(player.Level, player.SubRank,
                propSource.ItemProps(player, instance), progression.Catalog.Props, reference);
        }

        private int ItemQuality(int itemId)
        {
            Dictionary<string, object> item = progression.Catalog.FindItem(itemId);
            return item == null ? 0 : Integer(item, "Quality");
        }

        private void Wear(long instanceId)
        {
            ProgressionResult result = progression.WearEquipment(equipment, instanceId,
                "character-equip-wear-" + instanceId.ToString(CultureInfo.InvariantCulture) + "-"
                + Guid.NewGuid().ToString("N"));
            LastMessage = result.Message ?? result.Status.ToString();
            if (!result.IsApplied) return;
            CloseList();
            Changed?.Invoke();
        }

        public void CloseList()
        {
            nativeWindows?.CloseAll();
            if (termInheritDialog != null) Destroy(termInheritDialog);
            termInheritDialog = null;
            if (pieceDialog != null) Destroy(pieceDialog);
            pieceDialog = null;
            if (purifyDialog != null) Destroy(purifyDialog);
            purifyDialog = null;
            if (inheritDialog != null) Destroy(inheritDialog);
            inheritDialog = null;
            if (gemDialog != null) Destroy(gemDialog);
            gemDialog = null;
            if (promoteDialog != null) Destroy(promoteDialog);
            promoteDialog = null;
            if (compareDialog != null) Destroy(compareDialog);
            compareDialog = null;
            if (listDialog != null) Destroy(listDialog);
            listDialog = null;
            rows.Clear();
            listNodes.Clear();
            listButtons.Clear();
            listContent = null;
            emptyTip = null;
        }

        public bool HandleEscape()
        {
            if (nativeWindows != null && nativeWindows.HandleEscape()) return true;
            if (termInheritDialog != null)
            {
                CloseTermInherit();
                return true;
            }
            if (pieceDialog != null)
            {
                ClosePieceMerge();
                return true;
            }
            if (purifyDialog != null)
            {
                ClosePurify();
                return true;
            }
            if (inheritDialog != null)
            {
                CloseInherit();
                return true;
            }
            if (gemDialog != null)
            {
                CloseGems();
                return true;
            }
            if (promoteDialog != null)
            {
                ClosePromote();
                return true;
            }
            if (detailDialog != null)
            {
                CloseDetail();
                return true;
            }
            if (compareDialog != null)
            {
                Destroy(compareDialog);
                compareDialog = null;
                return true;
            }
            if (listDialog == null) return false;
            CloseList();
            return true;
        }

        private void OpenDetail(Transform characterRoot, long instanceId)
        {
            if (nativeWindows != null) { nativeWindows.OpenDetail(instanceId); return; }
            OfflineEquipmentInstance instance = progression.Player.Equipment.Instances
                .FirstOrDefault(value => value.InstanceId == instanceId);
            if (instance == null) return;
            CloseDetail();
            detailDialog = new GameObject("CharacterPanelEquipDetailPanel", typeof(RectTransform));
            detailDialog.transform.SetParent(characterRoot, false);
            RectTransform root = (RectTransform)detailDialog.transform;
            root.anchorMin = Vector2.zero;
            root.anchorMax = Vector2.one;
            root.offsetMin = Vector2.zero;
            root.offsetMax = Vector2.zero;
            var blocker = new GameObject("DetailBlocker", typeof(RectTransform), typeof(Image), typeof(Button));
            blocker.transform.SetParent(root, false);
            RectTransform blockerRect = (RectTransform)blocker.transform;
            blockerRect.anchorMin = Vector2.zero;
            blockerRect.anchorMax = Vector2.one;
            blockerRect.offsetMin = Vector2.zero;
            blockerRect.offsetMax = Vector2.zero;
            blocker.GetComponent<Image>().color = new Color(0f, 0f, 0f, 0.5f);
            blocker.GetComponent<Button>().onClick.AddListener(CloseDetail);
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            factory.Build(CharacterPanelNodeFactory.ReadRoot(detailTemplate), root, nodes, buttons);
            RectTransform content = nodes.Values.FirstOrDefault(value => value.name == "Content");
            Text title = nodes.Values.Select(value => value.GetComponent<Text>())
                .FirstOrDefault(text => text != null && text.name == "TitleText");
            string name = ItemName(instance.ItemId);
            if (title != null) title.text = name;
            if (content == null) return;
            var nameObject = new GameObject("EquipDetailName", typeof(RectTransform), typeof(Text));
            nameObject.transform.SetParent(content, false);
            RectTransform nameRect = (RectTransform)nameObject.transform;
            nameRect.anchorMin = new Vector2(0f, 0.9f);
            nameRect.anchorMax = new Vector2(1f, 0.9f);
            nameRect.sizeDelta = new Vector2(0f, 44f);
            Text nameText = nameObject.GetComponent<Text>();
            nameText.font = CharacterPanelNodeFactory.UiFont;
            nameText.fontSize = 28;
            nameText.alignment = TextAnchor.MiddleCenter;
            nameText.color = Color.white;
            nameText.text = name + "  Lv" + instance.ItemLevel.ToString(CultureInfo.InvariantCulture);
            RectTransform iconParent = content;
            GameObject icon = BuildItemIcon(instance, iconParent);
            if (icon != null)
            {
                icon.name = "EquipDetailIcon";
                RectTransform iconRect = (RectTransform)icon.transform;
                iconRect.anchorMin = new Vector2(0.5f, 0.78f);
                iconRect.anchorMax = new Vector2(0.5f, 0.78f);
                iconRect.sizeDelta = new Vector2(140f, 140f);
                iconRect.anchoredPosition = Vector2.zero;
            }
            Dictionary<int, long> props = propSource.ItemProps(progression.Player, instance);
            var lines = new List<int>(props.Keys);
            lines.Sort();
            float top = 0.62f;
            int shown = 0;
            foreach (int propType in lines)
            {
                if (shown >= 6) break;
                OfficialPropDefinition definition = progression.Catalog.Props.Get(propType);
                if (definition == null || props[propType] == 0) continue;
                RectTransform row = factory.Build(CharacterPanelNodeFactory.ReadRoot(propRowTemplate), content,
                    new Dictionary<string, RectTransform>(StringComparer.Ordinal),
                    new Dictionary<string, Button>(StringComparer.Ordinal));
                row.name = "EquipDetailProp";
                row.anchorMin = new Vector2(0.08f, top);
                row.anchorMax = new Vector2(0.92f, top);
                row.sizeDelta = new Vector2(0f, 44f);
                Text label = row.GetComponentsInChildren<Text>(true)
                    .FirstOrDefault(value => value.name == "Key");
                Text valueText = row.GetComponentsInChildren<Text>(true)
                    .FirstOrDefault(value => value.name == "Text");
                if (label != null) label.text = definition.Name;
                if (valueText != null) valueText.text = OfficialPropFormat.Value(definition, props[propType]);
                top -= 0.07f;
                if (top < 0.14f) break;
                shown++;
            }
            foreach (OfflineEquipmentTerm term in instance.Terms ?? new List<OfflineEquipmentTerm>())
            {
                if (term == null) continue;
                string termName = term.Type == 1
                    ? (progression.Catalog.Props.Get(term.PropertyType)?.Name ?? ("\u5c5e\u6027 " + term.PropertyType))
                    : "\u7279\u6b8a\u8bcd\u6761";
                string factor = term.Type == 1 ? " \u00d7" + term.Factor.ToString("0.##",
                    CultureInfo.InvariantCulture) : string.Empty;
                AddTermLine(content, termName + factor, ref top);
            }
            Button replace = CreateCompareButton(content, "更换", new Vector2(-260f, 40f),
                new Color(0.86f, 0.55f, 0.3f, 0.95f));
            replace.onClick.AddListener(() =>
            {
                CloseDetail();
                OpenList(characterRoot, OfflineEquipmentOperations.PositionForItem(equipment, instance.ItemId));
            });
            Button upgrade = CreateCompareButton(content, "强化", new Vector2(0f, 40f),
                new Color(0.4f, 0.55f, 0.75f, 0.95f));
            upgrade.onClick.AddListener(() => OpenPromote(OfflineEquipmentOperations.PositionForItem(equipment,
                instance.ItemId)));
            Button close = CreateCompareButton(content, "关闭", new Vector2(260f, 40f),
                new Color(0.45f, 0.45f, 0.45f, 0.95f));
            close.onClick.AddListener(CloseDetail);
            Button locked = CreateCompareButton(content, instance.Locked ? "解锁" : "锁定",
                new Vector2(-260f, 124f), new Color(0.5f, 0.65f, 0.85f, 0.95f));
            locked.onClick.AddListener(() => ToggleLock(instance));
            Button decompose = CreateCompareButton(content, "分解", new Vector2(0f, 124f),
                new Color(0.85f, 0.4f, 0.4f, 0.95f));
            decompose.onClick.AddListener(() => Decompose(instance));
            Button takeOff = CreateCompareButton(content, "卸下", new Vector2(260f, 124f),
                new Color(0.6f, 0.6f, 0.6f, 0.95f));
            takeOff.onClick.AddListener(() => TakeOff(instance));
            Button inherit = CreateCompareButton(content, "继承", new Vector2(260f, 208f),
                new Color(0.7f, 0.6f, 0.85f, 0.95f));
            inherit.onClick.AddListener(() => OpenInherit(instance));
            Button gems = CreateCompareButton(content, "星石", new Vector2(0f, 208f),
                new Color(0.55f, 0.7f, 0.9f, 0.95f));
            gems.onClick.AddListener(() => OpenGems(instance));
        }

        private void OpenGems(OfflineEquipmentInstance instance)
        {
            CloseGems();
            gemInstanceId = instance.InstanceId;
            gemDialog = new GameObject("EquipmentGems", typeof(RectTransform));
            gemDialog.transform.SetParent(transform, false);
            RectTransform root = (RectTransform)gemDialog.transform;
            root.anchorMin = Vector2.zero;
            root.anchorMax = Vector2.one;
            root.offsetMin = Vector2.zero;
            root.offsetMax = Vector2.zero;
            var blocker = new GameObject("GemBlocker", typeof(RectTransform), typeof(Image), typeof(Button));
            blocker.transform.SetParent(root, false);
            RectTransform blockerRect = (RectTransform)blocker.transform;
            blockerRect.anchorMin = Vector2.zero;
            blockerRect.anchorMax = Vector2.one;
            blockerRect.offsetMin = Vector2.zero;
            blockerRect.offsetMax = Vector2.zero;
            blocker.GetComponent<Image>().color = new Color(0f, 0f, 0f, 0.5f);
            blocker.GetComponent<Button>().onClick.AddListener(CloseGems);
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            factory.Build(CharacterPanelNodeFactory.ReadRoot(detailTemplate), root, nodes, buttons);
            RectTransform content = nodes.Values.FirstOrDefault(value => value.name == "Content");
            Text title = nodes.Values.Select(value => value.GetComponent<Text>())
                .FirstOrDefault(text => text != null && text.name == "TitleText");
            if (title != null) title.text = "星石";
            if (content == null) return;
            float top = 0.86f;
            foreach (OfflineEquipmentGem gem in instance.Gems ?? new List<OfflineEquipmentGem>())
            {
                AddGemRow(content, "孔" + (gem.Slot + 1) + "：" + ItemName(gem.ItemId),
                    "卸下", ref top, () => RemoveGem(instance, gem.Slot));
            }
            foreach (int gemItemId in progression.GemCandidates(instance.InstanceId))
            {
                int captured = gemItemId;
                long owned = progression.Player.Inventory.Where(value => value.ItemId == captured)
                    .Sum(value => value.Count);
                AddGemRow(content, ItemName(captured) + "（" + owned + "）",
                    "镶嵌", ref top, () => InlayGem(instance, captured));
            }
            if (progression.GemForge != null && top > 0.22f)
            {
                Button forge = CreateCompareButton(content, "宝石合成", new Vector2(0f, 40f),
                    new Color(0.78f, 0.56f, 0.24f, 0.98f));
                RectTransform forgeRect = (RectTransform)forge.transform;
                forgeRect.anchorMin = new Vector2(0.5f, 0f);
                forgeRect.anchorMax = new Vector2(0.5f, 0f);
                forgeRect.anchoredPosition = new Vector2(0f, 91f);
                forge.onClick.AddListener(() => OpenGemForge());
            }
            if (top > 0.8f) AddGemRow(content, "无可用星石。", null, ref top, null);
            Button close = CreateCompareButton(content, "关闭", new Vector2(0f, 40f),
                new Color(0.45f, 0.45f, 0.45f, 0.95f));
            close.onClick.AddListener(CloseGems);
        }

        private void OpenGemForge()
        {
            foreach (Transform child in gemDialog.transform.Cast<Transform>().ToArray())
                if (child.name != "GemBlocker") Destroy(child.gameObject);
            if (gemForgeTemplate == null)
            {
                SetStatus("机械熔炉官方界面资源缺失。");
                return;
            }
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            factory.Build(CharacterPanelNodeFactory.ReadRoot(gemForgeTemplate), gemDialog.transform, nodes, buttons);
            RectTransform content = nodes.Values.FirstOrDefault(value => value.name == "GridGo");
            if (content == null)
            {
                SetStatus("机械熔炉材料列表节点缺失。");
                return;
            }
            Button closeButton = buttons.FirstOrDefault(value => value.Key.EndsWith("/CloseBtn", StringComparison.Ordinal)).Value;
            if (closeButton != null) closeButton.onClick.AddListener(CloseGems);
            Button inlayButton = buttons.FirstOrDefault(value => value.Key.EndsWith("/NoDrawButton", StringComparison.Ordinal)).Value;
            if (inlayButton != null) inlayButton.onClick.AddListener(() =>
            {
                OfflineEquipmentInstance selected = progression.Player.Equipment.Instances
                    .FirstOrDefault(value => value.InstanceId == gemInstanceId);
                if (selected != null) OpenGems(selected);
            });
            var equippedInstanceIds = new HashSet<long>(progression.Player.Equipment.Equipped
                .Where(value => value != null).Select(value => value.InstanceId));
            int gemLevelLimit = progression.Catalog.GemLevelLimit(progression.Player.SubRank);
            var candidates = progression.Player.Inventory.Where(value => value != null && value.Count > 0
                    && progression.EquipmentCatalog.Find("gem", value.ItemId) != null)
                .Select(value => (ItemId: value.ItemId, Inlaid: false, EquipmentId: 0L, Slot: -1))
                .Concat(progression.Player.Equipment.Instances.Where(value => value.Gems != null)
                    .Where(instance => equippedInstanceIds.Contains(instance.InstanceId))
                    .SelectMany(instance => instance.Gems.Where(gem => gem != null && gem.ItemId > 0)
                        .Select(gem => (ItemId: gem.ItemId, Inlaid: true,
                            EquipmentId: instance.InstanceId, Slot: gem.Slot))))
                .Select(value =>
                {
                    OfflineGemMergeQuote candidateQuote = progression.GemForge.Quote(value.ItemId,
                        value.Inlaid, gemLevelLimit, value.EquipmentId, value.Slot);
                    Dictionary<string, object> gem = progression.EquipmentCatalog.Find("gem", value.ItemId);
                    return (Candidate: value, Quote: candidateQuote,
                        CanMerge: candidateQuote != null && !candidateQuote.IsHighRank && candidateQuote.IsReady,
                        Rank: Integer(progression.EquipmentCatalog.Find("item", value.ItemId), "Rank"),
                        GemType: Integer(gem, "GemType"));
                })
                .OrderByDescending(value => value.CanMerge)
                .ThenByDescending(value => value.Candidate.Inlaid)
                .ThenByDescending(value => value.Rank)
                .ThenBy(value => value.GemType).ToArray();
            content.anchorMin = new Vector2(0f, 1f);
            content.anchorMax = new Vector2(1f, 1f);
            content.pivot = new Vector2(0.5f, 1f);
            content.anchoredPosition = Vector2.zero;
            content.sizeDelta = new Vector2(0f, candidates.Length * 76f);
            float top = 0.95f;
            int rowIndex = 0;
            foreach (var entry in candidates)
            {
                var candidate = entry.Candidate;
                int selected = candidate.ItemId;
                OfflineGemMergeQuote quote = entry.Quote;
                long owned = candidate.Inlaid ? 1 : progression.Player.Inventory
                    .Where(value => value.ItemId == selected).Sum(value => value.Count);
                int currentRank = Integer(progression.EquipmentCatalog.Find("item", selected), "Rank");
                string description = ItemName(selected) + (candidate.Inlaid ? "（已镶嵌）" : " ×" + owned)
                    + (currentRank >= gemLevelLimit ? "（已达等级上限）" : quote == null ? "（无可用配方）"
                    : "  材料 " + ItemName(quote.MaterialItemId) + " ×" + quote.MaterialCount
                        + (quote.CostMoney > 0 ? "  金币 " + quote.CostMoney : "")
                        + (quote.IsHighRank ? "  成功率 " + quote.SuccessRate.ToString("0.##") + "%  炉能 "
                            + (quote.Energy * 100).ToString("0.#") + "%" : ""));
                bool canOpen = quote != null;
                AddGemRow(content, description, canOpen ? "选择" : currentRank >= gemLevelLimit ? "已达上限" : "无配方",
                ref top, canOpen ? () => OpenGemMaterials(selected, candidate.Inlaid,
                        candidate.EquipmentId, candidate.Slot, quote.IsHighRank) : null, selected);
                RectTransform row = (RectTransform)content.GetChild(content.childCount - 1);
                row.anchorMin = new Vector2(0.06f, 1f);
                row.anchorMax = new Vector2(0.94f, 1f);
                row.pivot = new Vector2(0.5f, 1f);
                row.sizeDelta = new Vector2(0f, 70f);
                row.anchoredPosition = new Vector2(0f, -rowIndex++ * 76f);
            }
            if (candidates.Length == 0)
            {
                SetStatus("没有可用于合成的星石。");
                AddGemRow(content, "没有可用于合成的星石。", null, ref top, null);
            }
        }

        private void OpenGemMaterials(int mainItemId, bool inlaid, long equipmentId, int gemSlot,
            bool highRank = false)
        {
            Dictionary<string, object> template = highRank ? gemForgeTemplate : gemForgeNormalTemplate;
            if (template == null)
            {
                SetStatus(highRank ? "机械熔炉官方界面资源缺失。" : "普通宝石合成官方界面资源缺失。");
                return;
            }
            OfflineGemMergeQuote quote = progression.GemForge.Quote(mainItemId, inlaid,
                progression.Catalog.GemLevelLimit(progression.Player.SubRank), equipmentId, gemSlot);
            if (quote == null || quote.IsHighRank != highRank)
            {
                SetStatus(highRank ? "该宝石没有高阶合成配方。" : "该宝石没有普通合成配方。");
                return;
            }
            foreach (Transform child in gemDialog.transform.Cast<Transform>().ToArray())
                if (child.name != "GemBlocker") Destroy(child.gameObject);
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            factory.Build(CharacterPanelNodeFactory.ReadRoot(template), gemDialog.transform,
                nodes, buttons);
            Button closeButton = CreateCompareButton((RectTransform)gemDialog.transform, "关闭", Vector2.zero,
                new Color(0.45f, 0.45f, 0.45f, 0.98f));
            RectTransform closeRect = (RectTransform)closeButton.transform;
            closeRect.anchorMin = new Vector2(1f, 1f);
            closeRect.anchorMax = new Vector2(1f, 1f);
            closeRect.pivot = new Vector2(1f, 1f);
            closeRect.anchoredPosition = new Vector2(-72f, -48f);
            closeRect.sizeDelta = new Vector2(112f, 44f);
            closeButton.onClick.AddListener(CloseGems);
            Button inlayButton = buttons.FirstOrDefault(value => value.Key.EndsWith("/NoDrawButton", StringComparison.Ordinal)).Value;
            if (inlayButton != null) inlayButton.onClick.AddListener(() =>
            {
                OfflineEquipmentInstance selected = progression.Player.Equipment.Instances
                    .FirstOrDefault(value => value.InstanceId == gemInstanceId);
                if (selected != null) OpenGems(selected);
            });
            RectTransform content = nodes.Values.FirstOrDefault(value => value.name == "GridGo");
            if (content == null)
            {
                SetStatus(highRank ? "机械熔炉材料列表节点缺失。" : "普通合成材料列表节点缺失。");
                return;
            }
            content.anchorMin = new Vector2(0f, 1f);
            content.anchorMax = new Vector2(1f, 1f);
            content.pivot = new Vector2(0.5f, 1f);
            content.anchoredPosition = Vector2.zero;
            content.sizeDelta = new Vector2(0f, 520f);
            int owned = (int)progression.Player.Inventory.Where(value => value.ItemId == quote.MaterialItemId)
                .Sum(value => value.Count);
            if (!inlaid && mainItemId == quote.MaterialItemId) owned = Math.Max(0, owned - 1);
            var selectedMaterials = new List<OfflineGemMergeMaterialSource>();
            var equippedInstanceIds = new HashSet<long>(progression.Player.Equipment.Equipped
                .Where(value => value != null).Select(value => value.InstanceId));
            var inlaidMaterials = progression.Player.Equipment.Instances.Where(value => value != null
                    && value.Gems != null && equippedInstanceIds.Contains(value.InstanceId))
                .SelectMany(instance => instance.Gems.Where(gem => gem != null
                    && gem.ItemId == quote.MaterialItemId
                    && !(inlaid && instance.InstanceId == equipmentId && gem.Slot == gemSlot))
                    .Select(gem => new OfflineGemMergeMaterialSource
                    {
                        ItemId = gem.ItemId,
                        EquipmentInstanceId = instance.InstanceId,
                        GemSlot = gem.Slot
                    }))
                .OrderBy(value => value.EquipmentInstanceId).ThenBy(value => value.GemSlot).ToArray();
            void RebuildRows()
            {
                foreach (Transform row in content.Cast<Transform>().ToArray()) Destroy(row.gameObject);
                float top = 0.94f;
                int index = 0;
                int selectedCount = selectedMaterials.Sum(value => value.Count);
                AddGemRow(content, "主石：" + ItemName(mainItemId)
                    + (inlaid ? "（已镶嵌）" : ""), null, ref top, null, mainItemId);
                PositionLastGemRow(content, index++);
                AddGemRow(content, "目标：" + ItemName(quote.ResultItemId)
                    + "　配方材料：" + ItemName(quote.MaterialItemId) + " ×" + quote.MaterialCount,
                    null, ref top, null);
                PositionLastGemRow(content, index++);
                AddGemRow(content, "已选择材料 " + selectedCount + "/" + quote.MaterialCount
                    + "　背包持有 " + owned, null, ref top, null);
                PositionLastGemRow(content, index++);
                int bagSelected = selectedMaterials.Where(value => !value.IsInlaid)
                    .Sum(value => value.Count);
                bool canSelectBag = selectedCount < quote.MaterialCount && bagSelected < owned;
                AddGemRow(content, "背包材料 " + ItemName(quote.MaterialItemId) + " ×" + owned,
                    bagSelected > 0 ? "撤回" : canSelectBag ? "选择" : null, ref top,
                    bagSelected > 0 ? () =>
                    {
                        OfflineGemMergeMaterialSource stack = selectedMaterials.First(value => !value.IsInlaid);
                        if (--stack.Count == 0) selectedMaterials.Remove(stack);
                        RebuildRows();
                    } : canSelectBag ? () =>
                    {
                        OfflineGemMergeMaterialSource stack = selectedMaterials.FirstOrDefault(value => !value.IsInlaid);
                        if (stack == null) selectedMaterials.Add(new OfflineGemMergeMaterialSource
                            { ItemId = quote.MaterialItemId });
                        else stack.Count++;
                        RebuildRows();
                    } : null, quote.MaterialItemId, !canSelectBag && bagSelected == 0);
                PositionLastGemRow(content, index++);
                foreach (OfflineGemMergeMaterialSource source in inlaidMaterials)
                {
                    OfflineGemMergeMaterialSource captured = source;
                    bool selected = selectedMaterials.Any(value => value.IsInlaid
                        && value.EquipmentInstanceId == captured.EquipmentInstanceId
                        && value.GemSlot == captured.GemSlot);
                    bool canSelect = !selected && selectedCount < quote.MaterialCount;
                    AddGemRow(content, "装备孔 " + captured.GemSlot + "　" + ItemName(captured.ItemId)
                        + (selected ? "　已选择" : ""), selected ? "撤回" : canSelect ? "选择" : null,
                        ref top, selected ? () =>
                        {
                            selectedMaterials.RemoveAll(value => value.IsInlaid
                                && value.EquipmentInstanceId == captured.EquipmentInstanceId
                                && value.GemSlot == captured.GemSlot);
                            RebuildRows();
                        } : canSelect ? () => { selectedMaterials.Add(captured); RebuildRows(); } : null,
                        captured.ItemId, !selected && !canSelect);
                    PositionLastGemRow(content, index++);
                }
                AddGemRow(content, "返回主石列表", "返回", ref top, OpenGemForge);
                PositionLastGemRow(content, index++);
                bool canMerge = quote.IsReady && selectedCount == quote.MaterialCount;
                AddGemRow(content, "消耗金币 " + quote.CostMoney,
                    canMerge ? "合成" : "材料不足",
                    ref top, canMerge ? () => ConfirmGemMerge(mainItemId, quote, inlaid,
                        equipmentId, gemSlot, selectedMaterials.ToArray()) : null);
                PositionLastGemRow(content, index);
                content.sizeDelta = new Vector2(0f, Math.Max(520f, (index + 1) * 62f));
                RefreshOfficialGemCenter(nodes, mainItemId, inlaid, quote, selectedMaterials);
            }
            RebuildRows();
        }

        private static void PositionLastGemRow(RectTransform content, int index)
        {
            RectTransform row = (RectTransform)content.GetChild(content.childCount - 1);
            row.anchorMin = new Vector2(0.06f, 1f);
            row.anchorMax = new Vector2(0.94f, 1f);
            row.pivot = new Vector2(0.5f, 1f);
            row.sizeDelta = new Vector2(0f, 56f);
            row.anchoredPosition = new Vector2(0f, -index * 62f);
        }

        private void RefreshOfficialGemCenter(
            IReadOnlyDictionary<string, RectTransform> nodes, int mainItemId, bool mainInlaid,
            OfflineGemMergeQuote quote, IReadOnlyList<OfflineGemMergeMaterialSource> selectedMaterials)
        {
            bool highRank = quote.IsHighRank;
            RectTransform target = nodes.Values.FirstOrDefault(value => value.name == "TargetItemIcon");
            SetOfficialGemIcon(target, quote.ResultItemId, true, false, false);
            var selected = new List<(int ItemId, bool Inlaid)>();
            if (!highRank) selected.Add((mainItemId, mainInlaid));
            foreach (OfflineGemMergeMaterialSource source in selectedMaterials)
                for (int i = 0; i < source.Count; i++) selected.Add((source.ItemId, source.IsInlaid));
            RectTransform[] sourceSlots = highRank
                ? new[]
                {
                    nodes.Values.FirstOrDefault(value => value.name == "GemMaterialItemIcon"),
                    nodes.Values.FirstOrDefault(value => value.name == "GemMaterialItemIcon (1)")
                }
                : new[]
                {
                    nodes.Values.FirstOrDefault(value => value.name == "MaterialItemIcon"),
                    nodes.Values.FirstOrDefault(value => value.name == "MaterialItemIcon (1)"),
                    nodes.Values.FirstOrDefault(value => value.name == "MaterialItemBigIcon")
                };
            int sourceLimit = Math.Min(sourceSlots.Length, highRank ? quote.MaterialCount : quote.MaterialCount + 1);
            for (int i = 0; i < sourceSlots.Length; i++)
            {
                bool active = i < sourceLimit;
                (int ItemId, bool Inlaid) item = i < selected.Count ? selected[i] : (quote.MaterialItemId, false);
                SetOfficialGemIcon(sourceSlots[i], item.ItemId, active, item.Inlaid, false);
            }
        }

        private void SetOfficialGemIcon(RectTransform slot, int itemId, bool active, bool inlaid, bool dim)
        {
            if (slot == null) return;
            slot.gameObject.SetActive(active);
            Transform iconNode = FindDeep(slot, "icon");
            Image icon = iconNode == null ? null : iconNode.GetComponent<Image>();
            string uri = progression.Catalog.ItemIconUri(itemId);
            Sprite sprite = string.IsNullOrEmpty(uri) ? null : assets.FindSprite(uri);
            if (sprite == null && !string.IsNullOrEmpty(uri))
                sprite = Resources.Load<Sprite>("Equipment/GemForgeSprites/"
                    + System.IO.Path.GetFileNameWithoutExtension(uri));
            if (icon != null)
            {
                icon.sprite = sprite;
                icon.color = dim ? new Color(0.5f, 0.5f, 0.5f, 0.7f) : Color.white;
            }
            Transform inlaidNode = FindDeep(slot, "ItemIconInlayed");
            if (inlaidNode != null) inlaidNode.gameObject.SetActive(inlaid);
        }

        private void ConfirmGemMerge(int itemId, OfflineGemMergeQuote quote, bool inlaid = false,
            long equipmentId = 0, int gemSlot = -1,
            IReadOnlyList<OfflineGemMergeMaterialSource> selectedMaterials = null)
        {
            if (gemForgeConfirmTemplate == null)
            {
                SetStatus("宝石合成确认界面资源缺失。");
                return;
            }
            var overlay = new GameObject("GemMergeConfirm", typeof(RectTransform));
            overlay.transform.SetParent(gemDialog.transform, false);
            RectTransform root = (RectTransform)overlay.transform;
            root.anchorMin = Vector2.zero;
            root.anchorMax = Vector2.one;
            root.offsetMin = Vector2.zero;
            root.offsetMax = Vector2.zero;
            var blocker = new GameObject("ConfirmBlocker", typeof(RectTransform), typeof(Image));
            blocker.transform.SetParent(root, false);
            RectTransform blockerRect = (RectTransform)blocker.transform;
            blockerRect.anchorMin = Vector2.zero;
            blockerRect.anchorMax = Vector2.one;
            blockerRect.offsetMin = Vector2.zero;
            blockerRect.offsetMax = Vector2.zero;
            blocker.GetComponent<Image>().color = new Color(0f, 0f, 0f, 0.72f);
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            factory.Build(CharacterPanelNodeFactory.ReadRoot(gemForgeConfirmTemplate), root, nodes, buttons);
            Text description = nodes.Values.Where(value => value.name == "ContentTxt")
                .Select(value => value.GetComponent<Text>()).FirstOrDefault(value => value != null);
            if (description != null)
                description.text = "主石 " + ItemName(itemId) + " → " + ItemName(quote.ResultItemId)
                    + "\n材料 " + ItemName(quote.MaterialItemId) + " ×" + quote.MaterialCount
                    + (quote.CostMoney > 0 ? "　金币 " + quote.CostMoney : string.Empty)
                    + "\n成功率 " + quote.SuccessRate.ToString("0.##") + "%　炉能 "
                    + (quote.Energy * 100).ToString("0.#") + "%";
            Button accept = buttons.FirstOrDefault(value => value.Key.EndsWith("/ConfirmBtn", StringComparison.Ordinal)).Value;
            Button cancel = buttons.FirstOrDefault(value => value.Key.EndsWith("/CancelBtn", StringComparison.Ordinal)).Value;
            if (accept != null) accept.onClick.AddListener(() =>
            {
                Destroy(overlay);
                MergeGem(itemId, inlaid, equipmentId, gemSlot, selectedMaterials);
            });
            if (cancel != null) cancel.onClick.AddListener(() => Destroy(overlay));
        }

        private void MergeGem(int itemId, bool inlaid = false, long equipmentId = 0, int gemSlot = -1,
            IReadOnlyList<OfflineGemMergeMaterialSource> selectedMaterials = null)
        {
            OfflineGemMergeReceipt receipt = progression.GemForge.Merge(
                Guid.NewGuid().ToString("N"), itemId, inlaid,
                progression.Catalog.GemLevelLimit(progression.Player.SubRank),
                null, equipmentId, gemSlot, selectedMaterials);
            if (receipt == null)
            {
                SetStatus("星石、材料或金币不足，合成未执行。");
                return;
            }
            SetStatus(receipt.Result == OfflineGemMergeResultType.Success
                ? "合成成功：" + ItemName(receipt.ResultItemId)
                : "合成失败：主石保留" + (receipt.RefundedMaterials > 0
                    ? "，返还本次材料 " + receipt.RefundedMaterials : ""));
            Changed?.Invoke();
            if (gemForgeResultTemplate != null) ShowGemForgeResult(receipt);
            else OpenGemForge();
            if (slotRoot != null) Refresh(slotRoot);
        }

        private void ShowGemForgeResult(OfflineGemMergeReceipt receipt)
        {
            foreach (Transform child in gemDialog.transform.Cast<Transform>().ToArray())
                if (child.name != "GemBlocker") Destroy(child.gameObject);
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            factory.Build(CharacterPanelNodeFactory.ReadRoot(gemForgeResultTemplate), gemDialog.transform,
                nodes, buttons);
            RectTransform success = nodes.Values.FirstOrDefault(value => value.name == "SuccessImg");
            RectTransform failed = nodes.Values.FirstOrDefault(value => value.name == "FailBgImg");
            bool isSuccess = receipt.Result == OfflineGemMergeResultType.Success;
            if (success != null) success.gameObject.SetActive(isSuccess);
            if (failed != null) failed.gameObject.SetActive(!isSuccess);
            foreach (RectTransform rect in nodes.Values.Where(value => value.name == "TipsTxt"))
            {
                Text text = rect.GetComponent<Text>();
                if (text != null) text.text = receipt.RefundedMaterials > 0
                    ? "熔炉保底补偿返还材料 " + receipt.RefundedMaterials
                    : isSuccess ? "合成成功：" + ItemName(receipt.ResultItemId)
                        : "本次合成失败，炉能 " + receipt.MissCount;
            }
            foreach (RectTransform rect in nodes.Values.Where(value => value.name == "ItemIconGem"))
            {
                if (rect.name == "ItemIconGem")
                {
                    Transform icon = FindDeep(rect, "icon");
                    if (icon != null)
                    {
                        string uri = progression.Catalog.ItemIconUri(receipt.ResultItemId);
                        Sprite sprite = string.IsNullOrEmpty(uri) ? null : assets.FindSprite(uri);
                        if (sprite == null && !string.IsNullOrEmpty(uri))
                            sprite = Resources.Load<Sprite>("Equipment/GemForgeSprites/"
                                + System.IO.Path.GetFileNameWithoutExtension(uri));
                        Image image = icon.GetComponent<Image>();
                        if (image != null) image.sprite = sprite;
                    }
                }
            }
            RectTransform mask = nodes.Values.FirstOrDefault(value => value.name == "ClickMask");
            if (mask != null)
            {
                Image image = mask.GetComponent<Image>();
                if (image == null) image = mask.gameObject.AddComponent<Image>();
                image.color = new Color(1f, 1f, 1f, 0.001f);
                image.raycastTarget = true;
                Button button = mask.GetComponent<Button>();
                if (button == null) button = mask.gameObject.AddComponent<Button>();
                button.targetGraphic = image;
                button.onClick.AddListener(OpenGemForge);
            }
        }

        private void AddGemRow(RectTransform parent, string label, string action, ref float top, Action onClick,
            int iconItemId = 0, bool dimIcon = false)
        {
            var rowObject = new GameObject("GemRow", typeof(RectTransform));
            rowObject.transform.SetParent(parent, false);
            RectTransform row = (RectTransform)rowObject.transform;
            row.anchorMin = new Vector2(0.06f, top);
            row.anchorMax = new Vector2(0.94f, top);
            row.sizeDelta = new Vector2(0f, 44f);
            var textObject = new GameObject("Text", typeof(RectTransform), typeof(Text));
            textObject.transform.SetParent(row, false);
            RectTransform textRect = (RectTransform)textObject.transform;
            textRect.anchorMin = new Vector2(iconItemId > 0 ? 0.14f : 0f, 0f);
            textRect.anchorMax = new Vector2(0.68f, 1f);
            textRect.offsetMin = Vector2.zero;
            textRect.offsetMax = Vector2.zero;
            Text text = textObject.GetComponent<Text>();
            text.font = CharacterPanelNodeFactory.UiFont;
            text.fontSize = 22;
            text.alignment = TextAnchor.MiddleLeft;
            text.color = Color.white;
            text.text = label;
            if (iconItemId > 0)
            {
                string uri = progression.Catalog.ItemIconUri(iconItemId);
                Sprite sprite = string.IsNullOrEmpty(uri) ? null : assets.FindSprite(uri);
                if (sprite == null && !string.IsNullOrEmpty(uri))
                    sprite = Resources.Load<Sprite>("Equipment/GemForgeSprites/"
                        + System.IO.Path.GetFileNameWithoutExtension(uri));
                var iconObject = new GameObject("GemIcon", typeof(RectTransform), typeof(Image));
                iconObject.transform.SetParent(row, false);
                RectTransform iconRect = (RectTransform)iconObject.transform;
                iconRect.anchorMin = new Vector2(0f, 0.5f);
                iconRect.anchorMax = new Vector2(0f, 0.5f);
                iconRect.pivot = new Vector2(0f, 0.5f);
                iconRect.sizeDelta = new Vector2(40f, 40f);
                iconRect.anchoredPosition = new Vector2(2f, 0f);
                Image icon = iconObject.GetComponent<Image>();
                icon.sprite = sprite;
                icon.color = dimIcon ? new Color(0.5f, 0.5f, 0.5f, 0.7f) : Color.white;
                icon.preserveAspect = true;
                icon.raycastTarget = false;
            }
            if (action != null && onClick != null)
            {
                Button button = CreateCompareButton(row, action, new Vector2(0f, 0f),
                    new Color(0.55f, 0.7f, 0.9f, 0.95f));
                RectTransform buttonRect = (RectTransform)button.transform;
                buttonRect.anchorMin = new Vector2(1f, 0.5f);
                buttonRect.anchorMax = new Vector2(1f, 0.5f);
                buttonRect.pivot = new Vector2(1f, 0.5f);
                buttonRect.sizeDelta = new Vector2(120f, 44f);
                buttonRect.anchoredPosition = Vector2.zero;
                button.onClick.AddListener(() => onClick());
            }
            top -= 0.075f;
        }

        private void InlayGem(OfflineEquipmentInstance instance, int gemItemId)
        {
            ProgressionResult result = progression.InlayGem(instance.InstanceId, gemItemId,
                "character-gem-inlay-" + Guid.NewGuid().ToString("N"));
            SetStatus(result.Message ?? result.Status.ToString());
            if (!result.IsApplied) return;
            CloseGems();
            CloseDetail();
            Changed?.Invoke();
            if (slotRoot != null) Refresh(slotRoot);
        }

        private void RemoveGem(OfflineEquipmentInstance instance, int slot)
        {
            ProgressionResult result = progression.TakeOffGem(instance.InstanceId, slot,
                "character-gem-takeoff-" + Guid.NewGuid().ToString("N"));
            SetStatus(result.Message ?? result.Status.ToString());
            if (!result.IsApplied) return;
            CloseGems();
            CloseDetail();
            Changed?.Invoke();
            if (slotRoot != null) Refresh(slotRoot);
        }

        private void CloseGems()
        {
            if (gemDialog != null) Destroy(gemDialog);
            gemDialog = null;
        }

        private void OpenInherit(OfflineEquipmentInstance target)
        {
            CloseInherit();
            inheritDialog = new GameObject("EquipmentInherit", typeof(RectTransform));
            inheritDialog.transform.SetParent(transform, false);
            RectTransform root = (RectTransform)inheritDialog.transform;
            root.anchorMin = Vector2.zero;
            root.anchorMax = Vector2.one;
            root.offsetMin = Vector2.zero;
            root.offsetMax = Vector2.zero;
            var blocker = new GameObject("InheritBlocker", typeof(RectTransform), typeof(Image), typeof(Button));
            blocker.transform.SetParent(root, false);
            RectTransform blockerRect = (RectTransform)blocker.transform;
            blockerRect.anchorMin = Vector2.zero;
            blockerRect.anchorMax = Vector2.one;
            blockerRect.offsetMin = Vector2.zero;
            blockerRect.offsetMax = Vector2.zero;
            blocker.GetComponent<Image>().color = new Color(0f, 0f, 0f, 0.5f);
            blocker.GetComponent<Button>().onClick.AddListener(CloseInherit);
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            factory.Build(CharacterPanelNodeFactory.ReadRoot(detailTemplate), root, nodes, buttons);
            RectTransform content = nodes.Values.FirstOrDefault(value => value.name == "Content");
            Text title = nodes.Values.Select(value => value.GetComponent<Text>())
                .FirstOrDefault(text => text != null && text.name == "TitleText");
            if (title != null) title.text = "继承";
            if (content == null) return;
            IReadOnlyList<OfflineEquipmentInstance> candidates = progression.InheritCandidates(target.InstanceId);
            float top = 0.84f;
            foreach (OfflineEquipmentInstance candidate in candidates)
            {
                if (top < 0.14f) break;
                OfflineEquipmentInstance captured = candidate;
                AddInheritRow(content, candidate, target, ref top);
            }
            if (candidates.Count == 0)
                AddGemRow(content, "\u6ca1\u6709\u53ef\u7ee7\u627f\u7684\u540c\u7c7b\u88c5\u5907\u3002",
                    null, ref top, null);
            Button close = CreateCompareButton(content, "\u5173\u95ed", new Vector2(0f, 40f),
                new Color(0.45f, 0.45f, 0.45f, 0.95f));
            close.onClick.AddListener(CloseInherit);
        }

        private void AddInheritRow(RectTransform parent, OfflineEquipmentInstance source,
            OfflineEquipmentInstance target, ref float top)
        {
            var rowObject = new GameObject("InheritRow", typeof(RectTransform));
            rowObject.transform.SetParent(parent, false);
            RectTransform row = (RectTransform)rowObject.transform;
            row.anchorMin = new Vector2(0.06f, top);
            row.anchorMax = new Vector2(0.94f, top);
            row.sizeDelta = new Vector2(0f, 52f);
            if (CharacterPanelNodeFactory.UiFont != null)
            {
                var labelObject = new GameObject("Text", typeof(RectTransform), typeof(Text));
                labelObject.transform.SetParent(row, false);
                RectTransform labelRect = (RectTransform)labelObject.transform;
                labelRect.anchorMin = new Vector2(0f, 0f);
                labelRect.anchorMax = new Vector2(0.55f, 1f);
                labelRect.offsetMin = Vector2.zero;
                labelRect.offsetMax = Vector2.zero;
                Text label = labelObject.GetComponent<Text>();
                label.font = CharacterPanelNodeFactory.UiFont;
                label.fontSize = 20;
                label.alignment = TextAnchor.MiddleLeft;
                label.color = Color.white;
                label.text = ItemName(source.ItemId) + "  Lv" + source.ItemLevel + "  \u8bc4\u5206 "
                    + ItemScore(progression.Player, source);
            }
            Button full = CreateCompareButton(row, "\u5b8c\u6574", new Vector2(0f, 0f),
                new Color(0.7f, 0.6f, 0.85f, 0.95f));
            RectTransform fullRect = (RectTransform)full.transform;
            fullRect.anchorMin = new Vector2(1f, 0.5f);
            fullRect.anchorMax = new Vector2(1f, 0.5f);
            fullRect.pivot = new Vector2(1f, 0.5f);
            fullRect.sizeDelta = new Vector2(110f, 44f);
            fullRect.anchoredPosition = Vector2.zero;
            full.onClick.AddListener(() => DoInherit(source, target));
            Button terms = CreateCompareButton(row, "\u9009\u8bcd\u6761", new Vector2(0f, 0f),
                new Color(0.55f, 0.7f, 0.9f, 0.95f));
            RectTransform termsRect = (RectTransform)terms.transform;
            termsRect.anchorMin = new Vector2(1f, 0.5f);
            termsRect.anchorMax = new Vector2(1f, 0.5f);
            termsRect.pivot = new Vector2(1f, 0.5f);
            termsRect.sizeDelta = new Vector2(110f, 44f);
            termsRect.anchoredPosition = new Vector2(-120f, 0f);
            terms.onClick.AddListener(() => OpenTermInherit(source, target));
            top -= 0.1f;
        }

        private void OpenTermInherit(OfflineEquipmentInstance source, OfflineEquipmentInstance target)
        {
            CloseTermInherit();
            termSourceId = source.InstanceId;
            termTargetId = target.InstanceId;
            termInheritKeep.Clear();
            termInheritDialog = new GameObject("EquipmentTermInherit", typeof(RectTransform));
            termInheritDialog.transform.SetParent(transform, false);
            RectTransform root = (RectTransform)termInheritDialog.transform;
            root.anchorMin = Vector2.zero;
            root.anchorMax = Vector2.one;
            root.offsetMin = Vector2.zero;
            root.offsetMax = Vector2.zero;
            var blocker = new GameObject("TermBlocker", typeof(RectTransform), typeof(Image), typeof(Button));
            blocker.transform.SetParent(root, false);
            RectTransform blockerRect = (RectTransform)blocker.transform;
            blockerRect.anchorMin = Vector2.zero;
            blockerRect.anchorMax = Vector2.one;
            blockerRect.offsetMin = Vector2.zero;
            blockerRect.offsetMax = Vector2.zero;
            blocker.GetComponent<Image>().color = new Color(0f, 0f, 0f, 0.5f);
            blocker.GetComponent<Button>().onClick.AddListener(CloseTermInherit);
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            factory.Build(CharacterPanelNodeFactory.ReadRoot(detailTemplate), root, nodes, buttons);
            RectTransform content = nodes.Values.FirstOrDefault(value => value.name == "Content");
            Text title = nodes.Values.Select(value => value.GetComponent<Text>())
                .FirstOrDefault(text => text != null && text.name == "TitleText");
            if (title != null) title.text = "\u9009\u62e9\u7ee7\u627f\u8bcd\u6761";
            if (content == null) return;
            float top = 0.82f;
            for (int index = 0; index < (source.Terms?.Count ?? 0); index++)
            {
                if (top < 0.2f) break;
                int captured = index;
                OfflineEquipmentTerm term = source.Terms[index];
                string name = term != null && term.Type == 1
                    ? (progression.Catalog.Props.Get(term.PropertyType)?.Name ?? ("\u5c5e\u6027 " + term.PropertyType))
                    : "\u7279\u6b8a\u8bcd\u6761";
                var rowObject = new GameObject("TermRow", typeof(RectTransform));
                rowObject.transform.SetParent(content, false);
                RectTransform row = (RectTransform)rowObject.transform;
                row.anchorMin = new Vector2(0.08f, top);
                row.anchorMax = new Vector2(0.92f, top);
                row.sizeDelta = new Vector2(0f, 48f);
                if (CharacterPanelNodeFactory.UiFont != null)
                {
                    var labelObject = new GameObject("Text", typeof(RectTransform), typeof(Text));
                    labelObject.transform.SetParent(row, false);
                    RectTransform labelRect = (RectTransform)labelObject.transform;
                    labelRect.anchorMin = new Vector2(0f, 0f);
                    labelRect.anchorMax = new Vector2(0.8f, 1f);
                    labelRect.offsetMin = Vector2.zero;
                    labelRect.offsetMax = Vector2.zero;
                    Text label = labelObject.GetComponent<Text>();
                    label.font = CharacterPanelNodeFactory.UiFont;
                    label.fontSize = 20;
                    label.alignment = TextAnchor.MiddleLeft;
                    label.color = Color.white;
                    label.text = name;
                }
                var toggleObject = new GameObject("KeepToggle", typeof(RectTransform), typeof(Image), typeof(Toggle));
                toggleObject.transform.SetParent(row, false);
                RectTransform toggleRect = (RectTransform)toggleObject.transform;
                toggleRect.anchorMin = new Vector2(0.88f, 0.5f);
                toggleRect.anchorMax = new Vector2(0.88f, 0.5f);
                toggleRect.sizeDelta = new Vector2(36f, 36f);
                Toggle toggle = toggleObject.GetComponent<Toggle>();
                toggle.targetGraphic = toggleObject.GetComponent<Image>();
                toggle.onValueChanged.AddListener(value =>
                {
                    if (value) termInheritKeep.Add(captured); else termInheritKeep.Remove(captured);
                    RefreshTermInheritCost();
                });
                top -= 0.1f;
            }
            var costObject = new GameObject("TermCost", typeof(RectTransform));
            costObject.transform.SetParent(content, false);
            RectTransform costRect = (RectTransform)costObject.transform;
            costRect.anchorMin = new Vector2(0.08f, 0.16f);
            costRect.anchorMax = new Vector2(0.92f, 0.16f);
            costRect.sizeDelta = new Vector2(0f, 40f);
            termInheritCostText = costObject.AddComponent<Text>();
            termInheritCostText.font = CharacterPanelNodeFactory.UiFont;
            termInheritCostText.fontSize = 20;
            termInheritCostText.alignment = TextAnchor.MiddleCenter;
            termInheritCostText.color = new Color(1f, 0.85f, 0.5f);
            RefreshTermInheritCost();
            Button confirm = CreateCompareButton(content, "\u7ee7\u627f", new Vector2(-120f, 40f),
                new Color(0.7f, 0.6f, 0.85f, 0.95f));
            confirm.onClick.AddListener(DoTermInherit);
            Button close = CreateCompareButton(content, "\u5173\u95ed", new Vector2(120f, 40f),
                new Color(0.45f, 0.45f, 0.45f, 0.95f));
            close.onClick.AddListener(CloseTermInherit);
        }

        private void RefreshTermInheritCost()
        {
            if (termInheritCostText == null) return;
            IReadOnlyDictionary<int, long> cost = progression.InheritanceCost(termInheritKeep.Count);
            termInheritCostText.text = "\u9009 " + termInheritKeep.Count + " \u6761\uff0c\u6d88\u8017\uff1a"
                + (cost.Count == 0 ? "\u65e0" : string.Join("\u3001",
                    cost.Select(pair => ItemName(pair.Key) + " \u00d7" + pair.Value)));
        }

        private void DoTermInherit()
        {
            ProgressionResult result = progression.InheritEquipmentSelected(termSourceId, termTargetId,
                termInheritKeep, "character-equip-inherit-terms-" + Guid.NewGuid().ToString("N"));
            SetStatus(result.Message ?? result.Status.ToString());
            if (!result.IsApplied) return;
            CloseTermInherit();
            CloseInherit();
            CloseDetail();
            Changed?.Invoke();
            if (slotRoot != null) Refresh(slotRoot);
        }

        private void CloseTermInherit()
        {
            if (termInheritDialog != null) Destroy(termInheritDialog);
            termInheritDialog = null;
            termInheritCostText = null;
        }

        private void DoInherit(OfflineEquipmentInstance source, OfflineEquipmentInstance target)
        {
            ProgressionResult result = progression.InheritEquipment(source.InstanceId, target.InstanceId,
                "character-equip-inherit-" + Guid.NewGuid().ToString("N"));
            SetStatus(result.Message ?? result.Status.ToString());
            if (!result.IsApplied) return;
            CloseInherit();
            CloseDetail();
            Changed?.Invoke();
            if (slotRoot != null) Refresh(slotRoot);
        }

        private void CloseInherit()
        {
            if (termInheritDialog != null) Destroy(termInheritDialog);
            termInheritDialog = null;
            if (pieceDialog != null) Destroy(pieceDialog);
            pieceDialog = null;
            if (purifyDialog != null) Destroy(purifyDialog);
            purifyDialog = null;
            if (inheritDialog != null) Destroy(inheritDialog);
            inheritDialog = null;
        }

        private void OpenPurify(OfflineEquipmentInstance instance)
        {
            ClosePurify();
            purifyInstanceId = instance.InstanceId;
            purifyKeep.Clear();
            purifyDialog = new GameObject("EquipmentPurify", typeof(RectTransform));
            purifyDialog.transform.SetParent(transform, false);
            RectTransform root = (RectTransform)purifyDialog.transform;
            root.anchorMin = Vector2.zero;
            root.anchorMax = Vector2.one;
            root.offsetMin = Vector2.zero;
            root.offsetMax = Vector2.zero;
            var blocker = new GameObject("PurifyBlocker", typeof(RectTransform), typeof(Image), typeof(Button));
            blocker.transform.SetParent(root, false);
            RectTransform blockerRect = (RectTransform)blocker.transform;
            blockerRect.anchorMin = Vector2.zero;
            blockerRect.anchorMax = Vector2.one;
            blockerRect.offsetMin = Vector2.zero;
            blockerRect.offsetMax = Vector2.zero;
            blocker.GetComponent<Image>().color = new Color(0f, 0f, 0f, 0.5f);
            blocker.GetComponent<Button>().onClick.AddListener(ClosePurify);
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            factory.Build(CharacterPanelNodeFactory.ReadRoot(detailTemplate), root, nodes, buttons);
            RectTransform content = nodes.Values.FirstOrDefault(value => value.name == "Content");
            Text title = nodes.Values.Select(value => value.GetComponent<Text>())
                .FirstOrDefault(text => text != null && text.name == "TitleText");
            if (title != null) title.text = "\u8bcd\u6761\u7cbe\u70bc";
            if (content == null) return;
            float top = 0.82f;
            for (int index = 0; index < (instance.Terms?.Count ?? 0); index++)
            {
                if (top < 0.2f) break;
                int captured = index;
                OfflineEquipmentTerm term = instance.Terms[index];
                string name = term != null && term.Type == 1
                    ? (progression.Catalog.Props.Get(term.PropertyType)?.Name ?? ("\u5c5e\u6027 " + term.PropertyType))
                        + " \u00d7" + term.Factor.ToString("0.##", CultureInfo.InvariantCulture)
                    : "\u7279\u6b8a\u8bcd\u6761";
                var rowObject = new GameObject("PurifyTerm", typeof(RectTransform));
                rowObject.transform.SetParent(content, false);
                RectTransform row = (RectTransform)rowObject.transform;
                row.anchorMin = new Vector2(0.08f, top);
                row.anchorMax = new Vector2(0.92f, top);
                row.sizeDelta = new Vector2(0f, 52f);
                if (CharacterPanelNodeFactory.UiFont != null)
                {
                    var labelObject = new GameObject("Text", typeof(RectTransform), typeof(Text));
                    labelObject.transform.SetParent(row, false);
                    RectTransform labelRect = (RectTransform)labelObject.transform;
                    labelRect.anchorMin = new Vector2(0f, 0f);
                    labelRect.anchorMax = new Vector2(0.75f, 1f);
                    labelRect.offsetMin = Vector2.zero;
                    labelRect.offsetMax = Vector2.zero;
                    Text label = labelObject.GetComponent<Text>();
                    label.font = CharacterPanelNodeFactory.UiFont;
                    label.fontSize = 22;
                    label.alignment = TextAnchor.MiddleLeft;
                    label.color = Color.white;
                    label.text = "\u4fdd\u7559\uff1a" + name;
                }
                var toggleObject = new GameObject("KeepToggle", typeof(RectTransform), typeof(Image), typeof(Toggle));
                toggleObject.transform.SetParent(row, false);
                RectTransform toggleRect = (RectTransform)toggleObject.transform;
                toggleRect.anchorMin = new Vector2(0.85f, 0.5f);
                toggleRect.anchorMax = new Vector2(0.85f, 0.5f);
                toggleRect.sizeDelta = new Vector2(40f, 40f);
                Toggle toggle = toggleObject.GetComponent<Toggle>();
                toggle.targetGraphic = toggleObject.GetComponent<Image>();
                toggle.onValueChanged.AddListener(value =>
                {
                    if (value) purifyKeep.Add(captured); else purifyKeep.Remove(captured);
                    RefreshPurifyCost();
                });
                top -= 0.1f;
            }
            var costObject = new GameObject("PurifyCost", typeof(RectTransform));
            costObject.transform.SetParent(content, false);
            RectTransform costRect = (RectTransform)costObject.transform;
            costRect.anchorMin = new Vector2(0.08f, 0.16f);
            costRect.anchorMax = new Vector2(0.92f, 0.16f);
            costRect.sizeDelta = new Vector2(0f, 40f);
            purifyCostText = costObject.AddComponent<Text>();
            purifyCostText.font = CharacterPanelNodeFactory.UiFont;
            purifyCostText.fontSize = 20;
            purifyCostText.alignment = TextAnchor.MiddleCenter;
            purifyCostText.color = new Color(1f, 0.85f, 0.5f);
            RefreshPurifyCost();
            Button confirm = CreateCompareButton(content, "\u7cbe\u70bc", new Vector2(-120f, 40f),
                new Color(0.85f, 0.6f, 0.85f, 0.95f));
            confirm.onClick.AddListener(DoPurify);
            Button close = CreateCompareButton(content, "\u5173\u95ed", new Vector2(120f, 40f),
                new Color(0.45f, 0.45f, 0.45f, 0.95f));
            close.onClick.AddListener(ClosePurify);
        }

        private void RefreshPurifyCost()
        {
            if (purifyCostText == null) return;
            IReadOnlyDictionary<int, long> cost = progression.PurifyCost(purifyKeep.Count);
            purifyCostText.text = "\u4fdd\u7559 " + purifyKeep.Count + " \u6761\uff0c\u6d88\u8017\uff1a"
                + string.Join("\u3001", cost.Select(pair => ItemName(pair.Key) + " \u00d7" + pair.Value));
        }

        private void DoPurify()
        {
            ProgressionResult result = progression.PurifyEquipment(purifyInstanceId, purifyKeep,
                "character-equip-purify-" + Guid.NewGuid().ToString("N"));
            SetStatus(result.Message ?? result.Status.ToString());
            if (!result.IsApplied) return;
            ClosePurify();
            CloseDetail();
            Changed?.Invoke();
            if (slotRoot != null) Refresh(slotRoot);
        }

        private void ClosePurify()
        {
            if (termInheritDialog != null) Destroy(termInheritDialog);
            termInheritDialog = null;
            if (pieceDialog != null) Destroy(pieceDialog);
            pieceDialog = null;
            if (purifyDialog != null) Destroy(purifyDialog);
            purifyDialog = null;
            purifyCostText = null;
        }

        private void OpenPieceMerge()
        {
            ClosePieceMerge();
            pieceDialog = new GameObject("EquipmentPieceMerge", typeof(RectTransform));
            pieceDialog.transform.SetParent(transform, false);
            RectTransform root = (RectTransform)pieceDialog.transform;
            root.anchorMin = Vector2.zero;
            root.anchorMax = Vector2.one;
            root.offsetMin = Vector2.zero;
            root.offsetMax = Vector2.zero;
            var blocker = new GameObject("PieceBlocker", typeof(RectTransform), typeof(Image), typeof(Button));
            blocker.transform.SetParent(root, false);
            RectTransform blockerRect = (RectTransform)blocker.transform;
            blockerRect.anchorMin = Vector2.zero;
            blockerRect.anchorMax = Vector2.one;
            blockerRect.offsetMin = Vector2.zero;
            blockerRect.offsetMax = Vector2.zero;
            blocker.GetComponent<Image>().color = new Color(0f, 0f, 0f, 0.5f);
            blocker.GetComponent<Button>().onClick.AddListener(ClosePieceMerge);
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            factory.Build(CharacterPanelNodeFactory.ReadRoot(detailTemplate), root, nodes, buttons);
            pieceContent = nodes.Values.FirstOrDefault(value => value.name == "Content");
            Text title = nodes.Values.Select(value => value.GetComponent<Text>())
                .FirstOrDefault(text => text != null && text.name == "TitleText");
            if (title != null) title.text = "\u788e\u7247\u5408\u6210";
            if (pieceContent == null) return;
            ShowPieceList();
        }

        private void ShowPieceList()
        {
            ClearPieceContent();
            IReadOnlyList<int> pieces = progression.MergeableEquipmentPieces();
            float top = 0.84f;
            foreach (int pieceId in pieces)
            {
                if (top < 0.2f) break;
                int captured = pieceId;
                long owned = progression.Player.Inventory.Where(value => value.ItemId == pieceId)
                    .Sum(value => value.Count);
                AddGemRow(pieceContent, ItemName(pieceId) + "\uff08" + owned + "\uff09", "\u9009\u62e9",
                    ref top, () => ShowPieceCandidates(captured));
            }
            if (pieces.Count == 0)
                AddGemRow(pieceContent, "\u6ca1\u6709\u53ef\u5408\u6210\u7684\u88c5\u5907\u788e\u7247\u3002",
                    null, ref top, null);
            AddPieceClose();
        }

        private void ShowPieceCandidates(int pieceId)
        {
            ClearPieceContent();
            IReadOnlyList<int> candidates = progression.EquipmentMergeCandidates(pieceId);
            float top = 0.84f;
            foreach (int equipId in candidates)
            {
                if (top < 0.2f) break;
                int captured = equipId;
                AddGemRow(pieceContent, ItemName(equipId), "\u5408\u6210", ref top,
                    () => DoPieceMerge(pieceId, captured));
            }
            if (candidates.Count == 0)
                AddGemRow(pieceContent, "\u6ca1\u6709\u53ef\u9009\u7684\u88c5\u5907\u3002", null, ref top, null);
            AddGemRow(pieceContent, "\u8fd4\u56de", "\u8fd4\u56de", ref top, ShowPieceList);
            AddPieceClose();
        }

        private void AddPieceClose()
        {
            Button close = CreateCompareButton(pieceContent, "\u5173\u95ed", new Vector2(0f, 20f),
                new Color(0.45f, 0.45f, 0.45f, 0.95f));
            close.onClick.AddListener(ClosePieceMerge);
        }

        private void DoPieceMerge(int pieceId, int equipId)
        {
            ProgressionResult result = progression.MergeEquipmentPiece(pieceId, equipId);
            SetStatus(result.Message ?? result.Status.ToString());
            if (!result.IsApplied) return;
            ClosePieceMerge();
            CloseDetail();
            Changed?.Invoke();
            if (slotRoot != null) Refresh(slotRoot);
        }

        private void ClearPieceContent()
        {
            if (pieceContent == null) return;
            for (int i = pieceContent.childCount - 1; i >= 0; i--)
            {
                GameObject child = pieceContent.GetChild(i).gameObject;
                if (child.name == "Text") continue;
                Destroy(child);
            }
        }

        private void ClosePieceMerge()
        {
            if (pieceDialog != null) Destroy(pieceDialog);
            pieceDialog = null;
            pieceContent = null;
        }

        private void ToggleLock(OfflineEquipmentInstance instance)
        {
            ProgressionResult result = progression.SetEquipmentLocked(instance.InstanceId, !instance.Locked,
                "character-equip-lock-" + Guid.NewGuid().ToString("N"));
            SetStatus(result.Message ?? result.Status.ToString());
            if (!result.IsApplied) return;
            CloseDetail();
            Changed?.Invoke();
            if (slotRoot != null) Refresh(slotRoot);
        }

        private void Decompose(OfflineEquipmentInstance instance)
        {
            if (pendingDecomposeId != instance.InstanceId)
            {
                pendingDecomposeId = instance.InstanceId;
                SetStatus("再次点击分解以确认。");
                return;
            }
            ProgressionResult result = progression.DecomposeEquipment(instance.InstanceId,
                "character-equip-decompose-" + Guid.NewGuid().ToString("N"), out IReadOnlyDictionary<int, long> rewards);
            pendingDecomposeId = 0;
            SetStatus(result.IsApplied
                ? "分解完成：" + string.Join("、", rewards.Select(pair =>
                    ItemName(pair.Key) + " ×" + pair.Value.ToString("N0", CultureInfo.InvariantCulture)))
                : result.Message ?? result.Status.ToString());
            if (!result.IsApplied) return;
            CloseDetail();
            Changed?.Invoke();
            if (slotRoot != null) Refresh(slotRoot);
        }

        private void TakeOff(OfflineEquipmentInstance instance)
        {
            int position = OfflineEquipmentOperations.PositionForItem(equipment, instance.ItemId);
            ProgressionResult result = progression.TakeOffEquipped(position,
                "character-equip-takeoff-" + Guid.NewGuid().ToString("N"));
            SetStatus(result.Message ?? result.Status.ToString());
            if (!result.IsApplied) return;
            CloseDetail();
            Changed?.Invoke();
            if (slotRoot != null) Refresh(slotRoot);
        }

        private void SetStatus(string message)
        {
            LastMessage = message ?? string.Empty;
            if (statusText != null) statusText.text = LastMessage;
        }

        public void OpenWeaponPromotion() => OpenPromote(10); // Common.EquipPos.Weapon

        private void OpenPromote(int position)
        {
            if (equipment == null || position <= 0) return;
            ClosePromote();
            promotePosition = position;
            EquipmentUpgradeQuote quote = progression.QuoteEquipmentUpgrade(position);
            promoteDialog = new GameObject("EquipPromotePanel", typeof(RectTransform));
            promoteDialog.transform.SetParent(transform, false);
            RectTransform root = (RectTransform)promoteDialog.transform;
            root.anchorMin = Vector2.zero;
            root.anchorMax = Vector2.one;
            root.offsetMin = Vector2.zero;
            root.offsetMax = Vector2.zero;
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            factory.Build(CharacterPanelNodeFactory.ReadRoot(promoteTemplate), root, nodes, buttons);
            RectTransform middle = nodes.Values.FirstOrDefault(value => value.name == "MiddleGo");
            if (middle == null) return;
            var titleObject = new GameObject("PromoteTitle", typeof(RectTransform), typeof(Text));
            titleObject.transform.SetParent(middle, false);
            RectTransform titleRect = (RectTransform)titleObject.transform;
            titleRect.anchorMin = new Vector2(0f, 0.88f);
            titleRect.anchorMax = new Vector2(1f, 0.88f);
            titleRect.sizeDelta = new Vector2(0f, 50f);
            Text title = titleObject.GetComponent<Text>();
            title.font = CharacterPanelNodeFactory.UiFont;
            title.fontSize = 28;
            title.alignment = TextAnchor.MiddleCenter;
            title.color = Color.white;
            title.text = quote == null ? "装备强化"
                : "装备强化  Lv" + quote.CurrentLevel.ToString(CultureInfo.InvariantCulture)
                  + " → Lv" + quote.NextLevel.ToString(CultureInfo.InvariantCulture);
            float top = 0.78f;
            if (quote != null && !string.IsNullOrEmpty(quote.LimitKey))
            {
                AddPromoteLine(middle, LimitText(quote), ref top, new Color(1f, 0.6f, 0.55f));
            }
            if (quote?.Cost != null)
            {
                foreach (KeyValuePair<int, long> cost in quote.Cost)
                {
                    long owned = progression.Player.Inventory.Where(value => value.ItemId == cost.Key)
                        .Sum(value => value.Count);
                    bool enough = owned >= cost.Value;
                    AddPromoteLine(middle, ItemName(cost.Key) + "：" + owned.ToString("N0",
                        CultureInfo.InvariantCulture) + "/" + cost.Value.ToString("N0", CultureInfo.InvariantCulture),
                        ref top, enough ? Color.white : new Color(1f, 0.6f, 0.55f));
                }
            }
            Button upgrade = CreateCompareButton(middle, "强化", new Vector2(-140f, 30f),
                new Color(0.86f, 0.55f, 0.3f, 0.95f));
            upgrade.onClick.AddListener(DoUpgrade);
            Button close = CreateCompareButton(middle, "关闭", new Vector2(140f, 30f),
                new Color(0.45f, 0.45f, 0.45f, 0.95f));
            close.onClick.AddListener(ClosePromote);
        }

        private void AddTermLine(RectTransform parent, string value, ref float top)
        {
            if (top < 0.08f) return;
            RectTransform row = factory.Build(CharacterPanelNodeFactory.ReadRoot(propRowTemplate), parent,
                new Dictionary<string, RectTransform>(StringComparer.Ordinal),
                new Dictionary<string, Button>(StringComparer.Ordinal));
            row.name = "EquipDetailTerm";
            row.anchorMin = new Vector2(0.08f, top);
            row.anchorMax = new Vector2(0.92f, top);
            row.sizeDelta = new Vector2(0f, 40f);
            Text label = row.GetComponentsInChildren<Text>(true).FirstOrDefault(text => text.name == "Key");
            Text valueText = row.GetComponentsInChildren<Text>(true).FirstOrDefault(text => text.name == "Text");
            if (label != null) label.text = "\u8bcd\u6761";
            if (valueText != null) valueText.text = value;
            top -= 0.05f;
        }

        private void AddPromoteLine(RectTransform parent, string value, ref float top, Color color)
        {
            var line = new GameObject("PromoteLine", typeof(RectTransform), typeof(Text));
            line.transform.SetParent(parent, false);
            RectTransform rect = (RectTransform)line.transform;
            rect.anchorMin = new Vector2(0.08f, top);
            rect.anchorMax = new Vector2(0.92f, top);
            rect.sizeDelta = new Vector2(0f, 40f);
            Text text = line.GetComponent<Text>();
            text.font = CharacterPanelNodeFactory.UiFont;
            text.fontSize = 24;
            text.alignment = TextAnchor.MiddleCenter;
            text.color = color;
            text.text = value;
            top -= 0.09f;
        }

        private string LimitText(EquipmentUpgradeQuote quote)
        {
            switch (quote.LimitKey)
            {
                case "ui_equip_not_equipped": return "该部位尚未穿戴装备。";
                case "function_limit_subrank": return "需要位阶 " + quote.LimitValue;
                case "function_limit_level": return "需要等级 " + quote.LimitValue;
                case "function_limit_bless_level": return "需要赐福等级 " + quote.LimitValue;
                case "EquipPromotePanel.MaxSubRankLevel": return "其他部位等级不足。";
                case "EquipPromotePanel.LimitGapLevel": return "与最低部位等级差超过限制。";
                case "PlayerUseItemContent.Max": return "已达到上限。";
                default: return quote.LimitKey;
            }
        }

        private void DoUpgrade()
        {
            ProgressionResult result = progression.UpgradeEquipment(promotePosition,
                "character-equip-upgrade-" + promotePosition.ToString(CultureInfo.InvariantCulture) + "-"
                + Guid.NewGuid().ToString("N"));
            LastMessage = result.Message ?? result.Status.ToString();
            if (!result.IsApplied) return;
            ClosePromote();
            CloseDetail();
            Changed?.Invoke();
            if (slotRoot != null) Refresh(slotRoot);
        }

        private void ClosePromote()
        {
            if (promoteDialog != null) Destroy(promoteDialog);
            promoteDialog = null;
        }

        private void CloseDetail()
        {
            pendingDecomposeId = 0;
            if (detailDialog != null) Destroy(detailDialog);
            detailDialog = null;
        }

        private void SelectCandidate(long instanceId)
        {
            OfflineEquippedSlot equipped = progression.Player.Equipment.Equipped
                .FirstOrDefault(value => value.Position == selectedPosition);
            if (equipped != null && equipped.InstanceId != instanceId)
                ShowCompare(equipped.InstanceId, instanceId);
            else
                Wear(instanceId);
        }

        private void ShowCompare(long currentId, long candidateId)
        {
            if (compareDialog != null) Destroy(compareDialog);
            OfflinePlayerProgress player = progression.Player;
            OfflineEquipmentInstance current = player.Equipment.Instances
                .FirstOrDefault(value => value.InstanceId == currentId);
            OfflineEquipmentInstance candidate = player.Equipment.Instances
                .FirstOrDefault(value => value.InstanceId == candidateId);
            if (current == null || candidate == null) return;
            compareInstanceId = candidateId;
            compareDialog = new GameObject("CharacterPanelEquipComparePanel", typeof(RectTransform));
            compareDialog.transform.SetParent(transform, false);
            RectTransform root = (RectTransform)compareDialog.transform;
            root.anchorMin = Vector2.zero;
            root.anchorMax = Vector2.one;
            root.offsetMin = Vector2.zero;
            root.offsetMax = Vector2.zero;
            var nodes = new Dictionary<string, RectTransform>(StringComparer.Ordinal);
            var buttons = new Dictionary<string, Button>(StringComparer.Ordinal);
            factory.Build(CharacterPanelNodeFactory.ReadRoot(compareTemplate), root, nodes, buttons);
            RectTransform compareSlot = nodes.Values.FirstOrDefault(value => value.name == "CompareSlot");
            RectTransform content = nodes.Values.FirstOrDefault(value => value.name == "Content");
            var panels = compareSlot == null ? new List<RectTransform>()
                : compareSlot.Cast<Transform>().Select(value => (RectTransform)value).ToList();
            string[] labels = { "当前", "更换" };
            for (int i = 0; i < panels.Count && i < 2; i++)
            {
                OfflineEquipmentInstance instance = i == 0 ? current : candidate;
                FillComparePanel(panels[i], instance, labels[i]);
            }
            if (content != null)
            {
                Button confirm = CreateCompareButton(content, "确定", new Vector2(-150f, 60f),
                    new Color(0.86f, 0.55f, 0.3f, 0.95f));
                confirm.onClick.AddListener(() => Wear(compareInstanceId));
                Button cancel = CreateCompareButton(content, "取消", new Vector2(150f, 60f),
                    new Color(0.45f, 0.45f, 0.45f, 0.95f));
                cancel.onClick.AddListener(() =>
                {
                    if (compareDialog != null) Destroy(compareDialog);
                    compareDialog = null;
                });
            }
        }

        private void FillComparePanel(RectTransform panel, OfflineEquipmentInstance instance, string label)
        {
            for (int i = panel.childCount - 1; i >= 0; i--)
                if (panel.GetChild(i).name.StartsWith("Compare", StringComparison.Ordinal))
                    Destroy(panel.GetChild(i).gameObject);
            GameObject icon = BuildItemIcon(instance, panel);
            if (icon != null)
            {
                icon.name = "CompareIcon";
                RectTransform iconRect = (RectTransform)icon.transform;
                iconRect.anchorMin = new Vector2(0.5f, 0.62f);
                iconRect.anchorMax = new Vector2(0.5f, 0.62f);
                iconRect.sizeDelta = new Vector2(180f, 180f);
                iconRect.anchoredPosition = Vector2.zero;
            }
            var labelObject = new GameObject("CompareName", typeof(RectTransform), typeof(Text));
            labelObject.transform.SetParent(panel, false);
            RectTransform labelRect = (RectTransform)labelObject.transform;
            labelRect.anchorMin = new Vector2(0f, 0.5f);
            labelRect.anchorMax = new Vector2(1f, 0.5f);
            labelRect.sizeDelta = new Vector2(0f, 40f);
            Text text = labelObject.GetComponent<Text>();
            text.font = CharacterPanelNodeFactory.UiFont;
            text.fontSize = 24;
            text.alignment = TextAnchor.MiddleCenter;
            text.color = Color.white;
            text.text = label + "：" + ItemName(instance.ItemId);
            var scoreObject = new GameObject("CompareScore", typeof(RectTransform), typeof(Text));
            scoreObject.transform.SetParent(panel, false);
            RectTransform scoreRect = (RectTransform)scoreObject.transform;
            scoreRect.anchorMin = new Vector2(0f, 0.44f);
            scoreRect.anchorMax = new Vector2(1f, 0.44f);
            scoreRect.sizeDelta = new Vector2(0f, 40f);
            Text score = scoreObject.GetComponent<Text>();
            score.font = CharacterPanelNodeFactory.UiFont;
            score.fontSize = 22;
            score.alignment = TextAnchor.MiddleCenter;
            score.color = new Color(1f, 0.85f, 0.5f);
            score.text = "评分：" + ItemScore(progression.Player, instance)
                .ToString(CultureInfo.InvariantCulture);
        }

        private Button CreateCompareButton(RectTransform parent, string label, Vector2 position, Color color)
        {
            var buttonObject = new GameObject("Compare" + label, typeof(RectTransform), typeof(Image), typeof(Button));
            buttonObject.transform.SetParent(parent, false);
            RectTransform rect = (RectTransform)buttonObject.transform;
            rect.anchorMin = new Vector2(0.5f, 0f);
            rect.anchorMax = new Vector2(0.5f, 0f);
            rect.pivot = new Vector2(0.5f, 0f);
            rect.sizeDelta = new Vector2(240f, 76f);
            rect.anchoredPosition = position;
            buttonObject.GetComponent<Image>().color = color;
            var textObject = new GameObject("Text", typeof(RectTransform), typeof(Text));
            textObject.transform.SetParent(buttonObject.transform, false);
            RectTransform textRect = (RectTransform)textObject.transform;
            textRect.anchorMin = Vector2.zero;
            textRect.anchorMax = Vector2.one;
            textRect.offsetMin = Vector2.zero;
            textRect.offsetMax = Vector2.zero;
            Text text = textObject.GetComponent<Text>();
            text.font = CharacterPanelNodeFactory.UiFont;
            text.fontSize = 26;
            text.alignment = TextAnchor.MiddleCenter;
            text.color = Color.white;
            text.text = label;
            return buttonObject.GetComponent<Button>();
        }

        private string ItemName(int itemId)
        {
            Dictionary<string, object> item = progression.Catalog.FindItem(itemId);
            return item == null ? itemId.ToString(CultureInfo.InvariantCulture)
                : Convert.ToString(item["Name"], CultureInfo.InvariantCulture);
        }

        private static Transform FindDeep(Transform parent, string name)
        {
            foreach (Transform child in parent)
            {
                if (child.name == name) return child;
                Transform found = FindDeep(child, name);
                if (found != null) return found;
            }
            return null;
        }

        private static int Integer(Dictionary<string, object> row, string key)
        {
            return row.TryGetValue(key, out object value)
                ? Convert.ToInt32(value, CultureInfo.InvariantCulture) : 0;
        }
    }
}
