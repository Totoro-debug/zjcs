using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Validation.TreasureGifts
{
    public static class TreasureGiftPanelSourceValidation
    {
        static int checks;
        static void Check(bool value, string detail) { checks++; if (!value) throw new InvalidOperationException(detail); }
        public static void Run()
        {
            try {
                string work = Environment.GetEnvironmentVariable("ZJCS_TREASURE_GIFTS_OUTPUT");
                if (string.IsNullOrEmpty(work) || !File.Exists(Path.Combine(work, ".zjcs-validation.json")))
                    throw new InvalidOperationException("Use an owned isolated validation workspace.");
                string root = Path.Combine(work, "panel-source-saves-" + Guid.NewGuid().ToString("N"));
                var creation = CharacterCreationOfflineService.OpenDefault(root); string slot = creation.CreateSlot();
                var draft = creation.OpenDraft(slot); draft.name = "古遗物馈赠";
                Check(creation.TryCreateCharacter(slot, draft, out string error), error);
                Check(creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out error), error);
                var profiles = new ProfileSlotCatalog(root); var profile = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
                string file = profiles.GetProgressPath(slot); var rules = OfflineTreasureCatalog.Load();
                var gifts = new OfflineTreasureGiftService(profile, OfflineTreasureGiftCatalog.LoadDefault(), rules);
                var configuration = JObject.Parse(Resources.Load<TextAsset>("PetGacha/score-reward-ui").text);
                bool limited = true; int failed = 0, completed = 0, changed = 0;
                var blackboards = new List<AchievementPanelBlackboardKey>();
                Func<OfflineTreasureGiftService, OfflineTreasureAchievementPanelSource> make = service =>
                    new OfflineTreasureAchievementPanelSource(service, (int)configuration["panelShowCount"], () => limited,
                        configuration["sameTypeAchievementTypes"].Values<int>(),
                        (item, parent) => throw new InvalidOperationException("Icons belong to the native page owner."),
                        icon => throw new InvalidOperationException("No native icon was borrowed in this data adapter fixture."),
                        message => throw new InvalidOperationException(message), result => failed++);
                byte[] before = File.ReadAllBytes(file); var source = make(gifts);
                var nativeKeys = JArray.Parse(File.ReadAllText(Path.Combine(work, "gift-native-tab-keys.json"))).Values<int>().ToArray();
                Check(nativeKeys.Contains(0), "The original native prefab retains its inactive None tab.");
                foreach (int type in nativeKeys) {
                    var key = source.CreateKey(type, "");
                    Check(key.AchievementType == type && (type != 0 || source.GetGroups(key, false).Count == 0),
                        "Every actual serialized native tab key, including inactive None, initializes without inventing groups.");
                }
                Check(source.AchievementGroupLimited, "Original group availability is read from the enclosing live host.");
                limited = false; Check(!source.AchievementGroupLimited, "Group availability is not cached at window creation.");
                source.Changed += () => { Check(File.Exists(file), "Refresh follows a durable profile."); changed++; };
                source.BlackboardChanged += key => blackboards.Add(key);
                int starGroup = gifts.Catalog.Groups(15).Single(), sandGroup = gifts.Catalog.Groups(71).Single();
                var starKey = source.CreateKey(15, null); var sandKey = source.CreateKey(71, "");
                var stars = source.GetGroups(starKey, false).Single(); var sands = source.GetGroups(sandKey, false).Single();
                Check(stars.Count == gifts.Catalog.Count(starGroup) && sands.Count == gifts.Catalog.Count(sandGroup), "Both tabs preserve original lazy group sizes.");
                Check(stars[0].Title.key == "ui_achievement_title_TreasureStarCount"
                    && sands[0].Content.key == "ui_achievement_content_TreasureTimeSandCostItem", "Original type-specific title and content keys.");
                Check(stars[0].ProgressKey.Value.Matches(new AchievementPanelBlackboardKey(12, "ALL"))
                    && sands[0].ProgressKey.Value.Matches(new AchievementPanelBlackboardKey(64, "ALL")), "Original distinct blackboard identities.");
                Check(!stars[0].CanGetReward && !sands[0].CanGetReward && !stars[0].AlreadyGotReward
                    && File.ReadAllBytes(file).SequenceEqual(before), "Creating and reading either tab cannot create records or write a save.");
                foreach (var key in new[] { new AchievementPanelKey(66), new AchievementPanelKey(15, sandGroup), new AchievementPanelKey(71, json: "{}") }) {
                    bool rejected = false;
                    try { source.GetGroups(key, false); } catch (ArgumentOutOfRangeException) { rejected = true; } catch (NotSupportedException) { rejected = true; }
                    Check(rejected, "An unrelated type, foreign group or unbound parameter cannot borrow another gift tab.");
                }
                int treasure = rules.Treasures[0].ClassId;
                Check(profile.ApplyInventoryTransaction("gift-panel:seed", save => {
                    save.Player.Inventory.Add(new OfflineItemStack { ItemId = treasure, Count = 1 });
                    save.Player.CharacterProperties.Treasures.Add(new OfflineCharacterTreasure { ClassId = treasure, Star = checked((int)gifts.Catalog.Get(starGroup, 0).Target) });
                }).IsApplied, "Seed an actually owned treasure in the isolated role.");
                before = File.ReadAllBytes(file); source.Synchronize();
                Check(changed == 1 && blackboards.Count == 1 && blackboards[0].Type == 12
                    && stars[0].CanGetReward && stars[0].Progress.Value.currentValue == gifts.Catalog.Get(starGroup, 0).Target
                    && File.ReadAllBytes(file).SequenceEqual(before), "An existing lazy row sees live star progress and refreshes only its original blackboard without writing.");
                source.Synchronize(); Check(changed == 1 && blackboards.Count == 1, "Unchanged observations emit no duplicate refresh.");
                var reward = gifts.Catalog.Get(starGroup, 0).Rewards;
                var balances = reward.ToDictionary(row => row.Key, row => profile.InventoryCount(row.Key));
                source.Claim(starGroup, 1, false, () => {
                    completed++; Check(gifts.ReadGroup(starGroup).GotRewardMaxIndex == 0
                        && File.ReadAllText(file).Contains("treasure-gift-"), "Native success callback sees the committed checkpoint and request receipt.");
                });
                Check(completed == 1 && failed == 0 && changed == 2 && stars[0].AlreadyGotReward && !stars[0].CanGetReward,
                    "Claim through the panel source updates the live row only after the actual transaction.");
                foreach (var item in reward) Check(profile.InventoryCount(item.Key) == balances[item.Key] + item.Value, "Panel source grants exact original reward inventory.");
                before = File.ReadAllBytes(file); source.Claim(starGroup, 1, false, () => completed++);
                Check(completed == 1 && failed == 1 && File.ReadAllBytes(file).SequenceEqual(before), "An unavailable next gift invokes failure without native success or a file write.");
                Check(profile.ApplyInventoryTransaction("gift-panel:sands", save => save.Player.CharacterProperties.TreasureStrengtheningSandsSpent = gifts.Catalog.Get(sandGroup, 0).Target).IsApplied,
                    "Seed the independently confirmed strengthening counter.");
                source.Synchronize(); Check(blackboards.Count == 2 && blackboards.Last().Type == 64
                    && sands[0].CanGetReward && stars[0].AlreadyGotReward, "Strengthening refresh cannot switch the star tab's progress or claim state.");
                var coldProfile = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
                var cold = make(new OfflineTreasureGiftService(coldProfile, gifts.Catalog, rules)); before = File.ReadAllBytes(file);
                Check(cold.GetGroups(starKey, false).Single()[0].AlreadyGotReward
                    && cold.GetGroups(sandKey, false).Single()[0].CanGetReward && File.ReadAllBytes(file).SequenceEqual(before),
                    "Cold panel source restoration retains both independent tabs and remains read-only.");
                Debug.Log("TREASURE_GIFTS_RUNTIME_PASSED: " + checks + " panel-source checks; original tab keys/text/blackboards, lazy live groups, durable actual-profile claims, failure callbacks, refresh isolation and cold restoration. Native rendering and the workbench entrance are separate scopes.");
                EditorApplication.Exit(0);
            }
            catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        }
    }
}
