using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.HomeAppearanceItems;
using Zjcs.Offline.HomeAppearanceDetails;
using Zjcs.Official.AppearanceDetailUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int AppearanceDetailChecks;
    internal static bool AppearanceDetailFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "rebate-appearancedetail-result.json"),
            new JObject { { "passed", AppearanceDetailFinished }, { "checks", AppearanceDetailChecks },
                { "scope", "Complete original appearance detail, actual male/female profiles and selected costume metadata, fashion value, sex-gray/conflict feedback, native pointer/lifecycle and save protection. Try-on navigation is verified at the window-owner boundary; the actual preview/model and award/airship integration remain pending." } }.ToString());
        message = "REBATE_APPEARANCEDETAIL_NATIVE_PASSED: " + AppearanceDetailChecks;
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    partial void SelectAdditionalExercise(ref IEnumerator exercise) => exercise = ExerciseAppearanceDetail();
    void AppearanceDetailRequire(bool value, string message)
    { Require(value, message); Debug.Log("REBATE_APPEARANCEDETAIL_CHECK(" + (++HomeCurrencyWindowsNativeValidation.AppearanceDetailChecks) + "): " + message); }

    IEnumerator ExerciseAppearanceDetail()
    {
        var native = OfficialAppearanceDetailAssets.LoadDefault();
        var data = JObject.Parse(native.data.text);
        var ordinaryData = JObject.Parse(Resources.Load<TextAsset>("HomeAirship/Rebate/rebate-item-details").text);
        var texts = ordinaryData["Texts"].ToDictionary(row => (string)row["Key"], row => (string)row["Value"]);
        foreach (var row in JObject.Parse(native.texts.text).Properties()) texts[row.Name] = (string)row.Value;
        Func<string, string> localize = key => texts.TryGetValue(key, out string value) ? value : assets.Text(key);
        var images = Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/RebateItemImages");
        var loader = new OfflineProfessionImageResourceLoader(images);
        var detailType = Type.GetType("Zjcs.Presentation.Home.OfflineNativeItemDetails, Zjcs.Presentation.Home", true);
        string saves = Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "appearance-detail-saves-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(saves);
        var profiles = new ProfileSlotCatalog(saves);
        var messageType = Type.GetType("Zjcs.Presentation.Home.NativeSystemMessageOwner, Zjcs.Presentation.Home", true);
        var nativeMessages = canvas.gameObject.AddComponent(messageType);
        messageType.GetMethod("Initialize", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(nativeMessages, new object[] { localize });
        var showMessage = messageType.GetMethod("Show", BindingFlags.Instance | BindingFlags.NonPublic);
        foreach (var sex in new[] { Sex.Male, Sex.Female })
        {
            string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot);
            draft.name = "原生外观详情"; draft.body_type = sex == Sex.Male ? "male" : "female";
            AppearanceDetailRequire(creation.TryCreateCharacter(slot, draft, out string error), "Actual isolated " + sex + " profile: " + error);
            profile = OfflineMainlineProgressSession.OpenCharacter(profiles, slot); slots = profiles; profileSlot = slot;
            profilePlayer = new OfflineHomeCurrencyPlayer(profile);
            var icons = new OfflineHomeAppearanceItemIcons(() => sex, () => DateTime.UtcNow);
            int previewCount = 0, previewId = 0, messages = 0; string messageKey = null;
            var service = new OfflineHomeAppearanceDetailServices(icons, () => sex,
                id => { previewCount++; previewId = id; }, key => {
                    messages++; messageKey = key; showMessage.Invoke(nativeMessages, new object[] { localize(key) });
                });
            var owner = new OfflineHomeAppearanceDetailWindow(windows);
            var details = (IItemDetailBindings)Activator.CreateInstance(detailType, BindingFlags.Instance | BindingFlags.NonPublic, null,
                new object[] { "HomeAirship/Rebate/rebate-item-details", this, loader,
                    (Func<GameObject, Transform, GameObject>)owner.Instantiate, (Action<GameObject>)windows.Close, localize, null }, null);
            string saved = File.ReadAllText(profiles.GetProgressPath(slot));
            foreach (int id in new[] { 36000, 36100, 36000 })
            {
                var root = owner.Show(id, 0, details, service, localize);
                yield return Open(root);
                AppearanceDetailRequire(owner.Count == 1 && windows.WindowCount == 1
                    && root.GetComponentsInChildren<MonoBehaviour>(true).All(value => value),
                    "All authored appearance components resolve in the actual window owner: " + sex + "/" + id);
                var appearance = root.GetComponent<AppearanceItemDetailDialog>();
                var ordinary = root.GetComponent<ItemDetailDialog>();
                var info = service.GetItemInfo(id); var definition = details.Detail(id);
                AppearanceDetailRequire(ordinary.ItemInfo.ClassId == id && ordinary.NameText.Text == texts[definition.NameKey]
                    && ordinary.DescText.Text == texts[definition.DescriptionKey] && ordinary.FuncDescText.Text == texts[definition.FunctionDescriptionKey],
                    "The original nested ordinary detail retains the exact selected name, description and function text");
                AppearanceDetailRequire(ordinary.ItemImage.sprite == details.LoadSprite(definition.Info.Icon)
                    && ordinary.ItemImage.sprite.texture && ordinary.QualityBg.sprite && !ordinary.ItemSourceObj.activeSelf,
                    "Actual selected item/quality sprites render with the proven native hidden-source branch");
                var group = data["FashionGroups"].Single(row => row["FashionItemTypeList"].Any(type => (int)type == (int)info.ItemType));
                int qualityIndex = group["FashionQualityList"].Select((value, index) => new { value, index }).Single(row => (int)row.value == (int)info.Quality).index;
                long fashion = (long)group["FashionExpList"][qualityIndex];
                var fashionText = Field<WorldMultiLanguageText>(appearance, "mAppearanceValueText");
                AppearanceDetailRequire(service.HasConfigFashionExp(id, info.ItemType, info.Quality)
                    && service.GetConfigFashionExp(id, info.ItemType, info.Quality) == fashion
                    && fashionText.gameObject.activeInHierarchy && fashionText.Text == "+" + fashion,
                    "The native fashion value uses the actual original group/type/quality and +{0} formatting");
                var sexGo = Field<ItemDetailDialogSexGo>(appearance, "mSexGo");
                foreach (var row in Field<System.Collections.Generic.List<ItemDetailDialogSexGo.SexData>>(sexGo, "mSexDatas"))
                {
                    bool conflict = service.GetAppearanceInfo(id).IsUseSpine && !service.GetAppearanceInfo(id).SkinDict.ContainsKey(row.Sex);
                    var image = row.SexGo.GetComponentsInChildren<Image>(true).First();
                    AppearanceDetailRequire(image.material == (conflict ? native.imageGray : image.defaultMaterial),
                        "The original sex indicator uses its actual gray material/restoration: " + row.Sex);
                }
                int beforePreview = previewCount, beforeMessages = messages;
                var button = Field<Button>(appearance, "mTryDressBtn");
                AppearanceDetailRequire(button.gameObject.activeInHierarchy && button.IsInteractable(), "The authored try-dress target remains interactive");
                Capture("rebate-appearancedetail-" + sex + "-" + id + "-native.png");
                Click(button);
                bool permitted = service.GetAppearanceCanUseBySex(id, sex);
                AppearanceDetailRequire(permitted ? previewCount == beforePreview + 1 && previewId == id && messages == beforeMessages
                    : messages == beforeMessages + 1 && messageKey == "ui_appearance_gift_not_try" && previewCount == beforePreview,
                    "Actual native pointer dispatch follows the original sex-allowed preview or localized rejection branch");
                if (!permitted)
                {
                    yield return new WaitForSeconds(.35f);
                    var messageText = (TMPro.TextMeshProUGUI)messageType.GetProperty("Text", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(nativeMessages);
                    AppearanceDetailRequire(messageText.gameObject.activeInHierarchy && messageText.text == localize("ui_appearance_gift_not_try"),
                        "The original system-message panel renders the exact sex-restriction text above the detail");
                    Capture("rebate-appearancedetail-" + sex + "-rejection-native.png");
                }
                var mask = canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value => value.AttachWindow == popup);
                yield return new WaitForSeconds(.52f); Click(mask.Button, new Vector2(16, 16)); yield return WaitClosed();
                AppearanceDetailRequire(owner.Count == 0 && windows.WindowCount == 0
                    && File.ReadAllText(profiles.GetProgressPath(slot)) == saved,
                    "Native close animation releases the window and preserves the actual saved inventory/appearance");
                if (!permitted)
                {
                    var messageRoot = (GameObject)messageType.GetProperty("Root", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(nativeMessages);
                    var panel = messageRoot.GetComponent(Type.GetType("Zjcs.Official.SystemMessages.SystemMsgPanel, Zjcs.Official.SystemMessages", true));
                    yield return new WaitForSeconds((float)panel.GetType().GetField("ShowStayTime").GetValue(panel) + .5f);
                }
            }
            var preparing = owner.Show(36100, 0, details, service, localize);
            owner.Dispose(); owner.Dispose(); yield return null;
            AppearanceDetailRequire(!preparing && owner.Count == 0 && windows.WindowCount == 0,
                "Disposal cancels a preparing original popup and releases its owner exactly once");
            profilePlayer.Dispose(); profilePlayer = null;
            var restored = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
            AppearanceDetailRequire(File.ReadAllText(profiles.GetProgressPath(slot)) == saved && restored.InventoryCount(36000) == profile.InventoryCount(36000)
                && restored.InventoryCount(36100) == profile.InventoryCount(36100), "Cold profile restoration preserves both actual costume quantities");
        }
        UnityEngine.Object.Destroy(nativeMessages); yield return null;
        AppearanceDetailRequire(errors == 0, "Repeated appearance details have no runtime errors");
        HomeCurrencyWindowsNativeValidation.AppearanceDetailFinished = true;
    }
}
