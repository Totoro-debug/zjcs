using System;
using System.Collections;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Presentation.World;

namespace Zjcs.Editor
{
    public static partial class OfficialMap11PlayModeAcceptance
    {
        private static IEnumerator VerifyMap11WheelSteles(Transform canvas)
        {
            Invoke("AbortStoryGraph");
            var catalog = Resources.Load<OfficialMap11WheelSteleCatalog>("Map11/Native/wheel-stele-display-catalog");
            Require(catalog != null && !string.IsNullOrEmpty(catalog.manifest)
                && catalog.wheels?.Length == 2 && catalog.steles?.Length == 4,
                "Map 11 wheel/stele catalog loaded cleanly");

            var save = Field<OfflineMainlineProgressSession>("progressionSave");
            var entities = Field<IDictionary>("mapEntities");

            int EntityState(int placementId)
            {
                object entity = entities[placementId];
                return (int)entity.GetType().GetField("State").GetValue(entity);
            }

            // 1. 6019 Lucky Wheel (pid 801, WheelId 11, Region 7).
            long before110 = save.InventoryCount(110);
            Require(EntityState(801) == 0, "801 starts at State 0");
            Invoke("Interact", entities[801]);
            yield return new WaitForSecondsRealtime(0.25f);
            var wheelGo = Field<GameObject>("map11WheelDialogRoot");
            Require(wheelGo != null, "801 opens WheelGachaPanel in State 0");
            var wheelView = wheelGo.GetComponent<OfficialWheelGachaDialogView>();
            Require(wheelView != null && wheelView.slots.Length == 28, "WheelGachaPanel has 28 bound slots");
            string freeLabel = catalog.Localize("ui_no_consume_gacha");
            Require(wheelView.gachaBtnLabel.text == freeLabel,
                $"First wheel spin shows free label '{freeLabel}', actual='{wheelView.gachaBtnLabel.text}'");
            yield return CaptureStatueFrame("wheel-free");

            // Enable Skip Animation and verify persistence + instant first spin landing on FirstRewardIndexs[0] == 12 (Item 110 x5).
            wheelView.skipToggle.isOn = true;
            yield return null;
            wheelView.gachaBtn.onClick.Invoke();
            yield return new WaitForSecondsRealtime(0.15f);
            Require(save.InventoryCount(110) == before110 + 5, "801 first spin grants slot 12 reward Item 110 x5");
            Require(EntityState(801) == 1, "801 moves to State 1 after first spin");
            Require(Field<GameObject>("map11WheelDialogRoot") == null, "First spin closes WheelGachaPanel after reward");

            // Re-clicking while Region 7 is NOT public keeps panel closed (shows end tip notice).
            Invoke("Interact", entities[801]);
            yield return null;
            Require(Field<GameObject>("map11WheelDialogRoot") == null, "801 blocks reopening while Region 7 is private");

            // Turn Region 7 public via official goddess activation, verify slot 12 masked and ticket requirement.
            Require(save.RecordGoddessActivated(11, 7, "wheel-test-goddess:7").Status != ProgressionResultStatus.InvalidState,
                "Region 7 marked public");
            Invoke("Interact", entities[801]);
            yield return new WaitForSecondsRealtime(0.25f);
            wheelGo = Field<GameObject>("map11WheelDialogRoot");
            Require(wheelGo != null, "801 opens in public Region 7");
            wheelView = wheelGo.GetComponent<OfficialWheelGachaDialogView>();
            Require(wheelView.slots[12].nullPrizeMask.activeSelf, "Slot 12 shows NullMask after first spin");
            string payLabel = catalog.Localize("ui_wheel_gacha");
            Require(wheelView.gachaBtnLabel.text == payLabel,
                $"Public wheel spin shows consume label '{payLabel}', actual='{wheelView.gachaBtnLabel.text}'");
            yield return CaptureStatueFrame("wheel-public");

            // Spin with 0 tickets should fail gracefully without changing inventory or drawn slots.
            long beforeTickets = save.InventoryCount(112);
            if (beforeTickets > 0)
            {
                save.ConsumeItemForMapGate(112, (int)beforeTickets, DateTimeOffset.UtcNow.ToUnixTimeSeconds(), "wheel-test-drain-tickets");
            }
            wheelView.gachaBtn.onClick.Invoke();
            yield return null;
            var localSave = Field<object>("localSave");
            var wsArray = (Array)localSave.GetType().GetField("map11WheelStates").GetValue(localSave);
            object ws801 = wsArray.Cast<object>().Single(x => (int)x.GetType().GetField("placementId").GetValue(x) == 801);
            Require(((int[])ws801.GetType().GetField("drawnIndices").GetValue(ws801)).Length == 1,
                "Insufficient tickets blocks wheel spin");

            // Grant 2 tickets and spin once; verify 1 ticket consumed and 2nd unique slot drawn while panel stays open.
            save.ApplyInventoryTransaction("wheel-test-grant-112", s =>
                OfflineInventoryOperations.Grant(s.Player, 112, 2, DateTimeOffset.UtcNow.ToUnixTimeSeconds()));
            wheelView.gachaBtn.onClick.Invoke();
            yield return new WaitForSecondsRealtime(0.15f);
            Require(save.InventoryCount(112) == 1, "Public wheel spin consumes 1x Item 112");
            var drawn801 = (int[])ws801.GetType().GetField("drawnIndices").GetValue(ws801);
            Require(drawn801.Length == 2 && drawn801.Distinct().Count() == 2, "2 unique wheel slots drawn without replacement");
            Require(Field<GameObject>("map11WheelDialogRoot") != null, "Public wheel spin refreshes panel in place");
            wheelView.returnBtn.onClick.Invoke();
            yield return null;
            Require(Field<GameObject>("map11WheelDialogRoot") == null, "Wheel returnBtn closes dialog");

            // 2. Verify exhausted wheel state (pid 5901, WheelId 12, Region 55) shows ui_award_use_out & hides gachaBtnGo.
            save.SetMapRegionProgress(11, 55, 10000);
            Require(save.RecordGoddessActivated(11, 55, "wheel-test-goddess:55").Status != ProgressionResultStatus.InvalidState,
                "Region 55 marked public");
            Invoke("Interact", entities[5901]);
            yield return null;
            var wView5901 = Field<GameObject>("map11WheelDialogRoot").GetComponent<OfficialWheelGachaDialogView>();
            wView5901.returnBtn.onClick.Invoke();
            yield return null;
            wsArray = (Array)localSave.GetType().GetField("map11WheelStates").GetValue(localSave);
            object ws5901 = wsArray.Cast<object>().Single(x => (int)x.GetType().GetField("placementId").GetValue(x) == 5901);
            ws5901.GetType().GetField("firstSpun").SetValue(ws5901, true);
            ws5901.GetType().GetField("drawnIndices").SetValue(ws5901, Enumerable.Range(0, 28).ToArray());
            entities[5901].GetType().GetField("State").SetValue(entities[5901], 1);
            Invoke("Interact", entities[5901]);
            yield return new WaitForSecondsRealtime(0.2f);
            wView5901 = Field<GameObject>("map11WheelDialogRoot").GetComponent<OfficialWheelGachaDialogView>();
            Require(wView5901.tipTextGo.activeSelf && !wView5901.gachaBtnGo.activeSelf,
                "Exhausted wheel displays '奖品已全部抽取' and hides GachaBtn");
            wView5901.returnBtn.onClick.Invoke();
            yield return null;

            // 3. Personality Stele 6560 (pid 3802, StoryKey 221: Record node -> Next -> Award node -> Review mode).
            long before2 = save.InventoryCount(2);
            long before57 = save.InventoryCount(57);
            Invoke("Interact", entities[3802]);
            yield return new WaitForSecondsRealtime(0.25f);
            var steleGo = Field<GameObject>("map11SteleDialogRoot");
            Require(steleGo != null, "3802 opens OptionStoryDialog");
            var steleView = steleGo.GetComponent<OfficialOptionStoryDialogView>();
            Require(steleView.OptionButtons.Count == 4 && steleView.OptionButtons[0].interactable && !steleView.OptionButtons[3].interactable,
                "Record node enables Record choices and disables '下一页' before choosing");
            yield return CaptureStatueFrame("stele-record");

            steleView.OptionButtons[0].onClick.Invoke();
            yield return null;
            string recordTitle = catalog.Localize("option_stroy_record_title");
            Require(steleView.optionTitleText.text == recordTitle && steleView.OptionButtons[3].interactable,
                "Picking Record option shows global stats title and enables Next");
            yield return CaptureStatueFrame("stele-recorded");

            steleView.OptionButtons[3].onClick.Invoke();
            yield return null;
            Require(steleView.OptionButtons.Count == 1 && steleView.resultContent.gameObject.activeSelf,
                "Award node 225 shows reward preview and single '领取奖励' button");
            yield return CaptureStatueFrame("stele-award");

            steleView.OptionButtons[0].onClick.Invoke();
            yield return null;
            Require(EntityState(3802) == 1 && Field<GameObject>("map11SteleDialogRoot") == null,
                "3802 completes State 1 and closes after claiming award");
            Require(save.InventoryCount(2) == before2 + 120 && save.InventoryCount(57) == before57 + 30,
                "3802 grants Item 2 x120 and Item 57 x30");

            // Review mode at State 1: opens at root 221 with recorded choice and hides GetAward on 225.
            Invoke("Interact", entities[3802]);
            yield return new WaitForSecondsRealtime(0.25f);
            steleView = Field<GameObject>("map11SteleDialogRoot").GetComponent<OfficialOptionStoryDialogView>();
            Require(steleView.optionTitleText.text == recordTitle && steleView.OptionButtons[3].interactable,
                "3802 State 1 enters Review Mode showing saved choice");
            steleView.OptionButtons[3].onClick.Invoke();
            yield return null;
            Require(steleView.OptionButtons.Count == 0 && !steleView.resultContent.gameObject.activeSelf,
                "3802 Review Mode hides reward preview and GetAward button");
            yield return CaptureStatueFrame("stele-review");
            steleView.CloseButton.onClick.Invoke();
            yield return null;

            // 4. Multi-step Personality Stele 6563 (pid 4003, StoryKey 201 -> 202 -> 205).
            long before1 = save.InventoryCount(1);
            Invoke("Interact", entities[4003]);
            yield return null;
            steleView = Field<GameObject>("map11SteleDialogRoot").GetComponent<OfficialOptionStoryDialogView>();
            steleView.OptionButtons[1].onClick.Invoke(); // choose Record opt on 201
            yield return null;
            steleView.OptionButtons[2].onClick.Invoke(); // Next -> 202
            yield return null;
            steleView.OptionButtons[2].onClick.Invoke(); // choose Record opt on 202
            yield return null;
            steleView.OptionButtons[3].onClick.Invoke(); // Next -> 205 (Award)
            yield return null;
            steleView.OptionButtons[0].onClick.Invoke(); // GetAward
            yield return null;
            Require(EntityState(4003) == 1 && save.InventoryCount(1) > before1,
                "4003 completes multi-step story 201->202->205 and grants scaled rewards");

            // 5. Cold-load persistence check.
            Invoke("SaveLocalProgress");
            UnityEngine.Object.Destroy(runtime.gameObject);
            yield return null;
            OpenMap(canvas);
            yield return new WaitForSecondsRealtime(0.8f);
            save = Field<OfflineMainlineProgressSession>("progressionSave");
            entities = Field<IDictionary>("mapEntities");
            localSave = Field<object>("localSave");
            Require(EntityState(801) == 1 && EntityState(3802) == 1 && EntityState(4003) == 1,
                "Cold-load keeps wheel 801 and steles 3802/4003 at State 1");
            Require((bool)localSave.GetType().GetField("map11WheelSkipAnimation").GetValue(localSave),
                "Cold-load preserves wheel skip animation setting");
            wsArray = (Array)localSave.GetType().GetField("map11WheelStates").GetValue(localSave);
            ws801 = wsArray.Cast<object>().Single(x => (int)x.GetType().GetField("placementId").GetValue(x) == 801);
            Require(((int[])ws801.GetType().GetField("drawnIndices").GetValue(ws801)).Length == 2,
                "Cold-load preserves drawn wheel slots");
            Require(save.InventoryCount(112) == 1, "Cold-load preserves remaining wheel ticket count");
        }
    }
}
