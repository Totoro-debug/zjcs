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
            if (!IsPlayerInStoryMap(10, 0) || HasStory("FirstBattle") || localSave.firstBattleIntroShown || dialogueWaiting
                || navigation.movementPath != null || battleController != null)
                return;
            if (firstBattleNpc == null)
                firstBattleNpc = entityView.SpawnStoryEntity(8402,
                    "Map/Common/EntityDisplaysWorldNPC/WorldNPC_Common/8402_view", new Vector2(23, 23));
            PlayStory("FirstBattle", 0, () =>
            {
                navigation.movementCompletion = () => PlayStory("FirstBattle", 1, () =>
                {
                    localSave.firstBattleIntroShown = true;
                    SaveLocalProgress();
                });
                navigation.StartMovement(new MapGridPoint(23, 22), null);
            });
        }

    }
}
