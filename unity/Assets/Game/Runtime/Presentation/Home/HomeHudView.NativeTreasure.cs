using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeTaskUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.HomePlayerInfoUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureDetailUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureTaskRules;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.ItemFilterListUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        private NativeTreasureOwner nativeTreasure;

        public void ShowTreasure()
        {
            CloseDialog();
            if (nativeTreasure == null) nativeTreasure = new NativeTreasureOwner(this);
            nativeTreasure.Open();
        }

        // The city owns the complete family and its pools. Ordinary window
        // closure keeps the owner reusable; scene teardown waits for every hide.
        private sealed class NativeTreasureOwner : IDisposable, ITreasureItemShareServices
        {
            readonly HomeHudView ui;
            readonly HomeFeatureRuntime home;
            readonly OfflineTreasureCatalog rules;
            readonly OfflineTreasureDetailConfiguration config;
            readonly OfflineTreasurePropertyCatalog tables;
            readonly OfflineTreasurePropertyPlayer player;
            readonly OfflineTreasureIconServices icons;
            readonly OfflineTreasurePanelAttachments attachments;
            readonly OfflineTreasureIconFactory iconFactory;
            readonly OfflineTreasurePieceServices pieces;
            readonly OfflineTreasurePieceDialogServices pieceDialogs;
            readonly OfflineTreasurePanelServices lists;
            readonly OfflineTreasureSlotsPanelServices slotServices;
            readonly OfflineTreasureAchievementTipServices giftTips;
            readonly OfflineHomeTaskRewardIcons rewardPool;
            readonly OfflineHomeTaskItemAssets rewardAssets;
            readonly TextAsset rewardData;
            readonly OfflineProfessionImageCatalog rewardImages, imageCatalog;
            readonly OfflineProfessionImageResourceLoader images;
            readonly OfflineProfessionSoundHost sound;
            readonly OfflineTreasureWindowView collection;
            readonly OfflineTreasureWindowGroup family;
            readonly OfflineNativeItemDetailWindows itemWindows;
            readonly OfflineNativeItemDetails itemDetails;
            readonly OfflineTreasureWindowContext context;
            readonly OfflineTreasureItemSourceBindings sources;
            readonly Dictionary<string, string> words;
            readonly IProfessionPropertyBindings properties;
            readonly IHomePlayerInfoBindings info;
            readonly OfflineItemSourceCatalog sourceCatalog;
            readonly OfflineItemSourceMapTables sourceMaps;
            readonly Func<string, object[], string> previousFormatter, formatter;
            bool disposing, released;
            float nextSync;

            public NativeTreasureOwner(HomeHudView ui)
            {
                this.ui = ui; home = ui.host;
                try {
                    var profile = home.Profile;
                    var tips = home.TreasureTips;
                    var slots = tips.Slots;
                    rules = OfflineTreasureCatalog.Load();
                    var detail = OfflineTreasureDetailAssets.LoadDefault();
                    var promote = OfflineTreasurePromoteAssets.LoadDefault();
                    var assets = OfflineHomeTreasureAssets.LoadDefault();
                    rewardAssets = assets.CreateRewardItems(out rewardData, out rewardImages);
                    var plans = OfflineBattlePlanUiCatalog.LoadDefault();
                    sourceCatalog = OfflineItemSourceCatalog.LoadTreasures();
                    sourceMaps = home.CreateWorkbenchMapSources();
                    words = new OfflineTreasureDetailConfiguration(detail.Configuration).Texts.ToDictionary(row => row.Key, row => row.Value);
                    foreach (var row in detail.Suit.Texts) words[row.Key] = row.Value;
                    foreach (var row in promote.Texts) words[row.Key] = row.Value;
                    foreach (var asset in Resources.LoadAll<OfflineTreasureSlotsAssets>("Treasure"))
                        foreach (var row in asset.Texts) words[row.Key] = row.Value;
                    foreach (var row in plans.Texts) words[row.Key] = row.Value;
                    foreach (var row in ((JObject)JObject.Parse(rewardData.text)["texts"]).Properties()) words[row.Name] = (string)row.Value;
                    foreach (var row in sourceCatalog.Texts) words[row.Key] = row.Value;
                    home.HomeLocalization.AddTexts(words);
                    previousFormatter = ItemFilterListText.Formatter;
                    formatter = (key, args) => home.HomeLocalization.GetTextFormated(key, home.HomeLocalization.CurrentLanguage, args);
                    ItemFilterListText.Formatter = formatter;
                    config = new OfflineTreasureDetailConfiguration(detail.Configuration, words);
                    imageCatalog = ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();
                    imageCatalog.Entries = detail.Images.Entries.Concat(promote.Images.Entries).Concat(rewardImages.Entries)
                        .GroupBy(row => row.Path).Select(rows => rows.First()).GroupBy(row => row.AssetGuid).Select(rows => rows.First()).ToArray();
                    images = new OfflineProfessionImageResourceLoader(imageCatalog);
                    sound = home.gameObject.AddComponent<OfflineProfessionSoundHost>(); sound.Bind(assets.Audio, installAsGlobal: false);
                    var sharedProperties = ProfessionPropertyBindings.Required;
                    properties = new OfflineProfessionPropertyBindings(detail.PropertyConfiguration, images, home.HomeLocalization,
                        sharedProperties.PopupEntryDetail, sharedProperties.PopupBless);
                    info = ui.nativePlayerServices;
                    tables = OfflineTreasurePropertyCatalog.LoadDefault();
                    var tasks = OfflineTreasureTaskCatalog.LoadDefault();
                    var taskPlayer = new OfflineTreasureTaskPlayer(() => profile.Save.Player);
                    player = new OfflineTreasurePropertyPlayer(profile, slots, item => tasks.GetCurrentCount(item.ClassId, taskPlayer));
                    icons = new OfflineTreasureIconServices(profile, tips, slots, ReadItem, home.PartnerGiftBindings.TipDotSystem,
                        () => tables.GetMaxTreasureBaseLevel(profile.Save.Player.SubRank),
                        ((IPartnerTreasureIconServices)ui).SetUIGray, Failed,
                        location => sourceMaps.CanGetItemFromMapLocation((Zjcs.Official.ItemSources.ItemSourceMapLocationData)location));
                    sources = home.CreateTreasureItemSourceBindings(NavigateSource,
                        (key, args) => Message(home.HomeLocalization.GetTextFormated(key, home.HomeLocalization.CurrentLanguage, args)));
                    attachments = new OfflineTreasurePanelAttachments(home.PartnerGiftBindings.AttachmentManager);
                    collection = home.gameObject.AddComponent<OfflineTreasureWindowView>();
                    collection.Released += TryRelease;
                    family = new OfflineTreasureWindowGroup(home, ui.nativeCurrencyWindows, Detail, Promote);
                    family.Changed += TryRelease;
                    itemWindows = new OfflineNativeItemDetailWindows(ui.nativeCurrencyWindows);
                    itemWindows.Changed += TryRelease;
                    itemDetails = new OfflineNativeItemDetails("Treasure/workbench-item-details",
                        Items(itemWindows.Instantiate, ReadItem), images, itemWindows.Instantiate,
                        ui.nativeCurrencyWindows.Close, Text);
                    var items = Items((prefab, parent) => collection.Instantiate(prefab, parent), ReadItem);
                    var rewards = Items((prefab, parent) => collection.Instantiate(prefab, parent), rewardAssets.Item);
                    rewardPool = new OfflineHomeTaskRewardIcons(ui.canvas.transform, rewards, ui.nativeCurrencyFonts,
                        ui.PostPartnerPromptSound, itemAssets: rewardAssets, sound: sound);
                    var rewardIcons = new OfflineHomeAchievementRewardIcons(rewardPool);
                    pieces = new OfflineTreasurePieceServices(profile, tips.Cultivation, rules, config, icons);
                    pieceDialogs = new OfflineTreasurePieceDialogServices(tips.Cultivation, rules, config, profile, icons,
                        ui.nativeCurrencyCatalog.ItemId(PlayerItemType.Money), CultivationFailed);
                    lists = new OfflineTreasurePanelServices(profile, rules, icons, collection.Instantiate);
                    iconFactory = new OfflineTreasureIconFactory(items, icons, attachments, Text,
                        () => OfflineHomeHudAssets.LoadDefault().defaultFont, sound);
                    var names = new OfflineTreasurePlanNameService(profile, OfflineTreasureSlotCatalog.LoadDefault().MaxPlanCount, plans.NameMaximum(0));
                    var planServices = new OfflineTreasurePlanWidgetServices(profile, slots, names, plans, 0,
                        () => home.Rules.IsFunctionLimited(1016), () => false,
                        (owner, key, accepted) => ui.nativeCurrencyWindows.PopupConfirm(OfficialPartnerConfirmAssetCatalog.LoadDefault().Prefab,
                            Text, dialog => dialog.Init(key, null, accepted)),
                        (code, args) => Message(home.HomeLocalization.GetTextFormated(code.ToString(), home.HomeLocalization.CurrentLanguage, args)),
                        Message, Failed);
                    slotServices = new OfflineTreasureSlotsPanelServices(icons, planServices,
                        new OfflineTreasurePlanRequests(slots, Failed), slots, iconFactory, rules.Settings.TreasureSlotPropAddRate);
                    var window = new OfflineTreasureWindowServices(slots, icons, tips, rules);
                    var sets = new OfflineTreasureSetServices(tips.Cultivation, icons, id => config.GetItem(id)?.ItemType == 306,
                        CultivationFailed, root => root.GetComponent<TreasurePieceDialog>().ShowBtns());
                    var gifts = new OfflineTreasureGiftService(profile, OfflineTreasureGiftCatalog.LoadDefault(), rules);
                    var giftConfig = JObject.Parse(Resources.Load<TextAsset>("PetGacha/score-reward-ui").text);
                    var giftSource = new OfflineTreasureAchievementPanelSource(gifts, (int)giftConfig["panelShowCount"],
                        () => home.Rules.IsFunctionLimited(136), giftConfig["sameTypeAchievementTypes"].Values<int>(),
                        rewardIcons.GetIcon, rewardIcons.RecycleIcon, Message, result => Failed(result.Transaction));
                    var hintConfig = JObject.Parse(Resources.Load<TextAsset>("Home/pet-achievement-hints").text);
                    giftTips = new OfflineTreasureAchievementTipServices(giftSource, gifts,
                        hintConfig["groupedAchievementIds"].Values<int>(), hintConfig["showAllTypes"].Values<int>());
                    context = new OfflineTreasureWindowContext {
                        Windows = ui.nativeCurrencyWindows, Window = window, CollectionTips = window, Slots = slotServices,
                        Lists = lists, Sets = sets, Pieces = pieces, Achievements = giftSource, AchievementTips = giftTips,
                        Items = items, Player = home.TreasureWindowPlayer, Attachments = attachments, Common = home.PartnerGiftBindings,
                        Moderation = new OfflinePartnerContentModeration(ui), Images = images, Sound = sound,
                        Font = OfflineHomeHudAssets.LoadDefault().defaultFont, Localize = Text, PostSound = ui.PostPartnerPromptSound,
                        BindNativeTree = Bind,
                        CreateElements = tab => new OfflineTreasureElementTabServices(profile, tips, slots, icons, tables, lists, tab,
                            properties, type => CharacterPropFormula.Raw(home.HomeIncomeProperties().OutOfFightBattleProps, type),
                            function => home.Rules.IsFunctionLimited((int)function), () => false,
                            element => Text("ElementType." + (Zjcs.Official.TreasureSlots.ElementType)element), words.ContainsKey,
                            Error, ui.ShowTreasureGacha, CultivationFailed)
                    };
                } catch { Dispose(); throw; }
            }

            string Text(string key) => words.TryGetValue(key, out var value) ? value : key;
            void Message(string message) => ui.ShowNativeSystemMessage(message);
            void Error(int code) => Message(Text(code.ToString()));
            void Failed(ProgressionResult result) => Message(result.Message);
            void CultivationFailed(TreasureCultivationResult result) => Message(result.Message);
            IProfessionItemInfo ReadItem(int id) => (IProfessionItemInfo)config.GetItem(id)
                ?? (itemDetails != null && itemDetails.ItemIds.Contains(id) ? itemDetails.Detail(id).Info
                    : home.PartnerGiftBindings.GetItemInfo(id));
            void Bind(GameObject root)
            {
                home.PartnerTipDots.BindNativeTree(root); home.BindHomeTipNativeTree(root);
                foreach (var tip in root.GetComponentsInChildren<TreasurePlayerRedDotItemBase>(true)) tip.ConfigureTreasure(icons);
                foreach (var button in root.GetComponentsInChildren<HomeIntroductionPopBtn>(true)) button.Configure(info);
            }
            OfflineSceneItemIconContext Items(Func<GameObject, Transform, GameObject> instantiate, Func<int, IProfessionItemInfo> read)
                => new OfflineSceneItemIconContext(home.PartnerGiftBindings, rewardAssets.IconConfig, icons, read,
                    (prefab, parent, flags) => instantiate(prefab, parent),
                    (item, owner, required, ready) => PopupItem(item.Info, owner, required, ready),
                    (item, owner, required, ready) => PopupItem(item, owner, required, ready)) {
                        ItemNameKey = id => "item_" + id + "_name",
                        Gray = ((IPartnerTreasureIconServices)ui).SetUIGray,
                        LocationInfos = id => itemDetails != null && itemDetails.ItemIds.Contains(id)
                            ? sourceMaps.GetLocationInfos(id) : home.PartnerGiftBindings.GetLocationInfos(id),
                        SourceData = id => sourceCatalog.ItemIds.Contains(id)
                            ? sourceCatalog.GetSources(id).Select(row => (IProfessionItemSource)new IconSource(row)).ToArray()
                            : itemDetails != null && itemDetails.ItemIds.Contains(id)
                                ? itemDetails.SourceRows(id).Select(row => (IProfessionItemSource)new IconSource(id, (ItemSourceType)row.Type)).ToArray() : null
                    };
            sealed class IconSource : IProfessionItemSource
            {
                public IconSource(OfflineItemSourceCatalog.Entry entry) : this(entry.ItemId, (ItemSourceType)(int)entry.Type) { }
                public IconSource(int itemId, ItemSourceType sourceType) { ItemId = itemId; SourceType = sourceType; }
                public ItemSourceType SourceType { get; }
                public int ItemId { get; }
            }
            void PopupItem(IProfessionItemInfo item, IWindowOperator owner, long required, Action<GameObject> ready)
            {
                var definition = config.GetItem(item.ClassId);
                if (definition?.ItemType == 306) family.OpenPiece(item.ClassId, false, required, ready);
                else if (definition?.ItemType == 305) family.OpenDetail(item.ClassId, initialized: ready);
                else if (itemWindows.TryOpen(itemDetails, item.ClassId, owner, required, ready)) { }
                else Message("暂无法查看该物品详情");
            }
            OfflineTreasureDetailWindowContext Detail(OfflineTreasureDetailWindowView view)
            {
                var tips = home.TreasureTips;
                var items = Items(view.Instantiate, ReadItem);
                return new OfflineTreasureDetailWindowContext {
                    Configuration = config, Properties = properties, Images = images, Windows = ui.nativeCurrencyWindows,
                    Sound = sound, Common = home.PartnerGiftBindings, Pieces = pieceDialogs, Sharing = this,
                    Font = OfflineHomeHudAssets.LoadDefault().defaultFont, BindNativeTree = Bind, PostSound = ui.PostPartnerPromptSound,
                    ItemDetails = new OfflineTreasureItemDetailBindings(config, tips.Cultivation, items, images,
                        sources.Sources, view.Instantiate, ui.nativeCurrencyWindows.Close),
                    PopupTreasure = (id, flag) => family.OpenDetail(id, flag), PopupPiece = (id, flag) => family.OpenPiece(id, flag),
                    CreateServices = suits => new OfflineTreasureDetailServices(tables, player, icons, tips.Cultivation, tips.Slots,
                        rules, config, suits, () => home.TreasureCurrentSeason, () => info.PlanesRank,
                        rank => string.Format(config.TextValue("ui_blessing_player_level_tip_2"), info.GetSeasonNameByRank(rank)),
                        ui.nativeCurrencyWindows.Close, (parent, item, complete) => family.OpenPromote(item, complete), Error, CultivationFailed)
                };
            }
            OfflineTreasurePromoteWindowContext Promote(OfflineTreasurePromoteWindowView view)
            {
                var tips = home.TreasureTips;
                return new OfflineTreasurePromoteWindowContext {
                    Configuration = config, Properties = properties, Images = images, Items = Items(view.Instantiate, ReadItem),
                    Attachments = home.PartnerGiftBindings.AttachmentManager, Icons = icons,
                    Pages = new OfflineTreasurePageServices(tips.Slots, icons), CommonUseItem = home.PartnerGiftBindings,
                    Windows = ui.nativeCurrencyWindows, CurrencyCatalog = ui.nativeCurrencyCatalog, CurrencyPlayer = ui.nativeCurrencyPlayer,
                    Sound = sound, Font = OfflineHomeHudAssets.LoadDefault().defaultFont, BindNativeTree = Bind, PostSound = ui.PostPartnerPromptSound,
                    CreateServices = owner => new OfflineTreasurePromoteServices(home.Profile, tips, tips.Slots, rules,
                        config, tables, player, icons, images, owner.Materials, owner.UseItemBindings, ui.nativeCurrencyWindows,
                        () => home.TreasureCurrentSeason, Error, Failed, CultivationFailed, owner.PopupAwakeMaterials,
                        owner.InstantiateMaterialRow, Message, owner.ScheduleResponse)
                };
            }
            void NavigateSource(OfflineItemSourceNavigation data)
            {
                if (data.Type == OfflineItemSourceNavigateType.ChestGachaPanel) {
                    if (data.ElementType != 0) {
                        if (home.OpenTreasureGachaFromElementItemSource(data.SourceItemId, data.ElementType, _ => ui.ShowTreasure()) == null)
                            Message("暂无法前往该来源");
                        return;
                    }
                    if (home.TreasureGacha == null || (data.ChestGachaId != 0 && home.TreasureGachaCatalog.SeriesInfo(data.ChestGachaId) == null)) {
                        Message("暂无法前往该来源"); return;
                    }
                    if (data.ChestGachaId != 0) {
                        var result = home.TreasureGacha.SelectSourceSeries(data.ChestGachaId,
                            DateTimeOffset.Now.ToUnixTimeSeconds(), "treasure-source:" + Guid.NewGuid().ToString("N"));
                        if (!result.IsApplied && result.Code != TreasureGachaResultCode.Unchanged) { Message(result.Message); return; }
                    }
                    ui.ShowTreasureGachaFromItemSource(data.SourceItemId, data.ChestGachaId, 0, _ => ui.ShowTreasure());
                }
                else if (data.Type == OfflineItemSourceNavigateType.NavigateKey && data.NavigateKey == "ArenaPanel") {
                    Close(); ui.OpenArena();
                }
                else Message("暂无法前往该来源");
            }
            public void Open()
            {
                if (disposing) throw new ObjectDisposedException(nameof(NativeTreasureOwner));
                icons.Synchronize(); giftTips.Synchronize();
                if (!collection.Content) collection.Open(context);
            }
            public void Close() { collection.Close(); family.CloseAll(); itemWindows.CloseAll(); }
            public void Tick()
            {
                if (disposing || (!collection.Content && family.Count == 0 && itemWindows.Count == 0) || Time.unscaledTime < nextSync) return;
                nextSync = Time.unscaledTime + .2f;
                icons.Synchronize(); giftTips.Synchronize();
            }
            public bool CanShare => false;
            public bool IsLocalItem(IProfessionItemData item) => item != null && ReferenceEquals(icons.GetItemById(item.Id), item);
            public void ShareItem(IProfessionItemData item, int snapshotType) => throw new NotSupportedException("World chat is disabled by the offline policy.");
            public void Dispose() { if (disposing) return; disposing = true; collection?.Close(); family?.Dispose(); itemWindows?.Dispose(); TryRelease(); }
            void TryRelease()
            {
                if (!disposing || released || (collection && collection.Content) || (family?.Count ?? 0) != 0 || (itemWindows?.Count ?? 0) != 0) return;
                released = true;
                if (ReferenceEquals(ItemFilterListText.Formatter, formatter)) ItemFilterListText.Formatter = previousFormatter;
                if (collection) collection.Released -= TryRelease;
                if (family != null) family.Changed -= TryRelease;
                if (itemWindows != null) itemWindows.Changed -= TryRelease;
                giftTips?.Dispose(); slotServices?.Dispose(); lists?.Dispose(); pieces?.Dispose(); pieceDialogs?.Dispose();
                rewardPool?.Dispose(); iconFactory?.Dispose(); attachments?.Dispose(); icons?.Dispose();
                Object.Destroy(collection); Object.Destroy(sound); Object.Destroy(imageCatalog);
                Object.Destroy(rewardAssets); Object.Destroy(rewardImages); Object.Destroy(rewardData);
            }
        }
    }
}
