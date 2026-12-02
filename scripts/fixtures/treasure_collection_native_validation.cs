using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeTaskUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.ItemFilterListUI;
using Zjcs.Official.HomePetGachaUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Presentation.Home;
using Object = UnityEngine.Object;

public static partial class TreasureDetailNativeValidation
{
    sealed class CollectionModeration : IWorldContentModerationServices
    {
        public event Action<HashSet<long>> DisabledUpdated { add {} remove {} }
        public bool CheckDisabled(int type) => false;
        public void ShowError(int error) => throw new InvalidOperationException("Unexpected moderation click: " + error);
    }
    static IEnumerator CheckNativeCollection(OfflineMainlineProgressSession profile, ProfileSlotCatalog profiles, string slot,
        OfflineTreasureCatalog rules, OfflineTreasureTipService tips, OfflineTreasureSlotService slots,
        OfflineTreasureIconServices icons, OfflineTreasureDetailConfiguration config, OfflineHomeCurrencyWindows windows,
        OfflineHomeCurrencyWindowBindings common, string saveFile)
    {
        var homeAssets = OfflineHomeTreasureAssets.LoadDefault();
        var rewardAssets = homeAssets.CreateRewardItems(out var rewardData, out var rewardImages);
        var sound = new GameObject("Complete original treasure window sound").AddComponent<OfflineProfessionSoundHost>();
        sound.Bind(homeAssets.Audio);
        Require(homeAssets.Audio.Events.All(row => row.Clip && row.Clip.samples > 0), "Every whole-window event resolves to the original decoded PCM.");
        var planCatalog = OfflineBattlePlanUiCatalog.LoadDefault();
        var words = config.Texts.ToDictionary(row => row.Key, row => row.Value);
        foreach (var asset in Resources.LoadAll<OfflineTreasureSlotsAssets>("Treasure"))
            foreach (var row in asset.Texts) words[row.Key] = row.Value;
        foreach (var row in planCatalog.Texts) words[row.Key] = row.Value;
        foreach (var row in ((JObject)JObject.Parse(rewardData.text)["texts"]).Properties()) words[row.Name] = (string)row.Value;
        string Localize(string key) => words.TryGetValue(key, out var value) ? value : key;
        var locale = new OfflinePartnerLocalizationService(new TextAsset(new JObject {
            ["texts"] = new JArray(words.Select(row => new JObject { ["key"] = row.Key, ["text"] = row.Value })) }.ToString()));
        LanguageManager.Initialize(locale);
        var detail = OfflineTreasureDetailAssets.LoadDefault();
        var images = new OfflineProfessionImageResourceLoader(detail.Images);
        var properties = new OfflineProfessionPropertyBindings(detail.PropertyConfiguration, images, locale,
            (owner,path,name,description,x) => throw new InvalidOperationException("Unexpected entry tooltip in the collection flow."),
            (owner,rank,description,effect,disabled,season) => {});
        using var propertyScope = new OfflineProfessionPropertyScope(properties);
        var previousFormatter = ItemFilterListText.Formatter;
        ItemFilterListText.Formatter = (key,args) => locale.GetTextFormated(key, locale.CurrentLanguage, args);
        using var attachments = new OfflineTreasurePanelAttachments(Field<ItemIconAttachmentManager>(home.PartnerGiftBindings, "attachments"));
        var view = home.gameObject.AddComponent<OfflineTreasureWindowView>();
        var itemContext = new OfflineSceneItemIconContext(home.PartnerGiftBindings, rewardAssets.IconConfig, icons, config.GetItem,
            (prefab,parent,flags) => view.Instantiate(prefab,parent),
            (item,owner,required,ready) => throw new InvalidOperationException("Unexpected collection detail navigation."),
            (item,owner,required,ready) => throw new InvalidOperationException("Unexpected collection info navigation."));
        var rewardContext = new OfflineSceneItemIconContext(home.PartnerGiftBindings, rewardAssets.IconConfig, icons, rewardAssets.Item,
            (prefab,parent,flags) => view.Instantiate(prefab,parent),
            (item,owner,required,ready) => throw new InvalidOperationException("Unexpected gift-data tooltip."),
            (item,owner,required,ready) => throw new InvalidOperationException("Unexpected gift-info tooltip."));
        using var rewardPool = new OfflineHomeTaskRewardIcons(common.Canvas.transform, rewardContext, fonts, common.PostSound,
            itemAssets: rewardAssets, sound: sound);
        var rewardIcons = new OfflineHomeAchievementRewardIcons(rewardPool);
        using var pieces = new OfflineTreasurePieceServices(profile, tips.Cultivation, rules, config, icons);
        using var lists = new OfflineTreasurePanelServices(profile, rules, icons, view.Instantiate);
        using var iconFactory = new OfflineTreasureIconFactory(itemContext, icons, attachments, Localize,
            () => OfflineHomeHudAssets.LoadDefault().defaultFont, sound);
        var names = new OfflineTreasurePlanNameService(profile, OfflineTreasureSlotCatalog.LoadDefault().MaxPlanCount, planCatalog.NameMaximum(0));
        var plans = new OfflineTreasurePlanWidgetServices(profile, slots, names, planCatalog, 0,
            () => home.Rules.IsFunctionLimited(1016), () => false,
            (owner,key,accepted) => throw new InvalidOperationException("Unexpected plan confirmation."),
            (error,args) => throw new InvalidOperationException("Unexpected plan error: " + error),
            message => throw new InvalidOperationException(message), result => throw new InvalidOperationException(result.Message));
        var requests = new OfflineTreasurePlanRequests(slots, result => throw new InvalidOperationException(result.Message));
        using var slotServices = new OfflineTreasureSlotsPanelServices(icons, plans, requests, slots, iconFactory, rules.Settings.TreasureSlotPropAddRate);
        var windowServices = new OfflineTreasureWindowServices(slots, icons, tips, rules);
        var sets = new OfflineTreasureSetServices(tips.Cultivation, icons, id => config.GetItem(id).ItemType == 306,
            result => throw new InvalidOperationException(result.Message), root => throw new InvalidOperationException("Unexpected fragment navigation."));
        var giftService = new OfflineTreasureGiftService(profile, OfflineTreasureGiftCatalog.LoadDefault(), rules);
        var achievementConfig = JObject.Parse(Resources.Load<TextAsset>("PetGacha/score-reward-ui").text);
        var gifts = new OfflineTreasureAchievementPanelSource(giftService, (int)achievementConfig["panelShowCount"],
            () => home.Rules.IsFunctionLimited(136), achievementConfig["sameTypeAchievementTypes"].Values<int>(),
            rewardIcons.GetIcon, rewardIcons.RecycleIcon, message => throw new InvalidOperationException(message),
            result => throw new InvalidOperationException(result.Transaction.Message));
        var hintConfig = JObject.Parse(Resources.Load<TextAsset>("Home/pet-achievement-hints").text);
        using var giftTips = new OfflineTreasureAchievementTipServices(gifts, giftService,
            hintConfig["groupedAchievementIds"].Values<int>(), hintConfig["showAllTypes"].Values<int>());
        var context = new OfflineTreasureWindowContext {
            Windows = windows, Window = windowServices, CollectionTips = windowServices, Slots = slotServices,
            Lists = lists, Sets = sets, Pieces = pieces, Achievements = gifts, AchievementTips = giftTips, Items = itemContext,
            Player = (IHomePlayerUiServices)Field<object>(home,"storage"),
            Attachments = attachments, Common = home.PartnerGiftBindings, Moderation = new CollectionModeration(),
            Images = images, Sound = sound, Font = OfflineHomeHudAssets.LoadDefault().defaultFont,
            Localize = Localize, PostSound = common.PostSound,
            BindNativeTree = root => {
                home.PartnerTipDots.BindNativeTree(root); home.BindHomeTipNativeTree(root);
                foreach(var effect in root.GetComponentsInChildren<WorldTabAnimatorTransition>(true))
                    Require(effect.Anim&&effect.Anim.runtimeAnimatorController,"Every original tab animation has its authored runtime controller: "+effect.name);
                foreach(var linker in root.GetComponentsInChildren<TipDotNodeLinker>(true)) {
                    var key=linker.ConfiguredNodeKey;
                    if(key.IsValid())Require(linker.Controller!=null&&linker.TipDotSystem!=null,"Every original graph selector is bound to the actual shared home graph owner: "+key.GraphName);
                }
            },
            CreateElements = tab => new OfflineTreasureElementTabServices(profile, tips, slots, icons,
                OfflineTreasurePropertyCatalog.LoadDefault(), lists, tab, properties,
                type => CharacterPropFormula.Raw(home.HomeIncomeProperties().OutOfFightBattleProps, type),
                function => home.Rules.IsFunctionLimited((int)function), () => false,
                element => Localize("ElementType." + (Zjcs.Official.TreasureSlots.ElementType)element), words.ContainsKey,
                error => throw new InvalidOperationException("Unexpected element error: " + error),
                () => throw new InvalidOperationException("Unexpected gacha navigation."), result => throw new InvalidOperationException(result.Message))
        };
        byte[] before = File.ReadAllBytes(saveFile);
        view.Open(context);
        float end = Time.realtimeSinceStartup + 30;
        while ((!view.Window || view.Window.State != WorldPopupWindow.EState.Show) && Time.realtimeSinceStartup < end) yield return null;
        Require(view.Window && view.Window.State == WorldPopupWindow.EState.Show, "The entire original treasure panel completes its real native show animation.");
        yield return new WaitForSeconds(.7f);
        foreach (var component in view.Content.GetComponentsInChildren<Component>(true)) Require(component, "The full collection closure has no missing scripts.");
        var catalogs = Field<MonoDictionary<TreasureTabCatalog,WorldTabItem>>(view.Collection, "mTabItemDict");
        foreach (var type in new[] { TreasureTabCatalog.Summary, TreasureTabCatalog.Wind, TreasureTabCatalog.Piece }) {
            ClickFamilyTab(catalogs[type]); yield return new WaitForSeconds(.7f);
            Require(Field<TreasureTabCatalog>(view.Collection,"mCurrentCatalog") == type, "Real whole-window catalog pointer selects " + type);
            var effect=Field<WorldTabTransition>(catalogs[type],"m_TabTransitionScript") as WorldTabAnimatorTransition;
            if(effect)Require(effect.Anim.GetCurrentAnimatorStateInfo(0).IsName(effect.ToggleOn),"The original selected catalog tab completes its authored animation state.");
            yield return Capture("15-collection-" + type);
        }
        var tabs = Field<MonoDictionary<TreasureTabType,WorldTabItem>>(view.Panel,"mTabDict");
        ClickFamilyTab(tabs[TreasureTabType.Achievement]); yield return new WaitForSeconds(.7f);
        var achievement = view.Content.GetComponentInChildren<AchievementPanelWithTypes>(true);
        Require(achievement.gameObject.activeInHierarchy && rewardIcons.Count > 0, "The actual gift page borrows native reward icons from the shared city pools.");
        foreach (var tab in achievement.ToggleGroup.GetAllTabs().Where(row => row.gameObject.activeInHierarchy)) {
            ClickFamilyTab(tab); yield return new WaitForSeconds(.7f);
            int type = tab.GetComponent<AchievementToggleType>().ParamItem.AchievementType;
            Require(new[] {15,71}.Contains(type), "Only the two original authored gift categories are visible.");
            foreach (var icon in achievement.GetComponentsInChildren<ItemIcon>()) Require(icon.myInfo != null && Field<ImageProxy>(icon,"mIconProxy").Sprite, "Every native gift icon binds its actual item definition and sprite.");
            yield return Capture("16-gift-" + type);
        }
        Require(before.SequenceEqual(File.ReadAllBytes(saveFile)), "Opening and browsing all original collection/gift pages never rewrites the role.");
        view.Close(); end = Time.realtimeSinceStartup + 15;
        while (view.Content && Time.realtimeSinceStartup < end) yield return null;
        Require(!view.Content && windows.WindowCount == 0 && rewardIcons.Count == 0, "Native hide releases the full collection and all borrowed achievement icons.");
        Require(before.SequenceEqual(File.ReadAllBytes(saveFile)), "Closing the full original window is read-only.");
        int starGroup = giftService.Catalog.Groups(15).Single(), sandGroup = giftService.Catalog.Groups(71).Single();
        long starTarget = giftService.Catalog.Get(starGroup,0).Target, sandTarget = giftService.Catalog.Get(sandGroup,0).Target;
        int starItem = profile.Save.Player.CharacterProperties.Treasures.First(row => rules.GetTreasure(row.ClassId).StarMax >= starTarget
            && profile.InventoryCount(row.ClassId) > 0).ClassId;
        Require(profile.ApplyInventoryTransaction("collection-gift:seed",next => {
            next.Player.CharacterProperties.Treasures.Single(row => row.ClassId == starItem).Star = checked((int)starTarget);
            next.Player.CharacterProperties.TreasureStrengtheningSandsSpent = sandTarget;
        }).IsApplied,"Persist the original first gift targets in the isolated role.");
        icons.Synchronize(); gifts.Synchronize();
        view.Open(context,TreasureTabType.Achievement); end = Time.realtimeSinceStartup + 30;
        while ((!view.Window || view.Window.State != WorldPopupWindow.EState.Show) && Time.realtimeSinceStartup < end) yield return null;
        Require(view.Window && view.Window.State == WorldPopupWindow.EState.Show,"The complete original window reopens directly on its gift tab.");
        yield return new WaitForSeconds(.7f);
        achievement = view.Content.GetComponentInChildren<AchievementPanelWithTypes>(true);
        foreach (int type in new[] {15,71}) {
            var giftTab = achievement.ToggleGroup.GetAllTabs().Single(row => row.gameObject.activeInHierarchy
                && row.GetComponent<AchievementToggleType>().ParamItem.AchievementType == type);
            ClickFamilyTab(giftTab); yield return new WaitForSeconds(.7f);
            int group = giftService.Catalog.Groups(type).Single(); var state = giftService.ReadGroup(group);
            Require(state.CanRewardsMaxIndex > state.GotRewardMaxIndex,"The real saved progress enables this original gift category.");
            var rewards = new Dictionary<int,long>();
            for(int index=state.GotRewardMaxIndex+1;index<=state.CanRewardsMaxIndex;index++)
                foreach(var reward in giftService.Catalog.Get(group,index).Rewards) {
                    rewards.TryGetValue(reward.Key,out long count); rewards[reward.Key]=count+reward.Value;
                }
            var counts = rewards.ToDictionary(row=>row.Key,row=>profile.InventoryCount(row.Key));
            var claim = achievement.GetComponentsInChildren<AchievementPanelItem>()
                .Select(row=>row.GetRewardBtn).First(button=>button.gameObject.activeInHierarchy&&button.interactable);
            Click(claim); yield return new WaitForSeconds(.7f);
            var claimed = giftService.ReadGroup(group);
            Require(claimed.GotRewardMaxIndex==state.CanRewardsMaxIndex,"The actual gift button commits every original available consecutive reward.");
            foreach(var reward in rewards) Require(profile.InventoryCount(reward.Key)==counts[reward.Key]+reward.Value,"Actual gift claim grants the exact original inventory reward.");
            var cold = OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
            Require(cold.Save.Player.CharacterProperties.TreasureGiftAchievements.Single(row=>row.GroupId==group).GotRewardMaxIndex==claimed.GotRewardMaxIndex,
                "Native gift claims retain their checkpoint after cold role restore.");
            foreach(var reward in rewards) Require(cold.InventoryCount(reward.Key)==profile.InventoryCount(reward.Key),"Native gift rewards survive cold restore without a second grant.");
            yield return Capture("17-claimed-gift-"+type);
        }
        view.Close(); end=Time.realtimeSinceStartup+15;
        while(view.Content&&Time.realtimeSinceStartup<end)yield return null;
        Require(!view.Content&&rewardIcons.Count==0&&windows.WindowCount==0,"Repeated complete-window use releases every pooled gift icon and popup mask.");
        ItemFilterListText.Formatter = previousFormatter;
        Object.Destroy(view); Object.Destroy(sound.gameObject); Object.Destroy(rewardAssets); Object.Destroy(rewardData); Object.Destroy(rewardImages);
    }
}
