using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Zjcs.Offline.Equipment;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Combat.Official;
using Zjcs.Offline.Progression;
using Zjcs.Offline.Skills;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Presentation.Combat;
using Zjcs.Presentation.Character;
using Zjcs.Presentation.Commerce;
using Zjcs.Presentation.OfflineWorld;
using Zjcs.Official.World;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private void StartFirstBattleIntroduction()
        {
            if (AutoStartPaused || !IsPlayerInStoryMap(10, 0) || storyRunning || dialogueWaiting
                || navigation.movementPath != null || battleController != null)
                return;
            if (HasStory("FirstBattle"))
            {
                EvaluateAutoStartStories();
                return;
            }
            Map10RuntimeStory graph = stories["FirstBattle"];
            Map10RuntimeStoryNode condition = graph.nodes.Single(node => node.type == "WaitStartStoryNode");
            int canStart = StoryNext(condition, "CanStart");
            if (canStart != 0 && !EvaluateStoryBoolean(graph, FindStoryNode(graph, canStart))) return;
            StartStoryGraph("FirstBattle", null, null);
        }

    }
}
