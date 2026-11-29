using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Combat.Official;
using Zjcs.Offline.Progression;
using Zjcs.Offline.Skills;
using Zjcs.Offline.State;
using Zjcs.Presentation.Combat;

namespace Zjcs.Presentation.Character
{
    public sealed partial class SkillPlayerValidation
    {
        private IEnumerator RunPassivePropertyFlow()
        {
            deadline = Time.realtimeSinceStartup + 600f;
            AudioListener.volume = 0f;
            int itemId = int.Parse(Environment.GetEnvironmentVariable("ZJCS_SKILLS_PASSIVE_ITEM") ?? "10500");
            int profession = int.Parse(Environment.GetEnvironmentVariable("ZJCS_SKILLS_PASSIVE_PROFESSION") ?? "1");
            Require(new[] { 1, 2, 3, 4, 6, 7, 8, 10, 11, 12, 13, 15, 16, 17 }.Contains(profession),
                "Passive fixture profession is outside the requested scope.");
            while (GameObject.Find("OfficialSaveSelectionPanel") == null) yield return null;
            var assets = OfficialCharacterAssetCatalog.LoadDefault();
            var skillRules = assets.LoadSkillRules();
            var definition = skillRules.Skills.Single(value => value.ClassId == itemId);
            Require(definition.ItemType == 101, "Passive fixture must use an original secret item.");
            bool fromPieces = Environment.GetEnvironmentVariable("ZJCS_SKILLS_PASSIVE_PIECES") == "1";
            int skinId = int.Parse(Environment.GetEnvironmentVariable("ZJCS_SKILLS_PASSIVE_SKIN") ?? "0");
            Require(skinId == 0 || itemId == 10571 && skinId == 39501,
                "The passive appearance diagnostic requires original Golden Fortress and its Xuanwu item.");
            int rank = definition.RankCosts.Select(value => value.CurrentRank).DefaultIfEmpty(definition.MaximumRank).Min();
            var slots = new ProfileSlotCatalog(saveRoot);
            string slot = slots.CreateSlot();
            var save = new OfflineMainlineSave();
            bool fourthPromotion = new[] { 4, 8, 13, 17 }.Contains(profession);
            int promotion = fourthPromotion ? 4 : new[] { 3, 7, 12, 16 }.Contains(profession) ? 3 : 2;
            save.Player.CharacterCreated = true;
            save.Player.CharacterName = "秘法验证";
            save.Player.SubRank = fourthPromotion ? 8 : 5;
            save.Player.Level = fourthPromotion ? skillRules.LevelLimits.Where(value =>
                value.SubRank == save.Player.SubRank && value.PlayerBlessLevel == 0 && value.SkillLevel >= 2)
                .Min(value => value.PlayerLevel) : 50;
            save.Player.Rank = promotion;
            save.Player.MaxProfessionRank = promotion;
            save.Player.Wardrobe.Profession = profession;
            save.Player.Experience = assets.Load().CumulativeLevelExperience[save.Player.Level];
            if (fromPieces) SupplyPassivePieceFixture(save, assets, definition, rank);
            else save.Player.Skills.Skills.Add(new OfflineOwnedSkill { ClassId = itemId, Rank = rank });
            if (skinId > 0) save.Player.Inventory.Add(new OfflineItemStack { ItemId = skinId, Count = 1 });
            foreach (var cost in skillRules.SlotLevelCosts.Single(value => value.Level == 2).Items)
                save.Player.Inventory.Add(new OfflineItemStack { ItemId = cost.ItemId, Count = cost.Count });
            File.WriteAllText(slots.GetProgressPath(slot), JsonUtility.ToJson(save, true));
            foreach (Canvas other in FindObjectsOfType<Canvas>()) other.gameObject.SetActive(false);
            foreach (Camera other in FindObjectsOfType<Camera>()) other.enabled = false;
            var page = new GameObject("PassivePropertyCharacterEntry", typeof(RectTransform));
            var runtime = page.AddComponent<CharacterFeatureRuntime>();
            runtime.OpenProfile(slot, saveRoot);
            var progression = runtime.Progression;
            Require(OfflineSkillProgression.IsAvailableFor(definition, progression.SkillContext()), "Original profession rejects the fixture secret.");
            var panel = page.GetComponentInChildren<CharacterSkillPanel>(true);
            yield return null;
            Debug.Log("[Passive property viewport] screen=" + Screen.width + "x" + Screen.height
                + " safeArea=" + Screen.safeArea + " canvas=" + page.GetComponent<Canvas>().pixelRect
                + " root=" + ((RectTransform)page.transform).rect);
            Rect viewport = page.GetComponent<Canvas>().pixelRect;
            Require(Mathf.Abs(viewport.width - Screen.width) < .5f && Mathf.Abs(viewport.height - Screen.height) < .5f,
                "The passive property canvas does not cover the game render surface.");
            Click(ButtonNamed("CharacterPanelSkillBtn"));
            yield return new WaitForSecondsRealtime(.8f);
            if (fromPieces) yield return AcquirePassiveFromPieces(progression, itemId, rank);
            Click(ButtonContaining("PassiveSkillTab"));
            yield return new WaitForSecondsRealtime(.5f);
            Require(progression.Player.Skills.Plans[progression.Player.Skills.SelectedPlan].PassiveSkills.All(id => id == 0), "Fresh fixture has equipped secrets.");
            Click(ButtonNamed("SkillListItem_" + itemId));
            yield return new WaitForSecondsRealtime(.6f);
            yield return new WaitForEndOfFrame(); Capture("passive-detail");
            Click(ButtonNamed("EquipBtn"));
            yield return new WaitForSecondsRealtime(.4f);
            var group = FindObjectsOfType<RectTransform>().Single(value => value.name == "PassiveSkill" && value.parent.name == "SkillContentPanel");
            Click(group.GetChild(0).Find("Slot").GetComponent<Button>());
            yield return new WaitForSecondsRealtime(.4f);
            VerifyPassivePropertyFlow(progression, slots, slot, itemId, rank, 1);
            yield return new WaitForEndOfFrame(); Capture("passive-equipped");
            Click(group.GetChild(0).Find("Slot").GetComponent<Button>());
            yield return new WaitForSecondsRealtime(.4f);
            Click(ButtonNamed("UpgradeBtn"));
            yield return new WaitForSecondsRealtime(.5f);
            Click(ButtonNamed("SkillPromotePanelLevelUpTabGroupItem_11"));
            yield return new WaitForSecondsRealtime(.3f);
            Click(FindPointerTarget(value => value.name == "UseItemBtn"
                && value.GetComponentsInParent<Transform>().Any(parent => parent.name == "LevelUpContent"), "passive cultivation cost"));
            yield return new WaitForSecondsRealtime(.7f);
            VerifyPassivePropertyFlow(progression, slots, slot, itemId, rank, 2);
            yield return new WaitForEndOfFrame(); Capture("passive-cultivated");
            if (fromPieces)
            {
                yield return RankPassiveFromPieceMaterial(progression, itemId, rank);
                rank++;
                VerifyPassivePropertyFlow(progression, slots, slot, itemId, rank, 2);
            }
            Require(panel.HandleEscape(), "Original cultivation window did not close.");
            yield return null;
            runtime.ReloadProfile();
            yield return new WaitForSecondsRealtime(.4f);
            VerifyPassivePropertyFlow(runtime.Progression, slots, slot, itemId, rank, 2);
            yield return new WaitForEndOfFrame(); Capture("passive-reloaded");
            if (skinId > 0) yield return ValidatePassiveAppearance(runtime, panel, slots, slot, itemId, skinId, rank, 2);
            File.WriteAllText(Path.Combine(output, "passive-save.json"), File.ReadAllText(slots.GetProgressPath(slot)));
            File.WriteAllText(Path.Combine(output, "result.json"), JsonUtility.ToJson(new Result { passed = true }, true));
            Debug.Log("[Passive property flow] Original secret " + itemId + " installed, cultivated and reloaded through pointer input; battle property wiring passed.");
            Application.logMessageReceived -= CaptureFailure;
            Destroy(page);
            yield return null;
            Application.Quit(0);
        }

