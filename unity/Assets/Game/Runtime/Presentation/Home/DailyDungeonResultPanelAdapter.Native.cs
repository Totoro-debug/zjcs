using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class DailyDungeonResultPanelAdapter
    {
        public const string ResourcePath="Dungeons/UI/GameEndPanelDailyDungeon";
        public Zjcs.Official.BattleResultUI.GameEndPanelBase GameEndPanelBase;
        public Zjcs.Official.DungeonSettlementUI.DailyDungeonCostMoneyContent CostMoneyContent;
        public Transform PlayerSlot;
        public GameObject PlayerPrefab;
        public Button LeaveEndUIBtn;
        [Serializable] private sealed class QualityPlayables
        {
            public List<WorldMonoKeyValuePair<int,GameObject>> mSerializeBuffer;
        }
        [SerializeField] private List<int> mDropRandomItems;
        [SerializeField] private QualityPlayables mQuilityPlayable;
        [SerializeField] private GameObject mDefaultQuilityPlayable;
        [SerializeField] private float mChangedDelayTime;
        [SerializeField] private WorldMultiLanguageText mDifficultyText;
        [SerializeField] private Image mGradeImage;
        [SerializeField] private Zjcs.Official.DungeonSettlementUI.DailyDungeonAwardContent mAwardContent;
    }
}
