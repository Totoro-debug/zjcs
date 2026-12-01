using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.Home;
using Zjcs.Offline.HomeStory;
using Zjcs.Offline.HomeStoryDialog;
using Zjcs.Offline.Progression;
using Zjcs.Offline.Skills;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private HomeTutorialCatalog initialTutorials;
        private HomeTutorialHost initialTutorialHost;
        private HomeTutorialRunner initialTutorialRunner;
        private HomeStoryDialogAssets initialStoryAssets;
        private JObject initialStorySource;
        internal bool InitialNativeEquipmentFlowActive => initialTutorialRunner != null
            && !initialTutorialRunner.IsGuideCompleted("FirstEnterMap");

        private void InitializeInitialMainline()
        {
            string path = Path.Combine(slots.GetSlotDirectory(slotId), "initial-mainline.json");
            // Previously playable profiles keep their progress. An in-flight official
            // onboarding remains resumable after the weapon has been chosen.
            if (profile.Save.Player.InitialWeaponType != 0 && !File.Exists(path)) return;
            var cameraAsset = Resources.Load<TextAsset>("Home/initial-story-camera");
            if (!cameraAsset) throw new InvalidOperationException("Original Home initial camera settings are unavailable.");
            var camera = JObject.Parse(cameraAsset.text);
            // Original HomeInitCamera.Awake: missing/None repair story uses the
            // authored FocusObj position. The shared camera retains its Z offset.
            if (StoryStatus((string)camera["StoryKey"]) == 0)
            {
                JToken focus = camera["FocusPosition"];
                scene.Camera.transform.position = new Vector3((float)focus["x"], (float)focus["y"],
                    scene.Camera.transform.position.z);
            }
            initialTutorials = HomeTutorialCatalog.LoadInitialMainline();
            initialTutorialHost = new HomeTutorialHost(this, hud);
            initialTutorialRunner = new HomeTutorialRunner(initialTutorials, initialTutorialHost, path);
            initialTutorialHost.RecordOptionSelection = initialTutorialRunner.RecordOptionSelection;
        }

        private bool TickInitialMainline()
        {
            if (initialTutorialRunner == null) return false;
            HomeTutorialGuide next = initialTutorials.Guides.OrderBy(value => value.order)
                .FirstOrDefault(value => !initialTutorialRunner.IsGuideCompleted(value.name));
            if (next == null) return false;
            if (!initialTutorialRunner.HasActiveGuide && !initialTutorialRunner.HasQueuedGuide)
                initialTutorialRunner.QueueGuide(next.name);
            initialTutorialRunner.Tick(Time.unscaledDeltaTime);
            return true;
        }

        private void DisposeInitialMainline()
        {
            initialTutorialRunner?.Suspend();
            initialTutorialRunner = null;
            initialTutorialHost?.Dispose();
            initialTutorialHost = null;
        }

        private JObject InitialStorySource
        {
            get
            {
                if (initialStorySource != null) return initialStorySource;
                initialStoryAssets = Resources.Load<HomeStoryDialogAssets>("Home/HomeInitialMainlineStoryAssets");
                if (!initialStoryAssets || !initialStoryAssets.StorySource)
                    throw new InvalidOperationException("Original initial mainline assets are unavailable.");
                return initialStorySource = JObject.Parse(initialStoryAssets.StorySource.text);
            }
        }

        internal bool TryEvaluateInitialTutorialCondition(HomeTutorialGuide guide, HomeTutorialNode node,
            out bool result, out string reason)
        {
            result = false;
            reason = null;
            JObject fields = JObject.Parse(node.payload);
            switch (node.type)
            {
                case "PlayerOnSceneConditionNode": result = (int?)fields["SceneType"] == 2 && scene != null; return true;
                case "AllNoTipWinClosedConditionNode": result = !hud.AnyStoryPopupOpen && !IsWishScreenOpen; return true;
                case "CanGetFixedRewardNode":
                    result = !profile.Save.Player.AppliedInventoryEventIds.Contains(InitialRewardReceipt((int)fields["FixedRewardId"]));
                    return true;
                case "QueryPlayerConditionNode":
                case "PlayerConditionNode":
                    string type = ((string)fields["Type"] ?? string.Empty).Trim();
                    string parameters = (string)fields["Param"] ?? "{}";
                    // The original HasItem record uses a single-quoted object.
                    JObject param = JObject.Parse(parameters);
                    if (type == "HasItem") result = ItemCount((int)param["ClassId"]) >= ((long?)param["Count"] ?? 1);
                    else if (type == "StoryCount")
                    {
                        string key = (string)param["StoryKey"];
                        int count = Math.Max(StoryCount(key), initialTutorialRunner?.LocalStoryCount(key) ?? 0);
                        int target = (int)param["Count"];
                        string op = (string)param["Op"];
                        result = op == ">=" ? count >= target : op == "==" ? count == target
                            : throw new NotSupportedException("Original story count comparison is not bound: " + op);
                    }
                    else { reason = "Original initial player condition is not bound: " + type; return false; }
                    if ((int?)fields["Not"] == 1) result = !result;
                    return true;
                case "EquipPosCanWearConditionNode":
                    int[] positions = fields["EquipPos"].ToObject<int[]>();
                    result = positions.Any(position => ((int?)fields["OnlyEmptyPos"] != 1
                        || OfflineEquipmentOperations.EquippedItemIdAtPosition(profile.Save.Player.Equipment, position) == 0)
                        && profile.Save.Player.Equipment.Instances.Any(item =>
                            OfflineEquipmentOperations.PositionForItem(progression.EquipmentCatalog, item.ItemId) == position));
                    return true;
                case "IsPlayerEquippedInSelectSlotNode":
                    result = OfflineEquipmentOperations.EquippedItemIdAtPosition(profile.Save.Player.Equipment, (int)fields["EquipPos"]) != 0;
                    return true;
                case "HasEmptySkillSlotNode":
                case "HasNoWearSkillNode":
                case "HasNoWearSkillConditionNode":
                    int planIndex = (int?)fields["SkillPlanIndex"] ?? 0;
                    OfflineSkillProfile skills = profile.Save.Player.Skills;
                    if (planIndex < 0 || planIndex >= skills.Plans.Length) return true;
                    int[] types = fields["SkillTypes"] is JArray values ? values.ToObject<int[]>() : new[] { (int)fields["SkillType"] };
                    foreach (int skillType in types)
                    {
                        int[] worn = skillType == 100 ? skills.Plans[planIndex].ActiveSkills
                            : skillType == 101 ? skills.Plans[planIndex].PassiveSkills : null;
                        if (worn == null) continue;
                        bool empty = worn.Any(id => id == 0);
                        if (node.type == "HasEmptySkillSlotNode") { result |= empty; continue; }
                        bool available = skills.Skills.Any(skill => !worn.Contains(skill.ClassId)
                            && progression.Catalog.ItemType(skill.ClassId) == skillType
                            && OfflineSkillProgression.IsAvailableFor(progression.SkillDefinition(skill.ClassId), progression.SkillContext()));
                        result |= available && ((int?)fields["OnlySlotEmpty"] != 1 || empty);
                    }
                    return true;
                default: reason = "Original initial condition is not bound: " + node.type; return false;
            }
        }

        internal void BeginInitialTutorialNode(HomeTutorialGuide guide, HomeTutorialNode node, Action<int?> completed,
            Action<string> failed)
        {
            _ = InitialStorySource;
            if (node.type == "ShowBlackMaskNode" || node.type == "CloseBlackMaskNode"
                || node.type == "PlayEnterGameTransitionNode")
            {
                furnitureStories.ExecuteInitialTransition(node.type, () => completed(null), failed);
                return;
            }
            if (node.type == "HomePlayerPlayActionNode")
            {
                if (homePlayer == null) throw new InvalidOperationException("Original Home player is unavailable.");
                homePlayer.PlayStoryBehaviour((string)JObject.Parse(node.payload)["BehaviourType"]);
                completed(null);
                return;
            }
            if (node.type == "HomeNPCPlayActionNode")
            {
                JObject fields = JObject.Parse(node.payload);
                PlayHomeNpcStoryBehaviour((int)fields["ClassId"], (string)fields["BehaviourType"]);
                completed(null);
                return;
            }
            if (node.type == "ChooseInitialWeaponNode")
            {
                int weapon = (int)JObject.Parse(node.payload)["WeaponType"];
                if (!CharacterCreationOfflineService.OpenDefault(savesRoot).TrySetInitialWeapon(slotId, weapon, out string error))
                    throw new InvalidOperationException(error);
                profile.Reload();
                ReloadContext();
                homePlayer.RefreshAppearance();
                completed(null);
                return;
            }
            if (node.type == "GetFixAwardNode")
            {
                GrantInitialFixedReward((int)JObject.Parse(node.payload)["AwardId"]);
                completed(null);
                return;
            }
            furnitureStories.ExecuteTutorial(guide.name,
                HomeFurnitureStoryGraph.Node.FromSource(node.id, node.type, node.payload), initialStoryAssets, completed);
        }

        internal void EndInitialTutorial(string story, bool completed)
        {
            furnitureStories?.EndTutorial();
            if (!completed) return;
            ProgressionResult result = profile.SetStoryProgress(story,
                Math.Max(1, initialTutorialRunner?.LocalStoryCount(story) ?? 1), 2);
            if (result.Status == ProgressionResultStatus.InvalidState) throw new InvalidOperationException(result.Message);
        }

        private static string InitialRewardReceipt(int id) => "fixed_award:" + id + ":0";

        private void GrantInitialFixedReward(int id)
        {
            JObject reward = InitialStorySource["fixedRewards"].OfType<JObject>().Single(row => (int)row["Id"] == id);
            if ((int)reward["CanGetTimes"] != 1) throw new NotSupportedException("Initial reward claim count differs.");
            var items = ((JObject)reward["Reward"]).Properties().Select(row => new WishAmount
                { ItemId = int.Parse(row.Name, System.Globalization.CultureInfo.InvariantCulture), Count = (long)row.Value }).ToArray();
            ProgressionResult result = profile.ApplyInventoryTransaction(InitialRewardReceipt(id), save =>
            {
                foreach (WishAmount item in items)
                {
                    if (progression.EquipmentCatalog.Find("equip", item.ItemId) != null)
                    {
                        for (long index = 0; index < item.Count; index++)
                        {
                            long instance = save.Player.Equipment.NextInstanceId;
                            var random = new System.Random(unchecked((int)(instance ^ save.Player.InventoryRandomState)));
                            var generated = OfficialEquipmentGenerator.Generate(progression.EquipmentCatalog, item.ItemId, instance,
                                new EquipmentRollContext { DropLevel = (int)reward["Level"] > 0 ? (int)reward["Level"] : save.Player.Level,
                                    PlayerLevel = save.Player.Level, SubRank = save.Player.SubRank, SourceOperate = (int)reward["SourceOperate"] },
                                () => (float)random.NextDouble());
                            save.Player.Equipment.Instances.Add(generated);
                            save.Player.Equipment.NextInstanceId = checked(instance + 1);
                            save.Player.InventoryRandomState = random.Next();
                        }
                    }
                    else if (progression.Catalog.ItemType(item.ItemId) == 100 || progression.Catalog.ItemType(item.ItemId) == 101)
                    {
                        if (item.Count != 1 || save.Player.Skills.Skills.Any(skill => skill.ClassId == item.ItemId))
                            throw new NotSupportedException("Initial skill award requires the shared duplicate-skill conversion rule.");
                        save.Player.Skills.Skills.Add(new OfflineOwnedSkill { ClassId = item.ItemId, Rank = Math.Max(1, (int)reward["Level"]) });
                    }
                    else if (!OfflineInventoryOperations.Grant(save.Player, item.ItemId, item.Count, Now()).IsApplied)
                        throw new InvalidOperationException("Original initial item award could not be committed.");
                }
            });
            if (result.Status != ProgressionResultStatus.Applied && result.Status != ProgressionResultStatus.Unchanged)
                throw new InvalidOperationException(result.Message);
            ReloadContext();
            hud.RefreshAll();
            hud.ShowFixedAwards(items);
        }

        private sealed partial class FurnitureStories
        {
            internal void ExecuteTutorial(string story, HomeFurnitureStoryGraph.Node node,
                HomeStoryDialogAssets selected, Action<int?> completed)
            {
                if (IsRunning) throw new InvalidOperationException("Another original Home story is running.");
                if (dialogAssets != selected)
                {
                    dialogNodeRunner?.Dispose();
                    dialogNodeRunner = null;
                    dialogWindow?.Dispose();
                    dialogWindow = null;
                    dialogAssets = selected;
                }
                activeStory = story;
                Execute(story, node, completed);
            }

            internal void EndTutorial() => RestoreAfterStory();
        }
    }
}