        private IEnumerator ValidatePassiveAppearance(CharacterFeatureRuntime runtime, CharacterSkillPanel panel,
            ProfileSlotCatalog slots, string slot, int itemId, int skinId, int rank, int level)
        {
            for (int i = 0; panel.IsOpen && i < 8; i++)
            {
                Require(panel.HandleEscape(), "The original skill page did not close before entering the wardrobe.");
                yield return null;
            }
            Require(!panel.IsOpen, "The original skill page remained open before entering the wardrobe.");
            yield return new WaitForSecondsRealtime(.4f);
            Click(ButtonNamed("AppearanceBtn"));
            yield return new WaitForSecondsRealtime(.5f);
            var bottomTabs = FindObjectsOfType<Button>(true).Where(value =>
                value.transform.parent != null && value.transform.parent.name == "TabGroup"
                && value.transform.parent.parent != null && value.transform.parent.parent.name == "TabBottom")
                .OrderBy(value => value.name, StringComparer.Ordinal).ToArray();
            Require(bottomTabs.Length == 3, "The original wardrobe bottom tabs changed.");
            Click(bottomTabs[1]);
            yield return new WaitForSecondsRealtime(.5f);
            Click(FindPointerTarget(value => value.name == "AppearancePanelTabGroupItem_21 (1)"
                && value.GetComponentsInParent<Transform>().Any(parent => parent.name == "AppearanceSkillContent"),
                "original secret appearance tab"));
            yield return new WaitForSecondsRealtime(.4f);
            Click(ButtonNamed("ItemIconSkill_" + skinId));
            yield return new WaitForSecondsRealtime(.6f);
            yield return new WaitForEndOfFrame(); Capture("passive-skin-preview");
            Click(ButtonNamed("TakeInBtn"));
            yield return new WaitForSecondsRealtime(.4f);
            VerifyPassiveAppearance(runtime.Progression, slots, slot, itemId, skinId, rank, level, true);
            yield return new WaitForEndOfFrame(); Capture("passive-skin-equipped");
            Click(ButtonNamed("TakeOffBtn"));
            yield return new WaitForSecondsRealtime(.4f);
            VerifyPassiveAppearance(runtime.Progression, slots, slot, itemId, skinId, rank, level, false);
            yield return new WaitForEndOfFrame(); Capture("passive-skin-removed");
            Click(ButtonNamed("TakeInBtn"));
            yield return new WaitForSecondsRealtime(.3f);
            runtime.ReloadProfile();
            yield return new WaitForSecondsRealtime(.5f);
            VerifyPassiveAppearance(runtime.Progression, slots, slot, itemId, skinId, rank, level, true);
            Require(ButtonNamed("TakeOffBtn").gameObject.activeInHierarchy,
                "The original wardrobe did not retain the equipped appearance after reload.");
            yield return new WaitForEndOfFrame(); Capture("passive-skin-reloaded");
            Debug.Log("[Passive appearance flow] Original wardrobe preview, wear, remove, reload and inherited battle status passed: " + skinId);
        }

