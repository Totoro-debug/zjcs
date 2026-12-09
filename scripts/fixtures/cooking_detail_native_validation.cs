using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Cooking;
using Zjcs.Offline.CookingUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.Cooking;
using Zjcs.Official.CookingDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object = UnityEngine.Object;

public static partial class HomeCurrencyWindowsNativeValidation
{
    static partial void AdditionalResult(ref string message)
    {
        message = Environment.GetEnvironmentVariable("ZJCS_COOKING_FORMULA_NATIVE") == "1"
            ? "COOKING_FORMULA_NATIVE_PASSED: original complete formula detail, actual inventory learning through pointer input, original state feedback and cold save restoration. Main-city entry, source navigation and Windows Player remain pending."
            : "COOKING_DETAIL_NATIVE_PASSED: original efficiency window, committed role use counts and cold reload, native tier pool and source fonts before activation, original show/hide clips, sorting and pointer mask close. Complete cooking entry, consumption and Windows Player remain pending.";
    }
}

public sealed class CookingInactiveActivationProbe : MonoBehaviour
{
    public bool Ready, Awoke, ReadyWhenAwake;
    void Awake() { Awoke = true; ReadyWhenAwake = Ready; }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    static string CookingOutput => Environment.GetEnvironmentVariable("ZJCS_COOKING_DETAIL_OUTPUT");
    int cookingChecks, cookingClones;
    partial void SelectAdditionalExercise(ref IEnumerator exercise) => exercise = Environment.GetEnvironmentVariable("ZJCS_COOKING_FORMULA_NATIVE") == "1"
        ? CookingFormulaExercise() : CookingEfficiencyExercise();
    void CookingRequire(bool value, string message) { cookingChecks++; Require(value, message); }
    IEnumerator CookingEfficiencyExercise()
    {
        yield return CheckInactiveCookingFactory();
        var cooking = OfficialCookingCatalog.LoadDefault();
        var ui = OfflineCookingAssets.LoadDefault();
        var detailAssets = OfflineCookingDetailAssets.LoadDefault();
        var effects = OfflineCookingEffectCatalog.LoadDefault();
        var config = OfflineCookingDetailConfiguration.LoadDefault();
        string Raw(string key) => config.Texts.TryGetValue(key, out var value) ? value
            : detailAssets.Words.TryGetValue(key, out value) ? value : ui.Texts.TryGetValue(key, out value) ? value : assets.Text(key);
        var replacer = new WorldTextReplacer(Raw);
        string Text(string key) => replacer.ReplaceText(Raw(key));
        string saves = Path.Combine(CookingOutput, "isolated-saves");
        var creation = CharacterCreationOfflineService.OpenDefault(saves);
        string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "原生料理";
        CookingRequire(creation.TryCreateCharacter(slot, draft, out string error)
            && creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out error), "Create an isolated actual role: " + error);
        var profiles = new ProfileSlotCatalog(saves);
        var role = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
        int id = cooking.Recipes.First(row => effects.TryGetTiers(row.id, out var tiers) && tiers.Count > 1).id;
        CookingRequire(effects.TryGetTiers(id, out var sourceTiers), "Read the original effect tiers.");
        long later = sourceTiers[1].StartCount - 1;
        foreach (long count in new[] { 0L, later }) {
            CookingRequire(role.ApplyInventoryTransaction("cooking-native-setup:" + count, save => {
                save.Player.CharacterProperties.CookingUses.Clear();
                save.Player.CharacterProperties.CookingUses.Add(new OfflineCookingUse { CookingId = id, UseTimes = count });
            }).IsApplied, "Save isolated role setup, not a substitute for consuming food.");
            // Reopen a separate real session to ensure the UI reads disk state.
            role = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
            string before = JsonUtility.ToJson(role.Save);
            using var player = new OfflineCookingPlayerView(role, cooking, ui, () => 1000, _ => false, _ => false, () => { });
            var holder = new GameObject("Inactive actual cooking icon owner", typeof(RectTransform)); holder.SetActive(false);
            using var iconFactory = new OfflineInactiveUiFactory(holder.transform, "Inactive unused icon boundary", _ => throw new InvalidOperationException("Efficiency window must not request item icons."));
            using var icons = new OfflineNativeMaterialIcons(ui.IconConfig, ui.Item, info => ui.Item(info.ClassId).ItemType,
                ui.TypePrefab, ui.IdPrefab, holder.transform, (prefab, parent, reset, on) => iconFactory.Create(prefab, parent, false, reset, on), ui.LightRed);
            var descriptions = new OfflineCookingDescriptions(cooking, effects, Text,
                (key, args) => string.Format(Text(key), args), () => true,
                _ => throw new InvalidOperationException("Efficiency window does not query status scope qualification."));
            using var services = new OfflineCookingDetailServices(player, cooking, effects, config, descriptions, new OfflineCookingDetailContext {
                Icons = icons, PlayerAvailable = () => true, Text = Text,
                DisplayRemainTimes = _ => throw new InvalidOperationException("Efficiency window does not query temporary buff state."),
                Red = () => assets.LightRed, PopupEntry = _ => throw new InvalidOperationException("Unexpected entry action."),
                PopupFullEffect = (_, __) => throw new InvalidOperationException("Efficiency is already the active window."),
                TradeLimited = () => false, TradingInteractionLimited = () => false, TradeLimitText = () => throw new InvalidOperationException("Unexpected trade action."),
                Broadcast = _ => throw new InvalidOperationException("Unexpected broadcast action."),
                PopupAuctionSell = () => throw new InvalidOperationException("Unexpected auction action."),
                PopupSplit = (_, __) => throw new InvalidOperationException("Unexpected split action."), Close = windows.Close
            });
            var view = new OfflineCookingDetailView();
            var images = new OfflineProfessionImageResourceLoader(ui.Images);
            int initialClones = cookingClones;
            var root = windows.Popup(detailAssets.Efficiency, Text, node => {
                view.Bind(node, new OfflineCookingDetailViewContext {
                    Services = services, Images = images, Font = OfflineHomeHudAssets.LoadDefault().defaultFont, Localize = Text,
                    BindNativeTree = child => {
                        CookingRequire(!child.activeInHierarchy, "Inject original detail/pool before activation.");
                        if (child != node) {
                            var probe = child.AddComponent<CookingInactiveActivationProbe>(); probe.Ready = true;
                            CookingRequire(!probe.Awoke, "Original pooled clone Awake waits for role injection."); cookingClones++;
                        }
                    }
                });
            }, node => node.GetComponent<CookingPropEffectFullDialog>().Init(id));
            yield return Open(root); yield return null;
            var rows = root.GetComponentsInChildren<CookingPropEffectFullItem>(false);
            CookingRequire(rows.Length == sourceTiers.Count && cookingClones - initialClones >= sourceTiers.Count,
                "Every original tier is rendered through the configured pool.");
            foreach (var row in rows) {
                var original = sourceTiers.Single(tier => tier.StartCount == row.Info.StartCount);
                int index = sourceTiers.ToList().IndexOf(original);
                var expected = original.InRange(count + 1) ? CookingPropEffectFullItem.DisplayType.Active
                    : index % 2 == 1 ? CookingPropEffectFullItem.DisplayType.Dark : CookingPropEffectFullItem.DisplayType.Light;
                CookingRequire(Field<WorldStateSwitcher<CookingPropEffectFullItem.DisplayType>>(row, "mStateSwitcher").State == expected,
                    "Original highlight follows next-use tier and alternating background states.");
                var probe = row.GetComponent<CookingInactiveActivationProbe>();
                CookingRequire(probe && probe.Awoke && probe.ReadyWhenAwake, "Pooled native row activates after injection.");
                string range = original.HasEnd ? string.Format(Text("ui_cooking_prop_effect_range1"), original.StartCount, original.EndCount)
                    : string.Format(Text("ui_cooking_prop_effect_range2"), original.StartCount);
                CookingRequire(Field<WorldMultiLanguageText>(row, "mRangeTxt").GetComponent<TMP_Text>().text == range,
                    "Rendered original range labels use actual tier boundaries.");
                CookingRequire(Field<WorldMultiLanguageText>(row, "mEfficiencyTxt").GetComponent<TMP_Text>().text == services.PercentText(original.Efficiency),
                    "Rendered original percentages use the shared formatter.");
            }
            CookingRequire(root.GetComponentsInChildren<TMP_Text>(true).All(text => !text.font || text.font.sourceFontFile), "Native detail uses configured source fonts.");
            CookingRequire(root.GetComponentsInChildren<TMP_Text>(false).Any(text => text.text.Contains("当前已使用数量") && text.text.Contains(count.ToString())),
                "Native rule text displays the cold-restored actual use count.");
            CookingRequire(JsonUtility.ToJson(role.Save) == before, "Opening original detail never mutates the role.");
            CookingCapture("cooking-efficiency-" + count + ".png");
            var mask = canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value => value.AttachWindow == popup);
            // Preserve the original half-second mask anti-mistouch interval.
            yield return new WaitForSeconds(.55f);
            Click(mask.Button, new Vector2(12, 12));
            yield return WaitClosed(); view.Dispose(); Object.Destroy(holder); yield return null;
            CookingRequire(!canvas.GetComponentsInChildren<WorldWindowBlurMask>().Any(value => value.AttachWindow), "Original close releases its attached blur mask.");
        }
        File.WriteAllText(Path.Combine(CookingOutput, "result.json"), "{\"success\":true,\"checks\":" + cookingChecks + ",\"pooledClones\":" + cookingClones + "}");
    }
    IEnumerator CheckInactiveCookingFactory()
    {
        var owner = new GameObject("Scaled cooking factory owner", typeof(RectTransform));
        owner.transform.localPosition = new Vector3(7, 9, 0); owner.transform.localScale = new Vector3(2, 3, 1);
        var sourceParent = new GameObject("Inactive source only", typeof(RectTransform)); sourceParent.SetActive(false);
        var source = new GameObject("Lifecycle source", typeof(RectTransform));
        source.SetActive(false); source.AddComponent<CookingInactiveActivationProbe>(); source.transform.SetParent(sourceParent.transform, false);
        source.transform.localPosition = new Vector3(11, 13, 0); source.transform.localScale = new Vector3(.8f, .7f, 1); source.SetActive(true);
        using var factory = new OfflineInactiveUiFactory(owner.transform, "Inactive shared factory", node => {
            var probe = node.GetComponent<CookingInactiveActivationProbe>();
            CookingRequire(!probe.Awoke, "Shared cloning does not run Awake before binding."); probe.Ready = true;
            CookingRequire(!node.activeSelf && !node.activeInHierarchy, "Shared factory binds active prefab without an activation interval.");
        });
        var local = factory.Create(source, owner.transform, false, false, false);
        CookingRequire(!local.activeSelf && !local.GetComponent<CookingInactiveActivationProbe>().Awoke
            && local.transform.localPosition == source.transform.localPosition && local.transform.localScale == source.transform.localScale,
            "Inactive result preserves local transform and defers Awake under an active parent.");
        local.SetActive(true); CookingRequire(local.GetComponent<CookingInactiveActivationProbe>().ReadyWhenAwake, "First activation observes completed binding.");
        var world = factory.Create(source, owner.transform, true);
        CookingRequire(Vector3.Distance(world.transform.position, source.transform.position) < .001f
            && Vector3.Distance(world.transform.lossyScale, source.transform.lossyScale) < .001f, "World-parenting retains the original source transform.");
        var reset = factory.Create(source, owner.transform, false, true);
        CookingRequire(reset.transform.localPosition == Vector3.zero && reset.transform.localScale == Vector3.one, "Requested reset occurs before activation.");
        Object.Destroy(owner); Object.Destroy(sourceParent); yield return null;
    }
    void CookingCapture(string name)
    {
        Canvas.ForceUpdateCanvases(); cameraUi.Render(); var previous = RenderTexture.active; RenderTexture.active = target;
        var texture = new Texture2D(target.width, target.height, TextureFormat.RGB24, false);
        texture.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0); texture.Apply();
        File.WriteAllBytes(Path.Combine(CookingOutput, name), texture.EncodeToPNG()); RenderTexture.active = previous; Object.Destroy(texture);
    }
}
