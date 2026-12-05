using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.AppearancePreviewUI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.HomeAppearanceDetails;
using Zjcs.Offline.HomeAppearanceItems;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.AppearanceDetailUI;
using Zjcs.Official.AppearancePreviewUI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Current = Zjcs.Official.CombatAppearance;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int AppearancePreviewChecks;
    internal static bool AppearancePreviewFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "rebate-appearancepreview-result.json"),
            new JObject { { "passed", AppearancePreviewFinished }, { "checks", AppearancePreviewChecks },
                { "scope", "Complete original generic costume preview with actual male/female profiles, detail try-on pointer entry, unowned preview, native model and map idle/run cycling, nested native icon details, layers, cleanup and unchanged cold saves. Weapon/honor preview and full reward/take/airship integration remain pending." } }.ToString());
        message = "REBATE_APPEARANCEPREVIEW_NATIVE_PASSED: " + AppearancePreviewChecks;
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    static Type PreviewHomeType(string name) => Type.GetType("Zjcs.Presentation.Home." + name + ", Zjcs.Presentation.Home", true);
    static void PreviewSet(object target, string name, object value) => target.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).SetValue(target, value);
    partial void SelectAdditionalExercise(ref IEnumerator exercise) => exercise = ExerciseAppearancePreview();
    void PreviewRequire(bool value, string message)
    { Require(value, message); Debug.Log("REBATE_APPEARANCEPREVIEW_CHECK(" + (++HomeCurrencyWindowsNativeValidation.AppearancePreviewChecks) + "): " + message); }
    IEnumerator ExerciseAppearancePreview()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var native = OfficialAppearancePreviewAssets.LoadDefault();
        var texts = JObject.Parse(OfficialAppearanceDetailAssets.LoadDefault().texts.text).Properties().ToDictionary(row => row.Name, row => (string)row.Value);
        foreach (var row in JObject.Parse(native.texts.text).Properties()) texts[row.Name] = (string)row.Value;
        var detailData = JObject.Parse(Resources.Load<TextAsset>("HomeAirship/Rebate/rebate-item-details").text);
        foreach (var row in detailData["Texts"]) texts[(string)row["Key"]] = (string)row["Value"];
        Func<string, string> text = key => texts.TryGetValue(key, out var value) ? value : assets.Text(key);
        string saves = Path.Combine(work, "appearance-preview-saves-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(saves); var profiles = new ProfileSlotCatalog(saves);
        string Read(string path) => File.ReadAllText(Path.Combine(Application.dataPath, "Official", path));
        var catalog = OfficialCharacterCatalog.Parse(Read("Character/character-progression.json"), Read("Character/item-time-limits.json"),
            Read("CharacterCreation/wardrobe.json"), Read("CharacterCreation/wardrobe-rules.json"), Read("Character/character-overview.json"));
        var resources = Resources.Load<ProfessionNativeSceneAppearanceResources>("Partners/appearance-resources");
        var config = ProfessionNativePortraitStudioResources.LoadDefault().AppearanceConfig;
        var tables = ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
        var images = Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/RebateItemImages");
        using var clipScope = OfflineUiBindingModule.Register(canvas.transform, new OfflineUiBindings {
            SkinClip = new OfflineProfessionCurrentUiSkinClipBindings(ProfessionAppearanceSkinClipBindings.Current)
        });
        foreach (var sex in new[] { Sex.Male, Sex.Female })
        {
            string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot);
            draft.name = "原生服装试穿"; draft.body_type = sex == Sex.Male ? "male" : "female";
            PreviewRequire(creation.TryCreateCharacter(slot, draft, out string error), "Actual isolated " + sex + " profile: " + error);
            PreviewRequire(creation.TrySetInitialWeapon(slot, sex == Sex.Male ? 200 : 201, out error), "Actual saved initial weapon: " + error);
            var session = OfflineMainlineProgressSession.OpenCharacter(profiles, slot); session.EnsureLocalActorIdentities();
            profile = session; slots = profiles; profileSlot = slot; profilePlayer = new OfflineHomeCurrencyPlayer(session);
            var character = new OfflineCharacterProgressionService(session, catalog);
            var sequences = new OfflineNativePlayerSequenceBindings(resources);
            var parts = new OfflineNativeUiPartBindings(config, tables.SpineSkinInfoParser,
                Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/preview-part-catalog"),
                Resources.Load<ProfessionNativeWeaponCatalog>("ProfessionUI/weapon-resources"),
                Resources.Load<ProfessionNativeWeaponTextureResources>("ProfessionUI/weapon-texture-resources"));
            var actors = new OfflinePartnerActorUiRuntime(session, character, OfficialPartnerAssetCatalog.LoadDefault(),
                new OfflineProfessionImageResourceLoader(assets.images), text, null, null, parts, sequences.CreatePose);
            parts.RegisterTextures();
            PreviewRequire(actors.PlayerAppearance.MainPlayer.Sex == sex, "The preview source reads the actual saved body type");
            var source = (AppearanceData)actors.PlayerAppearance.MainPlayer.AppearanceData;
            string sourceBefore = Newtonsoft.Json.JsonConvert.SerializeObject(source);
            string saved = File.ReadAllText(profiles.GetProgressPath(slot));
            var factory = new OfflineHomeAppearanceItemIcons(() => actors.PlayerAppearance.MainPlayer.Sex, () => DateTime.UtcNow);
            var homeRoot = new GameObject("ActualPreviewItemOwner"); homeRoot.SetActive(false);
            var home = homeRoot.AddComponent(PreviewHomeType("HomeFeatureRuntime"));
            PreviewSet(home, "profile", session); PreviewSet(home, "slotId", slot); PreviewSet(home, "savesRoot", saves);
            var rulesType = Type.GetType("Zjcs.Offline.Home.OfficialHomeRules, Zjcs.Offline.Home", true);
            PreviewSet(home, "rules", rulesType.GetMethod("LoadDefault").Invoke(null, null));
            object items = Activator.CreateInstance(PreviewHomeType("OfflineHomeBedAwards"), new object[] {
                home, canvas, (Action<AudioClip, GameObject>)Post, new[] { 16, 36000, 36100 }, images });
            items.GetType().GetProperty("ExtraItemInfo").SetValue(items, (Func<int, Zjcs.Official.HomeAwardUI.ItemInfo>)factory.TryGetInfo);
            items.GetType().GetProperty("ExtraItemIconPrefab").SetValue(items, (Func<Zjcs.Official.HomeAwardUI.ItemInfo, GameObject>)factory.TryGetPrefab);
            items.GetType().GetProperty("BindExtraItemIcon").SetValue(items, (Action<ItemIcon>)factory.BindIcon);
            items.GetType().GetProperty("TryExtraText").SetValue(items, (Func<string, string>)factory.TryText);
            items.GetType().GetProperty("ExtraAudioClip").SetValue(items, (Func<uint, AudioClip>)factory.TrySound);
            var getIcon = items.GetType().GetMethod("GetIcon", new[] { typeof(Zjcs.Official.HomeAwardUI.ItemInfo), typeof(Transform) });
            var recycleIcon = items.GetType().GetMethod("RecycleIcon");
            var previousSound = OfficialWwiseEvent.Host; OfficialWwiseEvent.Host = (IProfessionSoundHost)items;
            var iconService = new OfflineAppearancePreviewIcons((id, parent) => (ItemIcon)getIcon.Invoke(items, new object[] { factory.TryGetInfo(id), parent }),
                icon => recycleIcon.Invoke(items, new object[] { icon }));
            var services = new OfflineAppearancePreviewServices(actors.PlayerAppearance, tables, factory.TryGetInfo,
                id => factory.TryGetInfo(id)?.PartInfo as AppendAppearanceInfo,
                (graphic, name, loop) => graphic.GetComponent<Current.AppearanceUI>().PlayAnimation(name, loop));
            var previews = new OfflineAppearancePreviewWindow(windows, services, iconService, root => { actors.BindTree(root); sequences.BindTree(root); }, text);
            var detailOwner = new OfflineHomeAppearanceDetailWindow(windows);
            var detailType = PreviewHomeType("OfflineNativeItemDetails");
            var details = (IItemDetailBindings)Activator.CreateInstance(detailType, BindingFlags.Instance | BindingFlags.NonPublic, null,
                new object[] { "HomeAirship/Rebate/rebate-item-details", this, new OfflineProfessionImageResourceLoader(images),
                    (Func<GameObject, Transform, GameObject>)detailOwner.Instantiate, (Action<GameObject>)windows.Close, text, null }, null);
            GameObject previewRoot = null, nestedDetail = null;
            var detailServices = new OfflineHomeAppearanceDetailServices(factory, () => actors.PlayerAppearance.MainPlayer.Sex,
                id => previewRoot = previews.Show(id), key => throw new InvalidOperationException("Unexpected body rejection: " + key));
            items.GetType().GetProperty("OpenItemDetail").SetValue(items,
                (Action<IProfessionItemInfo, IWindowOperator, long, Action<GameObject>>)((info, owner, required, initialized) => {
                    nestedDetail = detailOwner.Show(info.ClassId, required, details, detailServices, text,
                        owner?.Operator ? owner.Operator.GetComponentInParent<Canvas>() : null, initialized);
                }));
            int costume = sex == Sex.Male ? 36000 : 36100;
            PreviewRequire(session.InventoryCount(costume) == 0, "The actual unowned costume can be previewed without requiring or awarding ownership");
            for (int repeat = 0; repeat < 2; repeat++)
            {
                var detailRoot = detailOwner.Show(costume, 0, details, detailServices, text);
                yield return Open(detailRoot);
                Click(Field<Button>(detailRoot.GetComponent<AppearanceItemDetailDialog>(), "mTryDressBtn"));
                PreviewRequire(previewRoot && detailOwner.Count == 1 && previews.Count == 1, "Actual detail try-dress pointer opens the original preview above its live detail");
                yield return Open(previewRoot); yield return new WaitForSeconds(.3f);
                PreviewRequire(previewRoot.GetComponentsInChildren<MonoBehaviour>(true).All(value => value), "Every original preview component resolves, including inactive title/skin-clip/off-screen branches");
                var preview = previewRoot.GetComponentInChildren<PreviewAppearance>(true);
                var clone = Field<AppearanceData>(preview, "mAppearanceData");
                var appearance = previewRoot.GetComponentInChildren<Current.PlayerAnimationAppearance>(true);
                var graphic = appearance.GetComponent<ProfessionNativeUiGraphic>();
                PreviewRequire(!ReferenceEquals(clone, source) && clone.AppendAppearanceDict[SkinType.body] == costume
                    && Newtonsoft.Json.JsonConvert.SerializeObject(source) == sourceBefore,
                    "Original generic preview replaces the cloned outfit and leaves every actual source dictionary unchanged");
                PreviewRequire(graphic.State != null && graphic.State.Source == resources.Models.Single(row => row.Sex == (sex == Sex.Male ? "male" : "female")).Asset.Data
                    && graphic.TexturesMultipleCanvasRenderers.Any(value => value), "Actual saved body renders its current native skeleton, textures and costume geometry");
                PreviewRequire(Field<Profession>(preview, "_Profession") == Profession.Zhanshi && actors.PlayerAppearance.MainPlayer.Profession == 0,
                    "Retain original first-compatible-profession selection for an unpromoted player, including a wand user's costume preview");
                if (sex == Sex.Female)
                {
                    int expectedWeapon = tables.ProfessionBaseInfoParser.Get(Profession.Zhanshi).DefaultSkins[sex][SkinType.pWeapon];
                    PreviewRequire(clone.SkinMap[SkinType.pWeapon].SkinId == expectedWeapon && clone.EquipSkinDict[EquipPos.Weapon] == expectedWeapon
                        && !clone.AppendAppearanceDict.ContainsKey(SkinType.pWeapon),
                        "Original cross-profession costume preview resets both weapon dictionaries to the chosen profession defaults");
                }
                PreviewRequire(graphic.AnimationState.GetCurrent(0).Animation.Name == "map/idle_01", "The original per-body skin preview starts its authored idle animation");
                var change = Field<Button>(preview, "mChangeAnimBtn");
                Click(change); yield return new WaitForSeconds(.2f);
                PreviewRequire(graphic.AnimationState.GetCurrent(0).Animation.Name == "map/run_01", "Native change-animation pointer selects the original run loop");
                Capture("appearance-preview-" + sex + "-run-native.png");
                Click(change); yield return new WaitForSeconds(.2f);
                PreviewRequire(graphic.AnimationState.GetCurrent(0).Animation.Name == "map/idle_01", "Native change-animation wraps to the original idle loop");
                Capture("appearance-preview-" + sex + "-idle-native.png");
                var icon = previewRoot.GetComponentsInChildren<ItemIconAppendAppearance>().Single();
                PreviewRequire(icon.myInfo.ClassId == costume, "The original preview icon uses the selected current specialized appearance factory");
                Click(icon.GetComponent<Button>()); PreviewRequire(nestedDetail, "Actual preview icon pointer opens its original appearance detail");
                yield return Open(nestedDetail);
                PreviewRequire(windows.WindowCount == 3 && previews.Count == 1 && detailOwner.Count == 2
                    && previewRoot.activeInHierarchy && detailRoot.activeInHierarchy,
                    "Original nested detail keeps both lower windows and their profile/render owners alive");
                yield return new WaitForSeconds(.52f);
                Click(canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(mask => mask.AttachWindow == popup).Button, new Vector2(16, 16));
                yield return WaitClosed();
                PreviewRequire(windows.WindowCount == 2 && previews.Count == 1 && detailOwner.Count == 1 && previewRoot,
                    "Native nested-detail close returns to the same actual preview");
                active = previewRoot; popup = previewRoot.GetComponent<WorldPopupWindow>();
                Click(canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(mask => mask.AttachWindow == popup).Button, new Vector2(16, 16));
                yield return WaitClosed();
                PreviewRequire(previews.Count == 0 && windows.WindowCount == 1 && detailRoot,
                    "Native preview close recycles its icon and returns to the still-live original detail");
                active = detailRoot; popup = detailRoot.GetComponent<WorldPopupWindow>();
                Click(canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(mask => mask.AttachWindow == popup).Button, new Vector2(16, 16));
                yield return WaitClosed();
                PreviewRequire(detailOwner.Count == 0 && File.ReadAllText(profiles.GetProgressPath(slot)) == saved
                    && Newtonsoft.Json.JsonConvert.SerializeObject(source) == sourceBefore,
                    "Repeated complete try-on navigation preserves the real profile and source appearance");
            }
            var preparing = previews.Show(costume); previews.Dispose(); previews.Dispose(); yield return null;
            PreviewRequire(!preparing && previews.Count == 0 && windows.WindowCount == 0, "Preparing-preview disposal cancels the original popup without leaving render or icon owners");
            detailOwner.Dispose(); parts.Dispose(); actors.Dispose(); sequences.Dispose();
            ((IDisposable)items).Dispose(); OfficialWwiseEvent.Host = previousSound;
            profilePlayer.Dispose(); profilePlayer = null; UnityEngine.Object.Destroy(homeRoot); yield return null;
            PreviewRequire(File.ReadAllText(profiles.GetProgressPath(slot)) == saved
                && OfflineMainlineProgressSession.OpenCharacter(profiles, slot).InventoryCount(costume) == 0,
                "Cold restoration confirms that viewing and trying on the unowned costume never grants or equips it");
        }
        PreviewRequire(errors == 0, "Original models, animation changes, nested callbacks and disposal produce no runtime errors");
        HomeCurrencyWindowsNativeValidation.AppearancePreviewFinished = true;
    }
}
