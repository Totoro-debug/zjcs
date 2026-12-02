using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.PartnersUI;

namespace Zjcs.Offline.HomeTaskWindowUI
{
    // Reuse formal partner model loading, KeepScale binding and current original
    // initial-animation rules. The task controller owns the returned handle.
    public sealed class OfflineHomeTaskNpcFigures
    {
        readonly OfflinePartnerDetailPresentationServices presentation;
        readonly Func<int, string> figurePath;
        readonly OfflinePartnerNpcInitialAnimations animations;

        public OfflineHomeTaskNpcFigures(OfflinePartnerDetailPresentationServices presentation,
            Func<int, string> figurePath, OfflinePartnerNpcInitialAnimations animations = null)
        {
            this.presentation = presentation ?? throw new ArgumentNullException(nameof(presentation));
            this.figurePath = figurePath ?? throw new ArgumentNullException(nameof(figurePath));
            this.animations = animations ?? OfflinePartnerNpcInitialAnimations.LoadDefault();
        }

        public IProfessionAssetOperation<GameObject> Load(int npcId) => presentation.LoadPrefab(figurePath(npcId));
        public GameObject Instantiate(GameObject prefab, Transform parent) => presentation.InstantiateKeepScale(prefab, parent);
        public void InitializeAnimation(GameObject model, int npcId) => animations.TryOverride(model, npcId);
    }
}
