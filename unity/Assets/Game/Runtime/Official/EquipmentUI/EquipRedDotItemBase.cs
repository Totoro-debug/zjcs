using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.ProfessionUI;
using EquipPos = Zjcs.Official.HomeHudUI.EquipPos;

namespace Zjcs.Official.EquipmentUI
{
    [RequireComponent(typeof(EquipPosListConfig))]
    public class EquipRedDotItemBase : ProfessionRedDotItemBase
    {
        private EquipPosListConfig mEquipPosListConfig;
        public EquipPosListConfig EquipPosListConfig
        {
            get
            {
                if (!mEquipPosListConfig) mEquipPosListConfig = GetComponent<EquipPosListConfig>();
                return mEquipPosListConfig;
            }
        }
        protected List<EquipPos> EquipPosList => EquipPosListConfig.EquipPosList;

        protected override void OnEnableAndInited()
        {
            base.OnEnableAndInited();
            EquipPosListConfig.OnEquipPosListUpdate += EquipPosListConfig_OnEquipPosListUpdate;
        }
        protected override void OnDisableAndInited()
        {
            base.OnDisableAndInited();
            EquipPosListConfig.OnEquipPosListUpdate -= EquipPosListConfig_OnEquipPosListUpdate;
        }
        private void EquipPosListConfig_OnEquipPosListUpdate(List<EquipPos> positions) => Refresh();
        public virtual void SetEquipPos(EquipPos position)
        {
            EquipPosList.Clear(); EquipPosList.Add(position); Refresh();
        }
        public virtual void SetEquipPos(List<EquipPos> positions)
        {
            EquipPosList.Clear(); EquipPosList.AddRange(positions); Refresh();
        }
    }
}