        private void VerifyPassiveAppearance(OfflineCharacterProgressionService progression, ProfileSlotCatalog slots,
            string slot, int itemId, int skinId, int rank, int level, bool equipped)
        {
            var player = progression.Player;
            var disk = JsonUtility.FromJson<OfflineMainlineSave>(File.ReadAllText(slots.GetProgressPath(slot))).Player;
            foreach (var profile in new[] { player, disk })
            {
                Require(OfflineSkillProgression.OwnedRank(profile.Skills, itemId) == rank
                    && OfflineSkillProgression.OwnedRank(profile.Skills, 10128) == 0
                    && profile.Skills.Plans[profile.Skills.SelectedPlan].PassiveSkills[0] == itemId,
                    "Wearing a passive appearance changed original ownership, rank or equipped skill.");
                int selected = profile.Wardrobe.SkillSkins.FirstOrDefault(value => value.SkillId == itemId)?.SkillSkinId ?? 0;
                Require(selected == (equipped ? skinId : 0), "The persisted passive appearance differs.");
                var assets = OfficialCombatAssetCatalog.LoadDefault();
                var combat = assets.Load(); var items = assets.LoadSkillItems();
                var unit = new FightBattleUnitState { Id = 1, CharacterType = 1, Level = profile.Level,
                    SubRank = profile.SubRank, Profession = profile.Wardrobe.Profession };
                OfficialBattlePlayerLoadoutAssembler.Assemble(combat, items, unit, profile, progression);
                int useItemId = equipped ? 10128 : itemId;
                Require(unit.Statuses.Count == 1, "A passive appearance omitted or duplicated its initial status.");
                var status = unit.Statuses.Single();
                Require(status.ClassId == (equipped ? 25160 : 25041)
                    && status.ApplyingSkillItemId == useItemId && status.RootSkillId == items.Required(useItemId).EntityId
                    && status.SourceSkillRank == rank && status.SourceSkillLevel == level
                    && status.SourceSubRank == profile.SubRank,
                    "The passive appearance failed to inherit the original rank, cultivation or source.");
                File.WriteAllText(Path.Combine(output, "passive-skin-status-" + (equipped ? "equipped" : "removed") + ".json"),
                    JsonUtility.ToJson(status, true));
            }
        }

