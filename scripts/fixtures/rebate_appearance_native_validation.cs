using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.HomeAppearanceItems;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.HomeCartWindowsUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Commerce;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int AppearanceChecks;
    internal static bool AppearanceFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "rebate-appearance-result.json"),
            new JObject { { "passed", AppearanceFinished }, { "checks", AppearanceChecks },
                { "scope", "Original appearance icon factory, actual cash-rebate awards of both costumes in male/female profiles, saved item metadata, native row rendering, count/time/selection/sex/clear behavior and lifecycle. Specialized detail/try-on, full take/confirmation integration, airship entries and Windows Player remain pending." } }.ToString());
        message = "REBATE_APPEARANCE_NATIVE_PASSED: " + AppearanceChecks;
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    partial void SelectAdditionalExercise(ref IEnumerator exercise) => exercise = ExerciseAppearance();
    void AppearanceRequire(bool value, string message)
    { Require(value, message); Debug.Log("REBATE_APPEARANCE_CHECK(" + (++HomeCurrencyWindowsNativeValidation.AppearanceChecks) + "): " + message); }
    static Type AppearanceHomeType(string name) => Type.GetType("Zjcs.Presentation.Home." + name + ", Zjcs.Presentation.Home", true);
    static void AppearanceSet(object owner, string name, object value)
        => owner.GetType().GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).SetValue(owner, value);

    IEnumerator ExerciseAppearance()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        string saves = Path.Combine(work, "appearance-saves-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(saves);
        var profiles = new ProfileSlotCatalog(saves);
        var originals = OfficialHomeAppearanceItemAssets.LoadDefault();
        var originalData = JObject.Parse(originals.data.text);
        var mesh = Resources.Load<GameObject>("HomeAirship/Rebate/AwardPanel").GetComponentInChildren<UIMesh>(true).Mesh;
        AppearanceRequire(mesh && mesh.vertexCount == 4 && mesh.GetIndices(0).Length == 6,
            "The verified native award geometry is imported before rendering");
        foreach (var sex in new[] { Sex.Male, Sex.Female })
        {
            string slot = creation.CreateSlot();
            var draft = creation.OpenDraft(slot); draft.name = "原生外观奖励"; draft.body_type = sex == Sex.Male ? "male" : "female";
            AppearanceRequire(creation.TryCreateCharacter(slot, draft, out string error), "Actual isolated " + sex + " creation: " + error);
            AppearanceRequire(creation.TrySetInitialWeapon(slot, sex == Sex.Male ? 200 : 201, out error), "Actual saved weapon: " + error);
            var selected = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
            profile = selected; slots = profiles; profileSlot = slot;
            profilePlayer = new Zjcs.Offline.HomeUI.OfflineHomeCurrencyPlayer(selected);
            var commerceRoot = new GameObject("ActualAppearanceCommerce");
            var runtime = commerceRoot.AddComponent<CommerceFeatureRuntime>(); runtime.PersistentRoot = saves; runtime.OpenProfile(slot, selected);
            var homeRoot = new GameObject("ActualAppearanceIconOwner"); homeRoot.SetActive(false);
            var home = homeRoot.AddComponent(AppearanceHomeType("HomeFeatureRuntime"));
            AppearanceSet(home, "profile", selected); AppearanceSet(home, "slotId", slot); AppearanceSet(home, "savesRoot", saves);
            var rules = Type.GetType("Zjcs.Offline.Home.OfficialHomeRules, Zjcs.Offline.Home", true);
            AppearanceSet(home, "rules", rules.GetMethod("LoadDefault").Invoke(null, null));
            AudioClip lastClip = null; GameObject lastEmitter = null;
            Action<AudioClip, GameObject> post = (clip, emitter) => { Require(clip && emitter, "Actual native appearance sound"); lastClip = clip; lastEmitter = emitter; Post(clip, emitter); };
            var images = Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/RebateItemImages");
            object icons = Activator.CreateInstance(AppearanceHomeType("OfflineHomeBedAwards"), new object[] { home, canvas, post, new[] { 16, 36000, 36100 }, images });
            var factory = new OfflineHomeAppearanceItemIcons(() => sex, () => DateTime.UtcNow);
            icons.GetType().GetProperty("ExtraItemInfo").SetValue(icons, (Func<int, ItemInfo>)factory.TryGetInfo);
            icons.GetType().GetProperty("ExtraItemIconPrefab").SetValue(icons, (Func<ItemInfo, GameObject>)factory.TryGetPrefab);
            icons.GetType().GetProperty("BindExtraItemIcon").SetValue(icons, (Action<ItemIcon>)factory.BindIcon);
            icons.GetType().GetProperty("TryExtraText").SetValue(icons, (Func<string, string>)factory.TryText);
            icons.GetType().GetProperty("ExtraAudioClip").SetValue(icons, (Func<uint, AudioClip>)factory.TrySound);
            var previousSoundHost = OfficialWwiseEvent.Host;
            OfficialWwiseEvent.Host = (IProfessionSoundHost)icons;
            var itemServices = (IHomeAwardItemServices)icons; var catalog = (IHomeAwardCatalog)icons;
            var text = (Func<string, string>)Delegate.CreateDelegate(typeof(Func<string, string>), icons, "Text");
            int expectedAppearance = sex == Sex.Male ? 36000 : 36100;
            AppearanceRequire(ReferenceEquals(catalog.GetItemInfo(expectedAppearance), factory.TryGetInfo(expectedAppearance)),
                "The actual icon owner resolves specialized metadata before its ordinary projection");
            var info = (IAppendAppearanceItemInfo)catalog.GetItemInfo(expectedAppearance);
            AppearanceRequire(info.PartInfo is AppendAppearanceInfo && !info.IsTimeLimit && info.ItemTimeLimitInfo == null,
                "The fixed original selected appearance is permanent and keeps its linked append record");
            AppearanceRequire(factory.OriginalPrefabGuid(catalog.GetItemInfo(expectedAppearance)) == (string)originalData["Factory"]["SelectedPrefabGuid"]
                && factory.OriginalPrefabGuid(catalog.GetItemInfo(16)) == (string)originalData["Factory"]["DefPrefab"]["guid"]
                && factory.TryGetPrefab(catalog.GetItemInfo(16)) == null,
                "Original type override selects the authored appearance icon while the verified voucher uses the default branch");
            var services = (IHomeAwardPanelServices)Activator.CreateInstance(AppearanceHomeType("OfflineHomeAwardPanelServices"), new object[] {
                (Func<bool>)(() => runtime.IsOpen && runtime.OwnsProfile(selected)), itemServices,
                (Func<int, bool>)Delegate.CreateDelegate(typeof(Func<int, bool>), icons, "IsIgnoreShowAward"),
                (Func<int, bool>)(_ => false), (Action<GameObject>)(_ => { throw new InvalidOperationException("Selected rewards have no use action."); }),
                (Action<GameObject>)windows.Close });
            object owner = Activator.CreateInstance(AppearanceHomeType("OfflineHomeAwardPanel"), new object[] { windows, services, text });
            var product = runtime.Catalog.Data.vouchers.OrderByDescending(row => runtime.Catalog.MoneyCost(row.moneyCostId).currencyCost).First();
            while (runtime.CurrentCashRechargeValue < 3600)
                AppearanceRequire(runtime.Purchase(runtime.Quote("voucher", product.id, 0), CommercePaymentMethod.CashConfirmation).Code == CommerceTransactionCode.Applied,
                    "A successful actual cash order reaches the original appearance threshold");
            for (int round = 0; round < 2; round++)
            {
                if (round > 0) AppearanceRequire(runtime.Purchase(runtime.Quote("voucher", product.id, 0), CommercePaymentMethod.CashConfirmation).Code == CommerceTransactionCode.Applied,
                    "Further real cash creates an additional rebate difference");
                var receipt = runtime.ClaimCashRebate();
                Debug.Log("Actual native appearance receipt: " + receipt.Code + "; " + string.Join(",", receipt.Rewards.Select(value => value.Key + "=" + value.Value)));
                AppearanceRequire(receipt.Code == CommerceTransactionCode.Applied && receipt.Rewards.ContainsKey(16)
                    && (round == 0 ? receipt.Rewards.TryGetValue(36000, out long maleAmount) && maleAmount == 1
                        && receipt.Rewards.TryGetValue(36100, out long femaleAmount) && femaleAmount == 1 && receipt.Rewards.Count == 3 : receipt.Rewards.Count == 1),
                    "The original committed receipt grants both costumes once and later only the voucher difference");
                profilePlayer.SynchronizeCommittedPlayer();
                string saved = File.ReadAllText(profiles.GetProgressPath(slot));
                var rows = receipt.Rewards.Select(row => new AwardData { Catalog = catalog, AwardId = row.Key, Amount = row.Value }).ToList();
                var root = (GameObject)AppearanceHomeType("OfflineHomeAwardPanel").GetMethod("Show").Invoke(owner, new object[] { rows, null, null });
                active = root; popup = root.GetComponent<WorldPopupWindow>();
                yield return new WaitUntil(() => popup.State == WorldPopupWindow.EState.Show);
                var panel = root.GetComponent<AwardPanel>(); var content = Field<AwardContent>(panel, "mAwardContent");
                yield return new WaitUntil(() => content.ShowItemState == AwardContent.ShowItemStateType.ShowFinished);
                AppearanceRequire(root.GetComponentsInChildren<MonoBehaviour>(true).All(value => value), "Complete authored roots and specialized descendants have no missing scripts");
                var rendered = root.GetComponentsInChildren<HomeAwardIcon>();
                AppearanceRequire(rendered.Length == rows.Count && rendered.All(value => value.ItemIcon && receipt.Rewards.ContainsKey(value.ItemIcon.myInfo.ClassId)),
                    "Every committed reward creates its actual native item icon");
                AppearanceRequire(Field<List<AwardData>>(content, "mAwardList").All(value => receipt.Rewards[value.AwardId] == value.Amount),
                    "Every native reward row preserves the exact committed quantity");
                var appearances = root.GetComponentsInChildren<ItemIconAppendAppearance>();
                AppearanceRequire(round == 0 ? appearances.Select(value => value.myInfo.ClassId).OrderBy(value => value).SequenceEqual(new[] { 36000, 36100 }) : appearances.Length == 0,
                    "The original factory instantiates both authored costume icons only for the one-time appearance rewards");
                Capture("rebate-appearance-" + sex + "-" + round + "-native.png");
                foreach (var appearance in appearances)
                {
                    var originalInfo = appearance.myInfo;
                    AppearanceRequire(!appearance.IsSelected() && !Field<GameObject>(appearance, "mSexLimitObj").activeSelf,
                        "Original selected and sex-limit overlays begin inactive");
                    var rect = (RectTransform)appearance.transform;
                    var pointer = new PointerEventData(events) { position = RectTransformUtility.WorldToScreenPoint(cameraUi, rect.TransformPoint(rect.rect.center)), button = PointerEventData.InputButton.Left };
                    var hits = new List<RaycastResult>(); events.RaycastAll(pointer, hits);
                    AppearanceRequire(hits.Count > 0 && hits[0].gameObject.GetComponentInParent<ItemIcon>() == appearance && appearance.Button.IsInteractable(),
                        "The actual specialized icon receives the first native UI hit and exposes its original button");
                    var sound = appearance.GetComponent<UIClickSound>(); int beforeSound = sounds;
                    sound.OnPointerClick(pointer);
                    AppearanceRequire(sounds == beforeSound + 1 && factory.TrySound(sound.AkEvent.Id) == lastClip && lastEmitter == appearance.gameObject
                        && appearance.GetComponent<AudioSource>() && appearance.GetComponent<AudioSource>().isPlaying,
                        "The original click-sound component posts its restored real clip exactly once");
                    yield return null;
                    string beforeTime = appearance.myText.Text;
                    ((IHomeAwardAppearanceIcon)appearance).ShowRemainTime(7);
                    AppearanceRequire(appearance.myText.Text == beforeTime, "The original time-display interface leaves permanent appearances unchanged");
                    foreach (var probe in new[] { (hours: .01, amount: 1L, key: "time_hour"), (hours: 23.1, amount: 1L, key: "time_day"), (hours: 24.01, amount: 2L, key: "time_day") })
                    {
                        appearance.ShowRemainTime(TimeSpan.FromHours(probe.hours));
                        AppearanceRequire(appearance.myText.Text == string.Format(factory.TryText(probe.key), probe.amount),
                            "Original public duration formatter retains the hour/day ceiling boundary: " + probe.hours);
                    }
                    appearance.SetSelectedObjActive(true); appearance.SetSexLimitObjActive(true);
                    AppearanceRequire(appearance.IsSelected() && Field<GameObject>(appearance, "mSexLimitObj").activeSelf, "Original overlay state setters affect the authored objects");
                    appearance.Clear();
                    AppearanceRequire(!appearance.IsSelected() && !Field<GameObject>(appearance, "mSexLimitObj").activeSelf, "Original Clear resets both authored overlays");
                    appearance.Init(originalInfo);
                }
                yield return new WaitUntil(() => Field<bool>(panel, "mCanClose"));
                Click(Field<Button>(panel, "mCloseBtn"), new Vector2(16, 16));
                yield return new WaitUntil(() => !root);
                AppearanceRequire(windows.WindowCount == 0 && File.ReadAllText(profiles.GetProgressPath(slot)) == saved,
                    "Native award close releases the window without changing or re-awarding the actual save");
            }
            ((IDisposable)owner).Dispose(); yield return null;
            AppearanceRequire((bool)AppearanceHomeType("OfflineHomeAwardPanel").GetProperty("Released").GetValue(owner), "Native award owner releases all roots before its icon owner");
            OfficialWwiseEvent.Host = previousSoundHost;
            ((IDisposable)icons).Dispose(); profilePlayer.Dispose(); profilePlayer = null;
            runtime.CloseProfile(); UnityEngine.Object.Destroy(commerceRoot); UnityEngine.Object.Destroy(homeRoot); yield return null;
            var cold = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
            AppearanceRequire(cold.InventoryCount(36000) == 1 && cold.InventoryCount(36100) == 1, "Both costume ownership records remain exactly once after cold reload");
        }
        AppearanceRequire(errors == 0, "Both native appearance factory paths finish without runtime errors");
        HomeCurrencyWindowsNativeValidation.AppearanceFinished = true;
    }
}
