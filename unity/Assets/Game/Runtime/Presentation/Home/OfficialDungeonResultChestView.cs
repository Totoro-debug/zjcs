using System;
using UnityEngine;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.PartnersUI;

namespace Zjcs.Presentation.Home
{
    // Current DailyDungeonChestUI fields; the single-player result host owns effects and rewards.
    public sealed class OfficialDungeonResultChestView : MonoBehaviour
    {
        public ProfessionNativeUiGraphic SkeletonGraphic;
        public SkeletonGraphicAnimSequence AnimSequence;
        private Action<GameObject> openEffect, gradeEffect;
        private Action opened;
        public PartnerNativeUiActor Actor => SkeletonGraphic.GetComponent<PartnerNativeUiActor>();

        public void Configure(PartnerNativeUiSkeletonAsset asset, Action<GameObject> playOpen,
            Action<GameObject> playGrade, Action finishAction)
        {
            if (!SkeletonGraphic || !AnimSequence || !Actor)
                throw new InvalidOperationException("Current native dungeon chest fields are unbound.");
            openEffect = playOpen;
            gradeEffect = playGrade;
            opened = finishAction;
            Actor.SelectAsset(asset);
            AnimSequence.Configure(component => Actor);
            AnimSequence.SetSkeletonGraphic(SkeletonGraphic);
            AnimSequence.OnAnimStart = OnAnimCompleted;
        }

        public void OpenChest()
        {
            AnimSequence.Play();
            openEffect?.Invoke(gameObject);
        }

        private void OnAnimCompleted(string animationName)
        {
            if (animationName != "open_01") return;
            gradeEffect?.Invoke(SkeletonGraphic.gameObject);
            opened?.Invoke();
        }
    }
}
