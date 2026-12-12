using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Cooking;
using Zjcs.Offline.CookingUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.CookingDetailUI;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.SystemMessages;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Presentation.Home;
using Zjcs.Official.HomeAwardUI;
using NativeCookingAward = Zjcs.Official.HomeCartWindowsUI.AwardPanel;
using Object = UnityEngine.Object;

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    // Explicit global UI display input for this isolated component exercise.
    sealed class CookingTipVisibility : IProfessionTipDotSystem
    {
        public bool IsShowTipDot => true;
        public bool TempLimitShowTip => false;
        public Action OnTipDotShowChanged { get; set; }
        public SafeAction OnTipDotSystemInited { get; set; } = new SafeAction();
        public SafeAction OnTipDotSystemPreClear { get; set; } = new SafeAction();
        public TipDotGraphType? GetGraphType(string name) => throw new InvalidOperationException("Icon visibility does not own tip graphs.");
    }
    IEnumerator CookingFormulaExercise()
    {
        var cooking = OfficialCookingCatalog.LoadDefault(); var ui = OfflineCookingAssets.LoadDefault();
        var detailAssets = OfflineCookingDetailAssets.LoadDefault(); var effects = OfflineCookingEffectCatalog.LoadDefault();
        var metadata = OfflineCookingDetailConfiguration.LoadDefault(); var sourceData = OfflineCookingFormulaSources.LoadDefault();
        var originalRed = JObject.Parse(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/HomeCurrencyWindowsNativeValidation/cooking-palette.json").text)["Red"].ToObject<Color>();
        var treasure = OfflineTreasureDetailAssets.LoadDefault();
        var commonConfiguration = new OfflineTreasureDetailConfiguration(treasure.Configuration);
        var words = commonConfiguration.Texts.ToDictionary(row => row.Key, row => row.Value);
        foreach (var pair in ui.Texts) words[pair.Key] = pair.Value;
        foreach (var pair in detailAssets.Words) words[pair.Key] = pair.Value;
        foreach (var pair in metadata.Texts) words[pair.Key] = pair.Value;
        foreach (var pair in effects.Texts) words[pair.Key] = pair.Value;
        var locale = new OfflinePartnerLocalizationService(new TextAsset(new JObject {
            ["texts"] = new JArray(words.Select(pair => new JObject { ["key"] = pair.Key, ["text"] = pair.Value })) }.ToString()));
        LanguageManager.Initialize(locale);
        string Raw(string key) => words.TryGetValue(key, out var text) ? text : assets.Text(key);
        var replacer = new WorldTextReplacer(Raw); string Text(string key) => replacer.ReplaceText(Raw(key));
        var catalog = ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();
        catalog.Entries = ui.Images.Entries.Concat(treasure.Images.Entries).GroupBy(row => row.Path).Select(group => group.First()).ToArray();
        var images = new OfflineProfessionImageResourceLoader(catalog);
        var properties = new OfflineProfessionPropertyBindings(OfflineCookingDetailConfiguration.LoadPropertyConfiguration(), images, locale,
            (_, __, ___, ____, _____) => throw new InvalidOperationException("Property entry navigation outside this learning exercise."),
            (_, __, ___, ____, _____, ______) => throw new InvalidOperationException("Blessing navigation outside formula learning."));
        using var propertyScope = new OfflineProfessionPropertyScope(properties);
        var soundAssets = ScriptableObject.CreateInstance<OfflineProfessionAudioCatalog>();
        var audio = JObject.Parse(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/HomeCurrencyWindowsNativeValidation/cooking-audio.json").text);
        soundAssets.Events = audio.Properties().Select(pair => pair.Value).Select(row => new OfflineProfessionAudioCatalog.Entry {
            EventId = (uint)row["event"]["id"], Clip = Load<AudioClip>(row["pointer"]) }).ToArray();
        var sound = new GameObject("Muted actual cooking UI sound owner").AddComponent<OfflineProfessionSoundHost>(); sound.Bind(soundAssets);
        string saveRoot = Path.Combine(CookingOutput, "isolated-saves"); var creation = CharacterCreationOfflineService.OpenDefault(saveRoot);
        string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "原生食谱";
        CookingRequire(creation.TryCreateCharacter(slot, draft, out string error)
            && creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out error), "Create actual isolated formula role: " + error);
        var profiles = new ProfileSlotCatalog(saveRoot); var role = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
        var recipe = cooking.Recipes.First(row => row.formulaItemId > 0 && sourceData.Get(row.formulaItemId).Count == 0
            && ui.Item(row.formulaItemId).Quality == (int)Quality.Purple && row.effects.Any(effect => effect.type == 2));
        int id = recipe.formulaItemId;
        CookingRequire(role.ApplyInventoryTransaction("native-formula:setup", save => {
            save.Player.Inventory.RemoveAll(row => row.ItemId == id);
            if (!OfflineInventoryOperations.Grant(save.Player, id, 2, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                throw new InvalidOperationException("Actual formula setup failed.");
        }).IsApplied, "Commit the isolated role's formula inventory.");
        using var player = new OfflineCookingPlayerView(role, cooking, ui, () => 1000, _ => false, _ => false, () => { });
        var homeRules = OfficialCurrentHomeRuleAssetCatalog.LoadDefault();
        var conditionPlayer = new OfflineHomeConditionPlayer(homeRules, () => role.Save,
            _ => throw new InvalidOperationException("Furniture-qualified scopes require the actual main-city furniture owner."));
        var conditions = homeRules.CreateConditions(OfficialPartnerAssetCatalog.LoadDefault().Conditions, OfflineOpeningPolicy.Evaluate);
        var descriptions = new OfflineCookingDescriptions(cooking, effects, Text, (key, args) => string.Format(Text(key), args),
            () => true, condition => conditions.IsMet(condition, conditionPlayer));
        // All formula IDs, including genuine empty source lists, retain metadata.
        CookingRequire(cooking.Items.Where(row => row.itemType == OfflineCookingService.CookingFormulaItemType)
            .All(row => sourceData.Get(row.id) != null), "Every original formula has a verified source list.");
        var holder = new GameObject("Inactive actual formula content owner", typeof(RectTransform)); holder.SetActive(false);
        OfflineInactiveUiFactory factory = null;
        OfflineSceneItemIconContext items = null; ItemIconAttachmentManager attachments = null;
        IItemIconAttachmentManager sceneAttachments = null;
        using var childScopes = new ProfessionResourceOperationBag();
        factory = new OfflineInactiveUiFactory(holder.transform, "Inactive original formula children", node => {
            childScopes.Add(OfflineUiBindingModule.Register(node.transform, new OfflineUiBindings {
                Localize = Text, Font = () => OfflineHomeHudAssets.LoadDefault().defaultFont, Images = _ => images,
                Pool = (_, prefab, parent, world) => factory.Create(prefab, parent, world)
            }));
            OfflineCookingIconBindings.Bind(node, ui, items, sceneAttachments);
            foreach (var row in node.GetComponentsInChildren<TMP_Text>(true)) row.font = OfflineHomeHudAssets.LoadDefault().defaultFont;
            foreach (var row in node.GetComponentsInChildren<WorldMultiLanguageText>(true)) { row.Localizer = Text; row.FontProvider = () => OfflineHomeHudAssets.LoadDefault().defaultFont; }
            foreach (var click in node.GetComponentsInChildren<UIClickSound>(true)) click.AkEvent.InstanceHost = sound;
        });
        using var ownedFactory = factory;
        items = new OfflineSceneItemIconContext(this, ui.IconConfig, player, ui.Item,
            (prefab, parent, flag) => factory.Create(prefab, parent),
            (_, __, ___, ____) => throw new InvalidOperationException("Material detail navigation outside this learning exercise."),
            (_, __, ___, ____) => throw new InvalidOperationException("Material detail navigation outside this learning exercise.")) {
                CultureTextOverride = key => new CultureTextArg(key), ItemNameKey = item => ui.Item(item).NameKey
            };
        attachments = new ItemIconAttachmentManager(images, () => ui.AttachmentConfig, new GAction());
        using var ownedAttachments = attachments;
        sceneAttachments = new CookingAwardAttachments(attachments, factory);
        using var icons = new OfflineNativeMaterialIcons(ui.IconConfig, ui.Item, info => ui.Item(info.ClassId).ItemType,
            ui.TypePrefab, ui.IdPrefab, holder.transform, (prefab, parent, reset, on) => factory.Create(prefab, parent, false, reset, on), ui.LightRed);
        var cultivation = new OfflineTreasureService(role, OfflineTreasureCatalog.Load(),
            _ => throw new InvalidOperationException("Shared quality styling does not query treasure gameplay."));
        var common = new OfflineTreasureItemDetailBindings(commonConfiguration, cultivation, items, images,
            _ => throw new InvalidOperationException("Cooking sources retain their own verified catalog."),
            (prefab, parent) => factory.Create(prefab, parent), windows.Close);
        var details = new OfflineCookingItemDetailBindings(ui, metadata, common, items, images, sourceData,
            (_, __) => throw new InvalidOperationException("This source-free formula does not create a source navigation row."),
            (prefab, parent) => factory.Create(prefab, parent), windows.Close);
        using var services = new OfflineCookingDetailServices(player, cooking, effects, metadata, descriptions, new OfflineCookingDetailContext {
            Icons = icons, PlayerAvailable = () => true, Text = Text, DisplayRemainTimes = _ => throw new InvalidOperationException("Formula has no active buff duration."),
            Red = () => originalRed, PopupEntry = _ => throw new InvalidOperationException("Effect explanation navigation is independent of learning."),
            PopupFullEffect = (_, __) => throw new InvalidOperationException("Efficiency navigation is independently exercised."),
            TradeLimited = () => false, TradingInteractionLimited = () => false, TradeLimitText = () => throw new InvalidOperationException("No auction action in the learning exercise."),
            Broadcast = _ => throw new InvalidOperationException("No trade action in the learning exercise."), PopupAuctionSell = () => throw new InvalidOperationException("No auction action in the learning exercise."),
            PopupSplit = (_, __) => throw new InvalidOperationException("Split transaction is independent of learning."), Close = windows.Close
        });
        var awards = new ProfessionAwardManager<object>(_ => throw new InvalidOperationException("The UI cannot grant inventory."), _ => 0);
        var responses = new Queue<Action>(); var feedback = new List<string>();
        var messages = new SystemMessageSource();
        var messageStaging = new GameObject("Inactive original learning feedback", typeof(RectTransform)); messageStaging.SetActive(false);
        messageStaging.transform.SetParent(canvas.transform, false);
        var messageRoot = Object.Instantiate(Resources.Load<GameObject>("UI/SystemMessages/SystemMsgPanel"), messageStaging.transform, false);
        messageRoot.GetComponent<SystemMsgPanel>().Messages = messages;
        using var messageFonts = new SystemMessageFontBinding(messageRoot);
        foreach (var label in messageRoot.GetComponentsInChildren<WorldMultiLanguageText>(true)) label.Localizer = Text;
        using var overlay = OfflineUiWindowLayers.RegisterOverlay(messageRoot.transform);
        messageRoot.transform.SetParent(canvas.transform, false); Object.Destroy(messageStaging);
        var use = new OfflineCookingFormulaUseServices(player, cooking, ui, new OfflineCookingFormulaUseContext {
            Awards = awards, DispatchResponse = responses.Enqueue, Failed = result => throw new InvalidOperationException("Formula use failed: " + result.Status),
            ItemName = item => Text("item_" + item + "_name"), Broadcast = (key, args) => {
                string text = string.Format(Text(key), args); feedback.Add(text); messageRoot.SetActive(true); messages.SystemMsg(text);
            },
            ItemNotEnough = _ => throw new InvalidOperationException("Native learning uses existing inventory."),
            CloseParent = child => windows.Close(child.GetComponentInParent<WorldPopupWindow>().gameObject),
            MergeAndShowAward = (_, __) => throw new InvalidOperationException("Formula learning has no chest award.")
        });
        using var formulaWindows = new OfflineCookingFormulaWindows(windows, detailAssets, selected => new OfflineCookingDetailViewContext {
                Services = services, Details = details, Use = use, Images = images, Font = OfflineHomeHudAssets.LoadDefault().defaultFont,
                Localize = Text, BindNativeTree = child => {
                    foreach (var icon in child.GetComponentsInChildren<ItemIcon>(true)) icon.Bind(items);
                    foreach (var attachment in child.GetComponentsInChildren<ItemIconAttachment>(true)) attachment.Bind(attachments);
                    foreach (var click in child.GetComponentsInChildren<UIClickSound>(true)) click.AkEvent.InstanceHost = sound;
                    foreach (var gm in child.GetComponentsInChildren<ItemDetailGmTools>(true)) gm.BindReleaseActor(false, false);
                    foreach (var button in child.GetComponentsInChildren<Zjcs.Official.ItemDetailUI.OutputAdditionDetailButton>(true))
                        button.BindNoOutputGroup(details.Detail(selected));
                }
            }, player.GetItemData, Text);
        int awardCount = 0;
        GameObject awardRoot = null;
        var awardItems = new CookingAwardItems(ui, icons, factory, items, Text);
        var awardConfiguration = JObject.Parse(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Official/Home/UI/FastHangUp/home-fast-hangup-rules.json").text);
        CookingRequire(!string.IsNullOrEmpty((string)awardConfiguration["manifest"]), "Award visibility reads the current shared settings.");
        var ignoredAwards = new HashSet<int>(awardConfiguration["tables"]["game_settings"]["IgnoreShowAwardId"].Values<int>());
        using var awardWindows = new OfflineHomeAwardPanel(windows, new OfflineHomeAwardPanelServices(
            () => role.Save?.Player != null, awardItems,
            ignoredAwards.Contains,
            item => cooking.TryGetItem(item, out var row) ? row.canUse : throw new InvalidOperationException("Unknown cooking award item."),
            _ => throw new InvalidOperationException("Using active buffs is independent of crafting award presentation."), windows.Close), Text);
        var rewardPresenter = new OfflineCookingAwardPresenter(awardWindows, awardItems);
        var pageRoot = Object.Instantiate(ui.Panel, holder.transform, false);
        var pageView = new OfflineCookingPageView();
        pageView.BindEmbedded(pageRoot, ui, new OfflineCookingPageContext {
            Images = images, Sound = sound, CountColors = windows, TipDots = new CookingTipVisibility(), Font = OfflineHomeHudAssets.LoadDefault().defaultFont,
            LocalizeFallback = Text, BindNativeTree = _ => { }, PostSound = (_, __) => { },
            CreateItems = _ => items,
            CreateServices = view => new OfflineCookingViewServices(player, cooking, ui, new OfflineCookingViewContext {
                Icons = view.Materials, Awards = awards,
                ShowAward = (reward, title) => {
                    CookingRequire(reward.ItemId == recipe.id && title == "ui_cooking_make_success", "Native crafting dispatches its actual source-specific committed reward.");
                    awardCount++; awardRoot = rewardPresenter.Show(reward, title);
                }, DispatchResponse = responses.Enqueue,
                Failed = result => throw new InvalidOperationException("Unexpected native cooking failure: " + result.Status),
                SetDescription = descriptions.SetDescription, PopupFormula = formulaWindows.Popup, ShowFormulaUse = formulaWindows.ShowUse,
                CanGet = (_, __) => throw new InvalidOperationException("Funded crafting does not query missing-material navigation."),
                Compact = count => items.Compact(count), Broadcast = (key, args) => feedback.Add(string.Format(Text(key), args))
            })
        });
        pageRoot.transform.SetParent(canvas.transform, false); pageRoot.SetActive(true);
        yield return null; yield return null;
        for (int phase = 0; phase < 2; phase++) {
            GameObject root;
            if (phase == 0) {
                var row = pageRoot.GetComponentsInChildren<CookingPanelItem>().Single(value => Field<int>(value, "mId") == id);
                CookingCapture("cooking-page-formula.png");
                Click(Field<ItemIcon>(row, "mItemIcon").GetComponent<Button>()); yield return null;
                root = canvas.GetComponentsInChildren<CookingFormulaUseDetailDialog>(true).Single().gameObject;
            }
            else root = formulaWindows.Show(id);
            yield return Open(root); yield return null;
            var panel = root.GetComponent<CookingFormulaUseDetailDialog>();
            File.WriteAllText(Path.Combine(CookingOutput, "formula-property-rows-" + phase + ".json"), new JArray(root.GetComponentsInChildren<ProfessionPlayerPropItem>(true).Select(row => new JObject {
                ["name"] = row.name, ["active"] = row.gameObject.activeInHierarchy, ["parent"] = row.transform.parent.name,
                ["type"] = row.myPropTypeText ? row.myPropTypeText.GetComponent<TMP_Text>().text : "<none>",
                ["value"] = row.myPropValueText ? row.myPropValueText.GetComponent<TMP_Text>().text : "<none>"
            })).ToString());
            foreach (var buff in root.GetComponentsInChildren<CookingEffectInfoUIBuff>(false)) {
                var effect = (CookingDetailBuff)services.GetRecipe(recipe.id).EffectInfos[CookingEffectType.Buff];
                var status = descriptions.Status(effect.StatusEffectId);
                var expected = status.FightStatusIds.SelectMany(fight => descriptions.SkillProperties(fight)).ToArray();
                var rows = Field<List<ProfessionPlayerPropItem>>(buff, "mEffectItems");
                CookingRequire(rows.Count == expected.Length, "Native buff creates every actual shared-property row.");
                for (int index = 0; index < rows.Count; index++) {
                    CookingRequire(rows[index].myPropTypeText.Text == Text(services.PropertyNameKey(expected[index].Key))
                        && rows[index].myPropValueText.Text == services.PropertyValue(expected[index].Key, expected[index].Value, null),
                        "Actual rendered buff rows replace prefab examples with the verified role effect values.");
                }
            }
            CookingRequire(panel.ItemDetailDialog.ItemData == player.GetItemData(id)
                && panel.ItemDetailDialog.ItemImage.sprite, "Original formula detail uses actual inventory and icon.");
            CookingRequire(panel.ItemDetailDialog.NameText.GetComponent<TMP_Text>().text == Text(metadata.Item(id).NameKey), "Native formula name renders original language.");
            CookingCapture("cooking-formula-" + phase + ".png");
            if (phase == 0) {
                CookingRequire(!player.Operations.IsUnlocked(recipe), "Selected actual formula starts unlearned.");
                Click(panel.UseItemContent.UseItemBtn); yield return null;
                CookingRequire(role.InventoryCount(id) == 1 && player.Operations.IsUnlocked(recipe) && responses.Count == 1
                    && feedback.Count == 0 && player.NewMarks.IsNew(recipe.id), "Native learning commits exactly once before async feedback.");
                responses.Dequeue()(); yield return null;
                CookingRequire(feedback.Count == 1 && !panel.UseItemContent.UseItemBtn.gameObject.activeInHierarchy,
                    "Original use callback and count notification switch the learned UI and publish feedback.");
                CookingRequire(messageRoot.GetComponent<SystemMsgPanel>().MsgText.GetComponent<TMP_Text>().text == feedback[0],
                    "Original learning feedback renders through the shared native message panel.");
                CookingCapture("cooking-formula-learned.png");
            }
            else CookingRequire(!panel.UseItemContent.UseItemBtn.gameObject.activeInHierarchy && role.InventoryCount(id) == 1,
                "Reopening original detail retains learned state and remaining inventory.");
            if (phase == 0 && !ui.Item(id).CanOverlap) yield return WaitClosed();
            else {
                yield return new WaitForSeconds(.55f);
                var mask = canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value => value.AttachWindow == popup);
                Click(mask.Button, new Vector2(12, 12)); yield return WaitClosed();
            }

            var cold = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
            CookingRequire(new OfflineCookingService(cold, cooking).IsUnlocked(recipe) && cold.InventoryCount(id) == 1, "Separate disk reload retains actual learned formula and one deduction.");
        }
        CookingRequire(Field<List<IProfessionItemData>>(pageView.Panel, "mFormulaList").All(row => row.Id != id)
            && Field<List<ICookingViewRecipe>>(pageView.Panel, "mItemInfoList").Any(row => row.Id == recipe.id),
            "Learning replaces the formula row with its actual unlocked cooking row in the active original list.");
        CookingRequire(role.ApplyInventoryTransaction("native-cooking:fund", save => {
            foreach (var material in recipe.materials) {
                save.Player.Inventory.RemoveAll(row => row.ItemId == material.itemId);
                if (!OfflineInventoryOperations.Grant(save.Player, material.itemId, checked(material.count * 7), DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                    throw new InvalidOperationException("Fund the exact native cooking materials.");
            }
        }).IsApplied, "Save seven real original cooking recipes for the native quantity exercise.");
        player.Synchronize(); player.PublishCounts(recipe.materials.Select(row => row.itemId), null);
        var originalRecipes = Field<List<Zjcs.Official.CookingUI.ICookingViewRecipe>>(pageView.Panel, "mItemInfoList");
        int targetIndex = Field<List<IProfessionItemData>>(pageView.Panel, "mFormulaList").Count + originalRecipes.FindIndex(row => row.Id == recipe.id);
        pageView.Panel.ScrollRect.RefillCells(targetIndex); yield return null;
        var cookingRow = pageRoot.GetComponentsInChildren<CookingPanelItem>().Single(row => Field<int>(row, "mId") == recipe.id);
        Click(Field<ItemIcon>(cookingRow, "mItemIcon").GetComponent<Button>()); yield return null;
        CookingRequire(pageView.Panel.SelectedId == recipe.id && pageView.Panel.SetCountSlider.CurrentCount == 1, "Actual original recipe-row pointer selects its detail and initializes quantity.");
        Click(pageView.Panel.SetCountSlider.MaxBtn); yield return null;
        CookingRequire(pageView.Panel.SetCountSlider.CurrentCount == 7, "Native maximum uses the actual inventory material capacity.");
        for (int step = 0; step < 4; step++) { Click(pageView.Panel.SetCountSlider.MinusBtn); yield return null; }
        CookingRequire(pageView.Panel.SetCountSlider.CurrentCount == 3, "Native minus updates the actual recipe quantity.");
        CookingRequire(descriptions.TryGetDescription(recipe.id, out string expectedDescription)
            && pageView.Panel.ItemDesc.GetComponent<TMP_Text>().text == expectedDescription, "Native page displays the shared original recovery/buff/permanent description.");
        long outputBefore = role.InventoryCount(recipe.id);
        CookingCapture("cooking-page-ready.png");
        Click(pageView.Panel.Btn); yield return null;
        CookingRequire(role.InventoryCount(recipe.id) == outputBefore + recipe.count * 3 && awardCount == 1 && responses.Count == 1,
            "Original make pointer commits products once and routes one source-specific reward before its completion callback.");
        foreach (var material in recipe.materials)
            CookingRequire(role.InventoryCount(material.itemId) == material.count * 4, "One atomic actual crafting transaction saves the exact material debit.");
        responses.Dequeue()(); yield return null;
        yield return Open(awardRoot);
        var awardPanel = awardRoot.GetComponent<NativeCookingAward>();
        var awardContent = Field<Zjcs.Official.HomeCartWindowsUI.AwardContent>(awardPanel, "mAwardContent");
        float awardDeadline = Time.realtimeSinceStartup + 20;
        while (awardContent.ShowItemState != Zjcs.Official.HomeCartWindowsUI.AwardContent.ShowItemStateType.ShowFinished
            && Time.realtimeSinceStartup < awardDeadline) yield return null;
        CookingRequire(awardContent.ShowItemState == Zjcs.Official.HomeCartWindowsUI.AwardContent.ShowItemStateType.ShowFinished,
            "Original crafting award completes its authored item reveal sequence.");
        var awarded = Field<List<AwardData>>(awardContent, "mAwardList").Single();
        var awardIcon = awardRoot.GetComponentsInChildren<HomeAwardIcon>().Single();
        CookingRequire(awarded.AwardId == recipe.id && awarded.Amount == recipe.count * 3
            && awardIcon.ItemIcon.myInfo.ClassId == recipe.id && (int)awardIcon.ItemIcon.myInfo.Quality == ui.Item(recipe.id).Quality,
            "Shared original award renders the exact committed cooking product, amount and quality through the native icon pool.");
        CookingRequire(awardRoot.GetComponentsInChildren<TMP_Text>(true).Any(label => label.text == Text("ui_cooking_make_success")),
            "Original crafting success title is rendered by the shared native award panel.");
        CookingCapture("cooking-craft-award.png");
        string committedSave = File.ReadAllText(profiles.GetProgressPath(slot));
        while (!Field<bool>(awardPanel, "mCanClose") && Time.realtimeSinceStartup < awardDeadline) yield return null;
        CookingRequire(Field<bool>(awardPanel, "mCanClose"), "Original award close guard completes before process-local pointer input.");
        Click(Field<Button>(awardPanel, "mCloseBtn"), new Vector2(.5f, .1f));
        yield return WaitClosed();
        CookingRequire(!awardRoot && File.ReadAllText(profiles.GetProgressPath(slot)) == committedSave,
            "Native award close finishes its hide animation without replaying rewards or writing the role save.");
        CookingRequire(pageView.Panel.SetCountSlider.CurrentCount == 1, "Committed material notifications clamp the original quantity to the remaining capacity.");
        var restored = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
        CookingRequire(restored.InventoryCount(recipe.id) == outputBefore + recipe.count * 3
            && new OfflineCookingService(restored, cooking).IsUnlocked(recipe), "Independent cold save read preserves both learned recipe and actual crafted products.");
        CookingCapture("cooking-page-crafted.png");
        pageRoot.SetActive(false); pageView.Dispose(); Object.Destroy(pageRoot);
        var closingFormula = formulaWindows.Show(id);
        yield return Open(closingFormula);
        formulaWindows.Dispose();
        CookingRequire(!formulaWindows.IsReleased, "Disposing a visible native formula retains binding scopes through its original hide animation.");
        yield return WaitClosed();
        CookingRequire(formulaWindows.IsReleased, "Original formula coordinator releases scopes after its final native window closes.");
        messageRoot.SetActive(false); Object.Destroy(messageRoot); Object.Destroy(holder); Object.Destroy(sound.gameObject); Object.Destroy(soundAssets); Object.Destroy(catalog); yield return null;
        File.WriteAllText(Path.Combine(CookingOutput, "result.json"), "{\"success\":true,\"checks\":" + cookingChecks + "}");
    }
}
