using UnityEngine;
using System;

namespace Zjcs.Presentation.Home
{
    // Original DailyDungeonEquipAward show/animation-event order. Item details
    // remain owned by the separately migrated shared item module.
    public sealed class DailyDungeonResultAwardSlotAdapter : MonoBehaviour
    {
        [SerializeField] private GameObject mAwardGo;
        [SerializeField] private GameObject mLoopEffectGo;
        [SerializeField] private Transform mIconSlot;
        [SerializeField] private Animation mAnimation;

        public GameObject AwardGo => mAwardGo;
        public GameObject LoopEffectGo => mLoopEffectGo;
        public Transform IconSlot => mIconSlot;
        public Animation Animation => mAnimation;
        public Action PlayOpenEffect;
        public void ShowAward()
        {
            AwardGo.SetActive(true);
            Animation.Play();
        }
        public void OpenAward() => PlayOpenEffect?.Invoke();
        public void OnGameObjectPoolReset() => PlayOpenEffect = null;
        public void OnGameObjectPoolClear() => PlayOpenEffect = null;
    }
}
