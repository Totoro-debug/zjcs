using System;
using UnityEngine;
using UnityEngine.UI;

namespace Zjcs.Official.ProfessionUI
{
    public interface IWorldCharacterHp
    {
        long LastMaxHp { get; }
        long Hp { get; }
        event Action MaxHpUpdated;
        event Action HpUpdated;
    }

    // GameCharacterHpUI: bind the local fight component at Init, preserving
    // UIBase enable/disable subscriptions and the original slider update order.
    public sealed class WorldGameCharacterHpUI : UIBase
    {
        [SerializeField] private Slider mSlider;
        private IWorldCharacterHp fight;
        public void Init(IWorldCharacterHp value)
        {
            if (value == null) throw new ArgumentNullException(nameof(value));
            InitWrapper(() => fight = value);
        }
        protected override void OnEnableAndInited()
        {
            base.OnEnableAndInited();
            fight.MaxHpUpdated += UpdateMaxHp;
            fight.HpUpdated += UpdateHp;
            UpdateMaxHp();
            UpdateHp();
        }
        protected override void OnDisableAndInited()
        {
            if (fight != null)
            {
                fight.MaxHpUpdated -= UpdateMaxHp;
                fight.HpUpdated -= UpdateHp;
            }
            base.OnDisableAndInited();
        }
        private void UpdateMaxHp() => mSlider.maxValue = fight.LastMaxHp;
        private void UpdateHp() => mSlider.value = fight.Hp;
    }
}