        private void VerifyPassivePropertyFlow(OfflineCharacterProgressionService progression, ProfileSlotCatalog slots,
            string slot, int itemId, int rank, int level)
        {
            var player = progression.Player;
            int season = progression.SkillContext().CurrentSeasonId;
            var plan = player.Skills.Plans[player.Skills.SelectedPlan];
            Require(plan.PassiveSkills[0] == itemId && plan.PassiveSkills.Count(id => id > 0) == 1,
                "Original slot input did not equip exactly the selected secret.");
            Require(progression.SkillProgression.SlotLevel(player.Skills, 101, 0, season) == level,
                "Original passive cultivation did not persist the expected level.");
            var disk = JsonUtility.FromJson<OfflineMainlineSave>(File.ReadAllText(slots.GetProgressPath(slot))).Player;
            Require(disk.Skills.Plans[disk.Skills.SelectedPlan].PassiveSkills.SequenceEqual(plan.PassiveSkills)
                && OfflineSkillProgression.OwnedRank(disk.Skills, itemId) == rank
                && progression.SkillProgression.SlotLevel(disk.Skills, 101, 0, season) == level,
                "Original equipped secret or cultivation differs on disk.");
            var combatAssets = OfficialCombatAssetCatalog.LoadDefault();
            var combat = combatAssets.Load();
            var items = combatAssets.LoadSkillItems();
            var item = items.Required(itemId);
            var expected = combat.CalculatePassiveSkillProps(item.PassiveRankPropId, item.PassiveGroupLevelPropId,
                item.PassiveRankFactorId, item.PassivePropFactors, rank, level, player.SubRank, itemId);
            Require(expected.Count > 0 || item.PassivePropFactors.Count == 0 && item.PassiveStatusIds.Any(id => id > 0),
                "Selected original secret has neither property contributions nor a configured passive status.");
            long now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var snapshot = progression.PropertyCalculator.Evaluate(player, now);
            var context = new CharacterPropScoreContext { Level = player.Level, SubRank = player.SubRank,
                Props = progression.Catalog.Props, BasicRef = CharacterPropBasicRef.Build(player.Level,
                    player.SubRank, progression.Catalog.Props, progression.Catalog.GetLevelProps) };
            var skillSource = new OfflineSkillPropSource(progression.Catalog, progression.SkillRules);
            long skillRating = skillSource.CalculateCombatRating(player, expected, context);
            Require(skillRating > 0, "An owned available secret contributes no skill combat rating.");
            var withoutOwned = JsonUtility.FromJson<OfflinePlayerProgress>(JsonUtility.ToJson(player));
            withoutOwned.Skills.Skills.Clear();
            Require(snapshot.CombatRating - progression.PropertyCalculator.Evaluate(withoutOwned, now).CombatRating == skillRating,
                "The registered combat rating omitted or duplicated the owned secret.");
            Require(skillSource.CalculateCombatRating(disk, expected, context) == skillRating,
                "The persisted skill cultivation changes combat rating after reload.");
            var ratingText = FindObjectsOfType<TMPro.TMP_Text>(true).Single(value => value.name == "CRText"
                && value.GetComponentInParent<OfficialCharacterSkillHeader>(true) != null);
            if (ratingText.gameObject.activeInHierarchy)
                Require(ratingText.text == OfficialPropFormat.Compact(progression.EvaluateProps(now).CombatRating),
                    "The original skill HUD displays a stale combat rating.");
            Debug.Log("[Passive skill rating] item=" + itemId + " level=" + level + " skill=" + skillRating
                + " total=" + snapshot.CombatRating + " displayed=" + ratingText.text);
            var unequipped = JsonUtility.FromJson<OfflinePlayerProgress>(JsonUtility.ToJson(player));
            unequipped.Skills.Plans[unequipped.Skills.SelectedPlan].PassiveSkills[0] = 0;
            var withoutSecret = progression.PropertyCalculator.Evaluate(unequipped, now).OutOfFightBattleProps;
            var baseProps = new Dictionary<int, long>(snapshot.OutOfFightBattleProps);
            Require(baseProps.Count == withoutSecret.Count && withoutSecret.All(pair => baseProps.TryGetValue(pair.Key, out long value) && value == pair.Value),
                "The out-of-fight properties already include the secret before battle assembly.");
            var actual = new Dictionary<int, long>(baseProps);
            OfficialBattlePassivePropertyAssembler.ApplyEquippedPlayerPassives(combat, items, actual, player, progression);
            var merged = new Dictionary<int, long>(baseProps);
            foreach (var pair in expected) merged[pair.Key] = (merged.TryGetValue(pair.Key, out long old) ? old : 0) + pair.Value;
            Require(actual.Count == merged.Count && merged.All(pair => actual.TryGetValue(pair.Key, out long value) && value == pair.Value),
                "Production battle assembler omitted or duplicated the equipped secret.");
            var display = new OfflineSkillPropSource(progression.Catalog, progression.SkillRules).CalculateProps(player);
            Require(display.Count == expected.Count && expected.All(pair => display.TryGetValue(pair.Key, out long value) && value == pair.Value),
                "Character property source differs from battle secret cultivation.");
            var registered = progression.EvaluateProps(now)
                .Chunks[CharacterPropHandleType.Skill];
            Require(registered.Count == expected.Count && expected.All(pair => registered.TryGetValue(pair.Key, out long value) && value == pair.Value),
                "The registered character property pipeline omitted the equipped secret.");
            VerifyPassiveLoadoutSelection(combat, items, progression, player, itemId, rank, level, true);
            VerifyPassiveLoadoutSelection(combat, items, progression, withoutOwned, itemId, rank, level, false);
            var foreign = JsonUtility.FromJson<OfflinePlayerProgress>(JsonUtility.ToJson(player));
            foreign.Wardrobe.Profession = new[] { 1, 10, 2, 6, 11, 15 }.First(id =>
                !progression.SkillDefinition(itemId).AvailableProfessions.Contains(id));
            VerifyPassiveLoadoutSelection(combat, items, progression, foreign, itemId, rank, level, false);
            Debug.Log("[Passive loadout flow] item=" + itemId + " level=" + level
                + " valid/unowned/foreign property and initial status selection passed.");
            File.WriteAllText(Path.Combine(output, "passive-properties-level-" + level + ".json"),
                "{" + string.Join(",", actual.OrderBy(pair => pair.Key).Select(pair => "\"" + pair.Key + "\":" + pair.Value)) + "}");
        }

