#if UNITY_EDITOR
using System;
using System.Collections;
using System.Linq;
using System.Threading;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Home;
using Zjcs.Official.EquipmentUI;
using Zjcs.Presentation.Character;
using Zjcs.Presentation.Home;

public sealed partial class InitialMainlineHomeRunner
{
    private IEnumerator CheckPreparationChain(HomeTutorialRunner runner)
    {
        var catalog = HomeTutorialCatalog.LoadInitialMainline();
        float deadline = Time.realtimeSinceStartup + 180, nextInput = 0;
        string lastNode = null;
        var clickedNodes = new System.Collections.Generic.HashSet<string>();
        while (!runner.IsGuideCompleted("FirstEquipSkill") && Time.realtimeSinceStartup < deadline)
        {
            Require(!runner.IsBlocked, runner.LastError);
            var guide = catalog.Guides.FirstOrDefault(value => value.name == runner.ActiveGuideName);
            var node = guide?.nodes.FirstOrDefault(value => value.id == runner.ActiveNodeId);
            string key = runner.ActiveGuideName + ":" + runner.ActiveNodeId;
            if (lastNode != key)
            {
                lastNode = key;
                deadline = Time.realtimeSinceStartup + 90;
                Debug.Log("INITIAL_PREPARATION_CHAIN_NODE " + key + ":" + node?.type + ":" + Time.realtimeSinceStartup);
            }
            if (Time.realtimeSinceStartup >= nextInput)
            {
                if (node?.type == "WaitTabItemStateNode" || node?.type == "ClickBtnNode")
                {
                    var target = home.NativeStorageStoryNodes.GetNode(JsonUtility.FromJson<RepairFields>(node.payload).StoryUIKey);
                    var toggle = target ? target.GetComponent<Toggle>() : null;
                    if (target && (!toggle || !toggle.isOn) && ClickObject(target, waitForHit: true) && clickedNodes.Add(key))
                        // A synchronous first character-page load may consume
                        // the previous phase's clock. Bound the wait after its
                        // actual click acknowledgement; repeated clicks cannot
                        // extend a stalled node indefinitely.
                        deadline = Time.realtimeSinceStartup + 90;
                }
                else if (node?.type == "SelectFirstEquipNode")
                {
                    var list = UnityEngine.Object.FindObjectOfType<CharacterPanelEquipListPanel>();
                    Require(list, "The authored guide uses the actual original equipment list.");
                    using (var cancel = new CancellationTokenSource())
                    {
                        var first = list.GetFirstEquipSlot(cancel.Token).GetAwaiter();
                        while (!first.IsCompleted && Time.realtimeSinceStartup < deadline) yield return null;
                        Require(first.IsCompleted, "The source list presents a first candidate.");
                        yield return Capture("initial-chain-equipment-list.png");
                        // The source mask spans a row; click its actual icon at the left.
                        var icon = home.NativeStorageStoryNodes.GetNode("EquipListPanel.FirstItem");
                        while ((!icon || !icon.activeInHierarchy) && Time.realtimeSinceStartup < deadline)
                        {
                            yield return null;
                            icon = home.NativeStorageStoryNodes.GetNode("EquipListPanel.FirstItem");
                        }
                        Require(icon && icon.activeInHierarchy && icon.transform.IsChildOf(list.transform),
                            "The source first-candidate node registers its actual native item icon in the equipment list.");
                        ClickObject(icon, waitForHit: true);
                    }
                }
                else if (node?.type == "WearSkillNode")
                    yield return ClickPreparationSkill();
                nextInput = Time.realtimeSinceStartup + .3f;
            }
            yield return null;
        }
        Require(runner.IsGuideCompleted("FirstWearEquip") && runner.IsGuideCompleted("FirstEquipSkill"),
            "The original equipment and skill stories finish through actual native controls: " + lastNode + ":" + runner.LastError);
        Require(home.Profile.Save.Player.Equipment.Equipped.Any(slot => slot.Position == 10 && slot.InstanceId != 0),
            "The uninterrupted story durably equips the actual rewarded weapon.");
        Require(home.Profile.Save.Player.Skills.Plans[0].ActiveSkills.Any(id => id > 0),
            "The uninterrupted story durably installs the actual rewarded skill.");
        yield return Capture("initial-chain-preparation-complete.png");
        Debug.Log("INITIAL_PREPARATION_CHAIN_PASSED: real repair, weapon choice, equipment and skill guides without completing or skipping nodes in the fixture.");
    }

    private IEnumerator ClickPreparationSkill()
    {
        var panel = UnityEngine.Object.FindObjectOfType<CharacterSkillPanel>();
        Require(panel && panel.IsOpen, "The source preparation story opens the formal skill panel.");
        // WearSkillNode delays one frame before showing the selection mask
        // and resetting its detail flag. Let that phase finish before sending
        // the first input through the actual EventSystem.
        yield return null;
        yield return null;
        float deadline = Time.realtimeSinceStartup + 25;
        bool selected = false;
        while (!selected && Time.realtimeSinceStartup < deadline)
        {
            if (panel.StoryFirstSkillItem) selected = ClickObject(panel.StoryFirstSkillItem.gameObject, waitForHit: true);
            yield return null;
        }
        Require(selected, "The first displayed reward skill receives the masked process-local input.");
        Debug.Log("INITIAL_CHAIN_SKILL_SELECTED " + Time.realtimeSinceStartup);
        yield return null;
        yield return null;
        yield return ClickEquipmentControl("SkillDetailDialogPanel.EquipBtn");
        Debug.Log("INITIAL_CHAIN_SKILL_EQUIP_REQUEST " + Time.realtimeSinceStartup);
        yield return Capture("initial-chain-skill-empty-slot.png");
        deadline = Time.realtimeSinceStartup + 30;
        bool equipped = false;
        while (!equipped && Time.realtimeSinceStartup < deadline)
        {
            var slot = panel.StorySkillSlot(100, 0);
            if (slot) equipped = ClickObject(slot.gameObject, waitForHit: true);
            yield return null;
        }
        Require(equipped, "The source empty skill slot receives the masked process-local input.");
    }
}
#endif
