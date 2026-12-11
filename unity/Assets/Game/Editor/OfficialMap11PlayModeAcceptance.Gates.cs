using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Official.World;
using Zjcs.Presentation.World;

namespace Zjcs.Editor
{
    public static partial class OfficialMap11PlayModeAcceptance
    {
        private static IEnumerator VerifyMap11Gates(Transform canvas)
        {
            Invoke("AbortStoryGraph");
            var catalog = Resources.Load<OfficialMap11GateCatalog>("Map11/Native/gate-display-catalog");
            Require(catalog != null && !string.IsNullOrEmpty(catalog.manifest) && catalog.rules?.Length == 21,
                "Map 11 gate catalog loaded with 21 official current source rules");

            var save = Field<OfflineMainlineProgressSession>("progressionSave");
            var map = Field<OfficialWorldMapSession>("session");
            var entities = Field<IDictionary>("mapEntities");

            int EntityState(int placementId)
            {
                object entity = entities[placementId];
                return (int)entity.GetType().GetField("State").GetValue(entity);
            }

            // 1. All 13 gate centers start closed (State == 0) and non-walkable.
            foreach (var rule in catalog.rules)
            {
                Require(EntityState(rule.placementId) == 0, "Gate " + rule.placementId + " starts at State 0");
                Require(!map.Movement.IsFit(new MapGridPoint(rule.gridX, rule.gridY)),
                    "Gate " + rule.placementId + " center cell blocks movement at State 0");
            }

            // 2. Rank gate (8620, pid 1704, targetSubRank 3).
            save.ApplyInventoryTransaction("gate-test-rank-low", p => p.Player.SubRank = 1);
            Invoke("Interact", entities[1704]);
            yield return new WaitForSecondsRealtime(0.25f);
            var rankDialog = Field<GameObject>("map11GateDialogRoot")?.GetComponent<OfficialRoadblockRankDialogView>();
            Require(rankDialog != null, "8620 opens RoadblockRankStageDialog");
            Require(!rankDialog.TouchBtn.gameObject.activeInHierarchy && rankDialog.LimitTouchBtn.gameObject.activeInHierarchy,
                "8620 shows limit button when player SubRank < targetSubRank");
            yield return CaptureStatueFrame("gate-rank-locked");
            rankDialog.LimitTouchBtn.onClick.Invoke();
            Require(EntityState(1704) == 0 && !map.Movement.IsFit(new MapGridPoint(135, 127)),
                "8620 remains locked after clicking limit button");
            Invoke("CloseMap11GateDialog");
            yield return null;

            save.ApplyInventoryTransaction("gate-test-rank-ok", p => p.Player.SubRank = 3);
            Invoke("Interact", entities[1704]);
            yield return new WaitForSecondsRealtime(0.25f);
            rankDialog = Field<GameObject>("map11GateDialogRoot")?.GetComponent<OfficialRoadblockRankDialogView>();
            Require(rankDialog != null && rankDialog.TouchBtn.gameObject.activeInHierarchy,
                "8620 shows unlock button when SubRank >= 3");
            yield return CaptureStatueFrame("gate-rank-ready");
            rankDialog.TouchBtn.onClick.Invoke();
            yield return null;
            Require(Field<GameObject>("map11GateDialogRoot") == null && EntityState(1704) == 1
                && map.Movement.IsFit(new MapGridPoint(135, 127)),
                "8620 unlocks, saves State 1, and clears blocking ground overlay");

            // 3. CombatRating gate (8622, pid 501, target 15500, regionSubRank 3).
            save.ApplyInventoryTransaction("gate-test-cr-low", p => p.Player.SubRank = 1);
            Invoke("Interact", entities[501]);
            yield return new WaitForSecondsRealtime(0.25f);
            var crDialog = Field<GameObject>("map11GateDialogRoot")?.GetComponent<OfficialRoadblockCombatRatingDialogView>();
            Require(crDialog != null, "8622 opens RoadblockCombatRatingDialog");
            Require(!crDialog.TouchBtn.gameObject.activeInHierarchy
                && crDialog.CombatRatingDesc.gameObject.activeInHierarchy
                && !crDialog.RankSuppressionDesc.gameObject.activeInHierarchy,
                "8622 hides UnlockBtn and shows CombatRatingDesc when CombatRating < 15500 and not rank suppressed");
            yield return CaptureStatueFrame("gate-cr-locked");
            Require(EntityState(501) == 0 && !map.Movement.IsFit(new MapGridPoint(184, 83)), "8622 stays locked while under requirement");
            Invoke("CloseMap11GateDialog");
            yield return null;

            save.ApplyInventoryTransaction("gate-test-cr-supp", p => p.Player.SubRank = 11);
            Invoke("Interact", entities[501]);
            yield return new WaitForSecondsRealtime(0.25f);
            crDialog = Field<GameObject>("map11GateDialogRoot")?.GetComponent<OfficialRoadblockCombatRatingDialogView>();
            Require(crDialog != null && crDialog.TouchBtn.gameObject.activeInHierarchy
                && crDialog.RankSuppressionDesc.gameObject.activeInHierarchy,
                "8622 shows rank suppression and unlock button when SubRank suppresses region");
            yield return CaptureStatueFrame("gate-cr-ready");
            crDialog.TouchBtn.onClick.Invoke();
            yield return null;
            Require(EntityState(501) == 1 && map.Movement.IsFit(new MapGridPoint(184, 83)),
                "8622 unlocks and clears ground overlay");

            // 4. SubmitItem gate (8638, pid 2101, ItemId 320 x 1).
            Require(save.InventoryCount(320) == 0, "8638 test starts with 0 keys");
            Invoke("Interact", entities[2101]);
            yield return new WaitForSecondsRealtime(0.25f);
            var subDialog = Field<GameObject>("map11GateDialogRoot")?.GetComponent<OfficialRoadblockSubmitDialogView>();
            Require(subDialog != null && !subDialog.TouchBtn.gameObject.activeInHierarchy
                && subDialog.LimitTipBtn.gameObject.activeInHierarchy,
                "8638 shows insufficient item state when Item 320 count is 0");
            yield return CaptureStatueFrame("gate-submit-locked");
            subDialog.LimitTipBtn.onClick.Invoke();
            Require(EntityState(2101) == 0, "8638 stays locked when lacking Item 320");
            Invoke("CloseMap11GateDialog");
            yield return null;

            save.ApplyInventoryTransaction("gate-test-grant-320", p =>
                OfflineInventoryOperations.Grant(p.Player, 320, 1, DateTimeOffset.UtcNow.ToUnixTimeSeconds()));
            Invoke("Interact", entities[2101]);
            yield return new WaitForSecondsRealtime(0.25f);
            subDialog = Field<GameObject>("map11GateDialogRoot")?.GetComponent<OfficialRoadblockSubmitDialogView>();
            Require(subDialog != null && subDialog.TouchBtn.gameObject.activeInHierarchy,
                "8638 enables unlock button with Item 320 x 1");
            yield return CaptureStatueFrame("gate-submit-ready");
            subDialog.TouchBtn.onClick.Invoke();
            yield return null;
            Require(EntityState(2101) == 1 && save.InventoryCount(320) == 0
                && map.Movement.IsFit(new MapGridPoint(126, 141)),
                "8638 consumes Item 320, saves State 1, and opens ground cell");

            // 5. Element Roadblock gate (8635, pid 1001, PropType 410 Wind, propertyStandard 1).
            Invoke("Interact", entities[1001]);
            yield return new WaitForSecondsRealtime(0.3f);
            object rbView = Field<object>("roadblockDialogView");
            Require(rbView != null && GameObject.Find("RoadblockTeamPropStageDialog") != null,
                "8635 opens shared RoadblockTeamPropStageDialog");
            yield return CaptureStatueFrame("gate-element");
            var flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic;
            long windVal = (long)typeof(OfficialMainlineMapRuntime)
                .GetMethod("RoadblockPlayerProperty", flags)
                .Invoke(runtime, new object[] { 410 });
            if (windVal < 1)
            {
                // Pick an available NPC assist candidate (or encounter a wind NPC if starter profile has none) so Wind >= 1.
                var buildMethod = typeof(OfficialMainlineMapRuntime).GetMethod("BuildRoadblockAssistCandidates", flags);
                int chosenNpcId = 0;
                int fallbackNpcId = 0;
                var candidates = (IList)buildMethod.Invoke(runtime, new object[] { 0 });
                if (candidates != null)
                {
                    foreach (object c in candidates)
                    {
                        var ct = c.GetType();
                        bool avail = (bool)ct.GetField("Available").GetValue(c);
                        long propAmt = (long)ct.GetField("PropertyAmount").GetValue(c);
                        int cid = (int)ct.GetField("Id").GetValue(c);
                        if (propAmt >= 1 && avail) { chosenNpcId = cid; break; }
                        if (propAmt >= 1 && fallbackNpcId == 0) fallbackNpcId = cid;
                    }
                    if (chosenNpcId == 0 && fallbackNpcId > 0)
                    {
                        save.ApplyCharacterMutationIfChanged(p =>
                        {
                            if (p.CharacterProperties == null) p.CharacterProperties = new OfflineCharacterPropertyProgress();
                            if (!p.CharacterProperties.NpcFriendships.Any(f => f.NpcClassId == fallbackNpcId))
                            {
                                p.CharacterProperties.NpcFriendships.Add(new OfflineNpcFriendship
                                {
                                    NpcClassId = fallbackNpcId,
                                    Level = 1,
                                    ActivateTimeTicks = DateTime.UtcNow.Ticks
                                });
                                return true;
                            }
                            return false;
                        });
                        candidates = (IList)buildMethod.Invoke(runtime, new object[] { 0 });
                        foreach (object c in candidates)
                        {
                            var ct = c.GetType();
                            if ((bool)ct.GetField("Available").GetValue(c)
                                && (long)ct.GetField("PropertyAmount").GetValue(c) >= 1)
                            {
                                chosenNpcId = (int)ct.GetField("Id").GetValue(c);
                                break;
                            }
                        }
                    }
                }
                Require(chosenNpcId > 0, "Found an eligible Wind assist NPC for 8635");
                Invoke("OpenRoadblockAssistPicker", 0);
                yield return null;
                Invoke("SelectRoadblockAssistCandidate", chosenNpcId, true);
                Invoke("ConfirmRoadblockAssistSelection");
                yield return null;
            }
            var unlockBtn = rbView.GetType().GetField("unlockButton", flags)?.GetValue(rbView) as Button;
            if (unlockBtn != null && unlockBtn.gameObject.activeInHierarchy)
            {
                unlockBtn.onClick.Invoke();
            }
            else
            {
                Invoke("CompleteRoadblock");
            }
            yield return null;
            Require(Field<object>("roadblockDialogView") == null
                && EntityState(1001) == 1 && map.Movement.IsFit(new MapGridPoint(154, 109)),
                "8635 element door unlocks and clears blocking ground cell");

            // 6. Cold-load persistence check.
            Invoke("SaveLocalProgress");
            UnityEngine.Object.Destroy(runtime.gameObject);
            yield return null;
            OpenMap(canvas);
            yield return new WaitForSecondsRealtime(0.8f);
            save = Field<OfflineMainlineProgressSession>("progressionSave");
            map = Field<OfficialWorldMapSession>("session");
            entities = Field<IDictionary>("mapEntities");
            foreach (var openCheck in new[] { (1704, 135, 127), (501, 184, 83), (2101, 126, 141), (1001, 154, 109) })
            {
                Require(EntityState(openCheck.Item1) == 1
                    && map.Movement.IsFit(new MapGridPoint(openCheck.Item2, openCheck.Item3)),
                    "Cold-load keeps gate " + openCheck.Item1 + " open and walkable");
            }
            Require(save.InventoryCount(320) == 0, "Cold-load keeps consumed Item 320 count at 0");
            Require(EntityState(4104) == 0 && !map.Movement.IsFit(new MapGridPoint(74, 61)),
                "Untouched gate 4104 stays closed and blocked after cold-load");
        }
    }
}
