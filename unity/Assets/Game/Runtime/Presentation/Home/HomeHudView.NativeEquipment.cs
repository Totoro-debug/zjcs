using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using TMPro;
using UnityEngine;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.EquipmentUI;
using Zjcs.Offline.Home;
using Zjcs.Offline.HomeExperienceUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.EquipmentUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureDetailUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        private NativeEquipmentServices nativeEquipment;
        private void BindNativeEquipment()
        {
            nativeEquipment?.Dispose();
            // Adopt the migrated native service range for the complete initial
            // preparation. Advanced equipment remains with its owning module
            // until its source agents and operation windows are migrated too.
            if (!host.InitialNativeEquipmentFlowActive) { nativeEquipment = null; return; }
            nativeEquipment = new NativeEquipmentServices(this, characterRuntime.Progression, characterRoot);
            characterRoot.GetComponent<Zjcs.Presentation.Character.OfficialCharacterPanelView>()
                .BindNativeEquipment(nativeEquipment.Windows);
        }
        private void ReleaseNativeEquipment()
        { nativeEquipment?.Dispose(); nativeEquipment = null; }

        private sealed class NativeEquipmentServices : IEquipmentCompareServices, IEquipmentDetailServices,
            IEquipmentPropertyServices, IEquipmentIconServices, IEquipmentGemServices, IEquipmentSuitServices,
            IItemDetailBindings, IItemDetailQualityBindings, IProfessionItemIconContext, IProfessionItemPlayer,
            ITreasureItemShareServices, IEquipmentNewItemMarks, IDisposable
        {
            private readonly HomeHudView view;
            private readonly OfflineCharacterProgressionService progression;
            private readonly OfflineEquipmentDetailData data;
            private readonly OfflineEquipmentPlayerState player;
            private readonly EquipmentIconAssets assets;
            private readonly OfflineHomeBedAwards canonical;
            private readonly OfflinePartnerLocalizationService language;
            private readonly OfflineTreasureDetailConfiguration palette;
            private readonly OfflineProfessionImageCatalog localImages;
            private readonly IProfessionImageResourceLoader images;
            private readonly ItemIconAttachmentManager attachments;
            private readonly Func<int, int> seasonForRank;
            private readonly HashSet<CharacterPanelEquipListPanelItem> marks = new HashSet<CharacterPanelEquipListPanelItem>();
            private readonly Dictionary<int, ItemDetailDefinition> definitions = new Dictionary<int, ItemDetailDefinition>();
            private readonly HashSet<int> sourceFreeItems;
            private bool dirtyMarks, released;
            private OfficialEquipmentCatalog Catalog => progression.EquipmentCatalog;
            public OfflineEquipmentWindows Windows { get; }

            public NativeEquipmentServices(HomeHudView view, OfflineCharacterProgressionService progression, GameObject character)
            {
                this.view = view; this.progression = progression;
                if (view.nativeCurrencyWindows == null) throw new InvalidOperationException("The formal popup host is unavailable.");
                assets = EquipmentIconAssets.LoadDefault();
                canonical = view.GetBedAwards();
                canonical.BindRewardItems(progression.Player.Equipment.Instances.Select(item => item.ItemId));
                language = new OfflinePartnerLocalizationService(UnityEngine.Resources.Load<TextAsset>("Equipment/UI/list-texts"),
                    UnityEngine.Resources.Load<TextAsset>("Equipment/UI/detail-texts"));
                var colorData = UnityEngine.Resources.Load<TextAsset>("Treasure/treasure-detail");
                if (!colorData || string.IsNullOrEmpty(JsonUtility.FromJson<SourceHeader>(colorData.text)?.Manifest))
                    throw new InvalidOperationException("The current shared quality palette is unavailable.");
                palette = new OfflineTreasureDetailConfiguration(colorData);
                var sourceData = UnityEngine.Resources.Load<TextAsset>("Equipment/initial-item-sources");
                var sourceCatalog = sourceData ? JsonUtility.FromJson<InitialItemSources>(sourceData.text) : null;
                if (string.IsNullOrEmpty(sourceCatalog?.Manifest) || sourceCatalog.Items == null
                    || sourceCatalog.Items.Any(row => row == null || row.SourceTypes == null || row.SourceTypes.Length != 0)
                    || sourceCatalog.Items.Select(row => row.ItemId).Distinct().Count() != sourceCatalog.Items.Length)
                    throw new InvalidOperationException("Verified initial equipment source-agent results are unavailable.");
                sourceFreeItems = new HashSet<int>(sourceCatalog.Items.Select(row => row.ItemId));
                var current = UnityEngine.Resources.Load<OfflineProfessionImageCatalog>("Equipment/DetailImages");
                var rewards = UnityEngine.Resources.Load<OfflineProfessionImageCatalog>("Home/InitialMainlineRewardImages");
                if (!current || !rewards) throw new InvalidOperationException("Current equipment image bindings are unavailable.");
                localImages = ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();
                localImages.Entries = current.Entries.Concat(rewards.Entries).Concat(assets.AttachmentAssets.Select(row =>
                    new OfflineProfessionImageCatalog.Entry { Path = "Equipment/Attachment/" + row.Type,
                        AssetGuid = row.AssetGuid, Asset = row.Prefab }))
                    .GroupBy(row => row.Path).Select(group => group.First()).GroupBy(row => row.AssetGuid).Select(group => group.First()).ToArray();
                images = new OfflineEquipmentImageResources(new OfflineProfessionImageResourceLoader(localImages),
                    canonical.Images, ProfessionPropertyBindings.Required.Resources);
                attachments = new ItemIconAttachmentManager(images, () => assets.Attachments, new GAction());
                var tables = OfflineHomeExperienceConfiguration.LoadDefault().CreateTables();
                seasonForRank = rank => tables.AstrologicalSeasonConfigParser.GetSeasonByRank((Zjcs.Official.HomeExperienceRules.Rank)rank);
                ulong identity = checked((ulong)progression.Player.CharacterProperties.LocalActorIdentities.PlayerId);
                data = new OfflineEquipmentDetailData(progression, id => canonical.GetItemInfo(id), identity);
                player = new OfflineEquipmentPlayerState(progression, data, identity,
                    () => view.nativePlayerServices.PlanesRank, seasonForRank, GemLimited);
                Windows = character.AddComponent<OfflineEquipmentWindows>();
                Windows.Released += ReleaseResources;
                Windows.Initialize(new OfflineEquipmentWindowContext {
                    Native = new OfflineEquipmentNativeBindings { Items = this, Icons = this, Attachments = attachments,
                        Details = this, Compare = this, Properties = this, Gems = this, Suits = this, RedDots = player,
                        ItemDetails = this, PropertyText = ProfessionPropertyBindings.Required,
                        PlayerUi = view.host.PartnerGiftBindings, Windows = view.nativeCurrencyWindows,
                        StoryNodes = view.host.NativeStorageStoryNodes, IsHome = () => !view.host.IsBattlePresentationActive,
                        Localize = Text, Font = () => OfflineHomeHudAssets.LoadDefault().defaultFont,
                        Sound = canonical, BindCommon = BindAuxiliary },
                    Progression = progression, Data = data, Player = player, Windows = view.nativeCurrencyWindows,
                    IconAssets = assets, NewItems = this, Images = images, PostSound = view.PostPartnerPromptSound,
                    Changed = () => { view.host.RefreshLocalCharacterBindings(); view.characterRuntime.Refresh(); } });
            }
            [Serializable] private sealed class SourceHeader { public string Manifest; }
            [Serializable] private sealed class InitialItemSources { public string Manifest; public InitialItemSource[] Items; }
            [Serializable] private sealed class InitialItemSource { public int ItemId; public int[] SourceTypes; }
            private void BindAuxiliary(GameObject root)
            {
                foreach (var share in root.GetComponentsInChildren<ShareItemBtn>(true)) share.Configure(this);
                foreach (var guard in root.GetComponentsInChildren<ItemDetailGmTools>(true)) guard.BindReleaseActor(false, false);
                foreach (var addition in root.GetComponentsInChildren<OutputAdditionDetailButton>(true))
                    addition.BindNoOutputGroup(new ItemDetailDefinition { HasOutputAdditionGroup = false });
            }

            public IEquipmentIconPlayer Player => player;
            public IEquipPropDataProvider MainPlayerProvider => player;
            public int PlanesRank => view.nativePlayerServices.PlanesRank;
            public int CurrentFightGameId => 0;
            public IEquipmentIconItem Item(ulong index) => data.Item(index);
            public long EquipScore(IEquipmentIconItem item) => player.EquipScore(item);
            public void Wear(int position, ulong index, int gameId, Action succeeded)
            {
                ulong previous = player.TryGetEquip(position, out var worn) ? worn.ItemIndex : 0;
                var result = progression.WearEquipment(Catalog, checked((long)index), "equipment-native-wear-" + Guid.NewGuid().ToString("N"));
                if (!result.IsApplied) throw new InvalidOperationException(result.Message ?? result.Status.ToString());
                view.host.RefreshLocalCharacterBindings();
                Windows.NotifyWear(position, previous, index);
                succeeded();
            }
            public void SetEquipLocked(ulong index, bool locked, Action<object, int> completed)
            {
                var result = progression.SetEquipmentLocked(checked((long)index), locked, "equipment-native-lock-" + Guid.NewGuid().ToString("N"));
                if (!result.IsApplied) throw new InvalidOperationException(result.Message ?? result.Status.ToString());
                player.NotifyLock(index, locked); completed(null, 0);
            }
            public void SystemMessage(string key) => view.Notify(Text(key));
            public void Close(GameObject window) => view.nativeCurrencyWindows.Close(window);
            public EquipmentDetailInfo EquipInfo(int id) => data.Info(id);
            public EquipmentParam EquipParam(IEquipmentIconItem item) => data.Parameters(item);
            public EquipmentParam PreviewParam(EquipmentDetailInfo info) => data.Preview(info);
            public int FinalEquipLevel(EquipmentDetailInfo info, int level, int parameter) => OfflineEquipmentDetailData.FinalLevel(info, level, parameter);
            public int MaxEquipBaseLevel(int subRank)
            {
                int rank = progression.Catalog.RankOfSubRank(subRank);
                return Catalog.Rows("system_level_limit").Where(row => progression.Catalog.RankOfSubRank(Int(row, "SubRank")) == rank
                    && Int(row, "EquipBlessLevel") == 0).Select(row => Int(row, "EquipLevel")).DefaultIfEmpty(0).Max();
            }
            public long EquipScore(PlayerEquipPropContext context, IEquipPropDataProvider provider, int upgradeLevel,
                List<int> gems, bool compareMainPlayer, out long blessScore)
            {
                if (!ReferenceEquals(provider, player)) throw Missing("foreign equipment property provider");
                return player.EquipScore(context.EquipItemData, out blessScore);
            }
            public object Compact(long value) => CultureNumberArg.Compact(value);
            public bool EquipPurifyLimited => view.host.Rules.IsFunctionLimited(131);
            public bool CanPurify(IEquipmentIconItem item) => throw Missing("equipment purification quote");
            public bool IsEquipInPurify(ulong index) => throw Missing("equipment purification state");
            public bool HasItem(ulong index) => data.Instance(index) != null;
            public bool AppendAppearanceLimited => view.host.Rules.IsFunctionLimited(47);
            public long Amount(int itemId) => GetItemAmount(itemId);
            public string Text(string key) => language.TryGetText(key, out var value) ? value
                : palette.ContainsText(key) ? palette.TextValue(key) : canonical.Text(key);
            public string Format(string key, params object[] arguments) => string.Format(Text(key), arguments ?? Array.Empty<object>());
            public string ItemName(int itemId) => Text(GetItemNameKey(itemId));
            public string SeasonNameByRank(int rank) => view.nativePlayerServices.GetSeasonNameByRank(rank);
            public string SuitName(int suitId) => Text(SuitNameKey(suitId));
            public string SuitNameKey(int suitId) => "equip_suit_" + suitId;
            public string EquipBlessPropEffectDescription(int rank) => throw Missing("equipment blessing introduction");
            public string SeasonLevelUneffectDescription(int rank) => throw Missing("equipment season introduction");
            private sealed class EntryLink : IProfessionHyperLinkHandler
            {
                private readonly int id; private string parameter;
                public EntryLink(int id) => this.id = id;
                public void SetParamByStr(string value) => parameter = value;
                public void OnClick() => throw Missing("equipment entry popup " + id + ":" + parameter);
            }
            public IProfessionHyperLinkHandler EntryHandler(int id) => new EntryLink(id);
            public void InitIntroduction(Component button, string titleKey, IReadOnlyList<string> content) => throw Missing("equipment introduction window");
            public void InitShare(Component button, IEquipmentIconItem item)
            { if (button) ((ShareItemBtn)button).Init(item); }
            public void OpenPromote(EquipDetailDialog owner, IEquipmentIconItem item, int position, int rank, bool worn) => throw Missing("equipment promotion window");
            public void PopupAppearanceTip(EquipDetailDialog owner, string description, Vector3 anchor, Vector2 pivot, Vector2 offset) => throw Missing("equipment appearance tooltip");

            public int MaxUpgradeLevel => Convert.ToInt32(((Dictionary<string, object>)Catalog.GameSettings)["PlayerEquipMaxUpgradeLevel"]);
            public EquipmentPropertyValue MainProperty(PlayerEquipPropContext context, int upgrade) => data.Main(context, upgrade);
            public EquipmentPropertyValue SecondaryProperty(PlayerEquipPropContext context, int upgrade) => data.Secondary(context, upgrade);
            public EquipmentPropertyValue OtherProperty(PlayerEquipValueContext context) => data.Normal(context);
            public EquipmentSpecialDescription SpecialDescription(PlayerEquipValueContext context, SpecialPropSystemType system, PropState state, string format) => throw Missing("equipment special-property description");
            public IEquipmentIconItem CreateContextItem(PlayerEquipPropContext context) => throw Missing("equipment preview item projection");
            public GameObject InstantiateUi(GameObject prefab, Transform parent) => Windows.InstantiateUi(prefab, parent);
            public bool ItemExists(int id) => Catalog.Find("item", id) != null;
            public (int minimum, int maximumExclusive) OtherPropertyCountRange(EquipmentDetailInfo info) => data.OtherPropertyCountRange(info);
            public IReadOnlyList<KeyValuePair<int, int>> SuitAttributes(int suitId)
            {
                var row = Catalog.Rows("equip_suit").First(value => Int(value, "SuitId") == suitId);
                return ((Dictionary<string, object>)row["SuitAttributes"]).Select(pair => new KeyValuePair<int, int>(int.Parse(pair.Key), Convert.ToInt32(pair.Value))).ToList();
            }
            public EquipmentPropBase SuitProperty(int suitId, int threshold) => throw Missing("equipment suit property projection");
            public void PopupSuit(EquipSuitPropsGroupUI owner, PlayerEquipPropContext context, int suitId, IReadOnlyList<int> ids, bool match, int rank) => throw Missing("equipment suit tooltip");

            public int EquipInlayCountLimit => Convert.ToInt32(((Dictionary<string, object>)Catalog.GameSettings)["EquipInlayCountLimit"]);
            public int PositionForItemType(int type) => Catalog.Rows("equip_type").Where(row => Int(row, "ItemType") == type).Select(row => Int(row, "EquipPos")).FirstOrDefault();
            public int CanEquip(int profession, int type, int position) => player.CanEquip(profession, type, position);
            public EquipmentIconGemInfo GemInfo(int id) => new EquipmentIconGemInfo { GemType = Int(Catalog.Find("gem", id), "GemType") };
            public string InlaidIconPath(int position) => "UI/Common/Summary_Atlas/Img_Equiptype_" + (Zjcs.Official.HomeHudUI.EquipPos)position;
            private static readonly string[] GemKinds = { "Pojun", "Tanlang", "Qisha", "Wuqu", "Ziwei", "Lianzhen", "Tianfu", "Wenqu", "Taiyang", "Taiyin" };
            public string MiniGemIconPath(int type) => "UI/ItemGemEquip/ItemGem_" + GemKinds[type];
            IProfessionAssetOperation<Sprite> IEquipmentIconServices.LoadSprite(string path) => images.LoadAsset<Sprite>(path);
            public ItemIconMiniGem InstantiateMiniGem(GameObject prefab, Transform parent) => Windows.InstantiateUi(prefab, parent).GetComponent<ItemIconMiniGem>();
            private bool GemLimited(int index, int position, int rank)
            {
                if (view.host.Rules.IsFunctionLimited(20)) return true;
                var site = Catalog.Rows("equip_inlay_site").FirstOrDefault(row => Int(row, "EquipPos") == position && Int(row, "Index") == index);
                if (site == null) return true;
                var condition = Catalog.Find("conditions", Int(site, "CondtionId"));
                if (condition == null) throw new InvalidOperationException("Original gem-site condition is absent.");
                var configuration = OfficialCurrentHomeRuleAssetCatalog.LoadDefault();
                var rules = configuration.CreateConditions(view.host.PartnerCatalog.Conditions);
                return !rules.IsMet((Dictionary<string, object>)condition["Condition"],
                    new OfflineHomeConditionPlayer(configuration, () => view.host.Profile.Save, view.host.HasFurnitureForSkin));
            }

            public IProfessionImageResourceLoader Resources => images;
            public EquipmentGemDefinition Gem(int id)
            {
                var gem = Catalog.Find("gem", id); var item = Catalog.Find("item", id);
                return new EquipmentGemDefinition { ClassId = id, ItemRank = Int(item, "LimitRank"), Rank = Int(item, "Rank"),
                    PropId = Int(gem, "PropId"), PropType = (ProfessionPropertyType)Int(gem, "PropType"),
                    Icon = (string)item["RawIcon"], IsSpecialProp = Int(gem, "SpecialPropId") > 0 };
            }
            string IEquipmentGemServices.Text(string key, params object[] arguments) => Format(key, arguments);
            public string ItemNameKey(int id) => GetItemNameKey(id);
            public string PropertyName(ProfessionPropertyType type) => Text("PropType." + type);
            public long PropertyValue(int propId, int level, ProfessionPropertyType type) => Catalog.PropertyValue(propId, level, (int)type);
            public object DisplayPropertyValue(ProfessionPropertyType type, long value) => ProfessionPropertyLanguage.FormatPropString(type, value);
            public object SpecialPropertyDescription(int itemId) => throw Missing("special gem description");
            public void PopupRankMismatch(PlayerGemBlessPropItem owner, string key) => throw Missing("gem rank tooltip");
            public void PopupBless(PlayerGemBlessPropItem owner, int rank, string description, bool effect) => throw Missing("gem blessing tooltip");
            public int Profession => player.Profession;
            public bool TryGetSuitEquips(int suitId, out IReadOnlyList<int> ids)
            {
                ids = Catalog.Rows("equip").Where(row => row.TryGetValue("SuitId", out var raw) && raw is Dictionary<string, object> map && map.ContainsKey(suitId.ToString(CultureInfo.InvariantCulture)))
                    .Select(row => Int(row, "ClassId")).ToArray();
                return ids.Count > 0;
            }
            EquipmentSuitMemberInfo IEquipmentSuitServices.EquipInfo(int id)
            {
                var equip = Catalog.Find("equip", id); var item = Catalog.Find("item", id);
                var type = Catalog.Rows("equip_type").First(row => Int(row, "ItemType") == Int(item, "ItemType"));
                return new EquipmentSuitMemberInfo { ClassId = id, Level = Int(equip, "Level"), Position = Int(type, "EquipPos"),
                    ItemType = Int(item, "ItemType"), Professions = ((List<object>)type["Professions"]).Select(value => Convert.ToInt32(value)).ToArray() };
            }
            public event Action<Vector2> GlobalPointerDown { add => throw Missing("equipment suit pointer context"); remove { } }
            public bool ClickInside(RectTransform rect, Vector2 point) => RectTransformUtility.RectangleContainsScreenPoint(rect, point, view.canvas.worldCamera);

            public IProfessionItemIconContext Items => this;
            public ItemDetailDefinition Detail(int id)
            {
                if (definitions.TryGetValue(id, out var value)) return value;
                var row = Catalog.Find("item", id) ?? throw new InvalidOperationException("Unknown equipment item detail.");
                value = new ItemDetailDefinition { Info = GetItemInfo(id), NameKey = GetItemNameKey(id),
                    TypeKey = "ItemType." + (Zjcs.Official.HomeAwardUI.ItemType)Int(row, "ItemType"),
                    DescriptionKey = "item_" + id + "_desc", FunctionDescriptionKey = "item_" + id + "_func_desc",
                    ShowPlayerItemCount = Convert.ToBoolean(row["ShowPlayerItemCount"]), ShowUseDetail = Convert.ToBoolean(row["ShowUseDetail"]) };
                definitions.Add(id, value); return value;
            }
            public bool ContainsText(string key) => language.ContainsKey(key);
            public Sprite LoadSprite(string path)
            { using var operation = images.LoadAsset<Sprite>(path); return operation.Result ? operation.Result : throw new InvalidOperationException("Original equipment sprite is unbound: " + path); }
            public Sprite QualityBackground(Quality quality, bool small) => LoadSprite("UI/ItemDetailDialog/Img" + quality + "_PopUps" + (small ? "_Small" : ""));
            public Color QualityTextColor(Quality quality) => palette.QualityTextColor(quality);
            public void SetQualityText(WorldMultiLanguageText text, Quality quality)
            {
                text.SetKey("Quality." + quality);
                var color = palette.QualityColor(quality);
                var gradient = text.GetComponent<Zjcs.Official.World.NativeLabelUI.TMPColorGradient>();
                if (color.EnableGradient != 0) { if (gradient) { gradient.enabled = true; gradient.SetGradientColor(color.GradientColor.Value()); } }
                else { if (gradient) gradient.enabled = false; text.Color = color.Color; }
            }
            public IReadOnlyList<ItemDetailSource> Sources(int itemId) => sourceFreeItems.Contains(itemId)
                ? Array.Empty<ItemDetailSource>() : throw Missing("equipment item-source analysis " + itemId);
            public ItemIconConfig Config => assets.ItemConfig;
            public Object GrayConfig => canonical.GrayConfig;
            public IProfessionItemColors Colors => canonical.Colors;
            IProfessionItemPlayer IProfessionItemIconContext.Player => this;
            public IProfessionItemInfo GetItemInfo(int id) => Catalog.Find("equip", id) != null ? data.Info(id).ItemInfo : canonical.GetItemInfo(id);
            public object CultureText(string key) => new CultureTextArg(Text(key), Array.Empty<object>(), false);
            public string GetItemNameKey(int id) => "item_" + id + "_name";
            public bool TryGetSourceData(int id, out IReadOnlyList<IProfessionItemSource> sources)
            {
                if (!sourceFreeItems.Contains(id)) throw Missing("equipment item-source indicators " + id);
                sources = null; return false;
            }
            public bool CanMerge(int id, bool recursion)
            {
                if (Catalog.Find("item_piece_merge", id) == null && Catalog.Find("equip_piece_merge", id) == null) return false;
                throw Missing("equipment piece merge query");
            }
            public object GetLocationInfos(int id) => sourceFreeItems.Contains(id)
                ? null : throw Missing("equipment map source locations " + id);
            public void SetUIGray(Object config, GameObject target, bool gray) => canonical.SetUIGray(config, target, gray);
            public void SetSoundSwitch(ProfessionItemSoundSwitch value, GameObject emitter) => canonical.SetSoundSwitch(value, emitter);
            public GameObject Instantiate(GameObject prefab, Transform parent, EUIInstantiateFlag flag = EUIInstantiateFlag.All)
            {
                var root = Windows.InstantiateUi(prefab, parent);
                if ((flag & EUIInstantiateFlag.Position) != 0) root.transform.localPosition = Vector3.zero;
                if ((flag & EUIInstantiateFlag.Rotation) != 0) root.transform.localRotation = Quaternion.identity;
                if ((flag & EUIInstantiateFlag.Scale) != 0) root.transform.localScale = Vector3.one;
                return root;
            }
            public void InstantiateAsync(string prefab, Transform parent, Action<GameObject> callback) => throw Missing("equipment asynchronous icon effect");
            public void PopupInfoDialog(IProfessionItemData item, IWindowOperator owner, long required, Action<GameObject> callback)
            { Windows.OpenDetail(checked((long)((IEquipmentIconItem)item).ItemIndex)); }
            public void PopupInfoDialog(IProfessionItemInfo info, IWindowOperator owner, long required, Action<GameObject> callback) => throw Missing("equipment preview popup");
            public long GetItemAmount(int id) => Catalog.Find("equip", id) != null
                ? progression.Player.Equipment.Instances.LongCount(item => item.ItemId == id) : canonical.GetItemAmount(id);
            public event Action<IProfessionItemData, long, object> OnItemCountUpdate;
            public bool CanGetItemFromMapLocation(object location) => throw Missing("equipment map acquisition");
            // Shared single-player policy excludes real-player chat and sharing.
            public bool CanShare => false;
            public bool IsLocalItem(IProfessionItemData item) => item is IEquipmentIconItem equipment && equipment.PlayerId == player.Id;
            public void ShareItem(IProfessionItemData item, int snapshotType) => throw new InvalidOperationException("Real-player chat is outside the offline scope.");
            public void Register(CharacterPanelEquipListPanelItem item) { marks.Add(item); dirtyMarks = true; }
            public void Unregister(CharacterPanelEquipListPanelItem item) => marks.Remove(item);
            public void Remove(ulong index) { progression.RemoveNewEquipmentItem(checked((long)index)); dirtyMarks = true; }
            public void Refresh(CharacterPanelEquipListPanelItem item) => dirtyMarks = true;
            public bool IsCabinetWithdrawal(ulong index) => false; // No AwardSourceData was supplied by this local transport.
            public void Flush()
            {
                if (!dirtyMarks) return; dirtyMarks = false;
                marks.RemoveWhere(item => !item);
                var rows = marks.Where(item => item.ItemIcon).ToArray();
                foreach (var row in rows) row.BeforeNewItemUpdate();
                foreach (long index in progression.NewEquipmentItemIndices())
                    if (data.Instance(checked((ulong)index)) != null)
                        foreach (var row in rows) row.OnNewItemUpdate(data.Item(checked((ulong)index)));
                foreach (var row in rows) row.AfterNewItemUpdate();
            }
            public void Dispose() { if (Windows) Windows.Dispose(); else ReleaseResources(); }
            private void ReleaseResources()
            {
                if (released) return; released = true;
                attachments.Dispose(); Object.Destroy(localImages);
                if (Windows) Object.Destroy(Windows);
            }
            private static int Int(Dictionary<string, object> row, string key)
                => row != null && row.TryGetValue(key, out var value) ? Convert.ToInt32(value, CultureInfo.InvariantCulture) : 0;
            private static NotSupportedException Missing(string feature)
                => new NotSupportedException("Bind the formal original " + feature + " before using this equipment branch.");
        }
    }
}