        private static void VerifyPassiveLoadoutSelection(FightOfficialCombatCatalog combat, FightOfficialSkillItemCatalog items,
            OfflineCharacterProgressionService progression, OfflinePlayerProgress player, int itemId, int rank, int level, bool available)
        {
            var item = items.Required(itemId);
            var props = new Dictionary<int, long>();
            OfficialBattlePassivePropertyAssembler.ApplyEquippedPlayerPassives(combat, items, props, player, progression);
            if (!available) Require(props.Count == 0, "An unowned or foreign secret contributes battle properties.");
            var unit = new FightBattleUnitState { Id = 1, CharacterType = 1, Level = player.Level,
                SubRank = player.SubRank, Profession = player.Wardrobe.Profession };
            OfficialBattlePlayerLoadoutAssembler.Assemble(combat, items, unit, player, progression);
            var expected = available ? item.PassiveStatusIds.Where(id => id > 0).OrderBy(id => id).ToArray() : Array.Empty<int>();
            Require(unit.Statuses.Select(value => value.ClassId).OrderBy(id => id).SequenceEqual(expected),
                "The saved secret's initial battle status selection differs.");
            foreach (var status in unit.Statuses)
                Require(status.ApplyingSkillItemId == itemId && status.RootSkillId == item.EntityId
                    && status.SourceSkillRank == rank && status.SourceSkillLevel == level && status.SourceSubRank == player.SubRank,
                    "The saved secret's initial status lost its cultivation/source.");
        }
    }
}
