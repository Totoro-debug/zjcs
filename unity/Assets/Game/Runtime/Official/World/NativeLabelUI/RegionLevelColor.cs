using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace Zjcs.Official.World.NativeLabelUI
{
    public abstract class RegionLevelColor : MonoBehaviour
    {
        [Header("变色对象"), SerializeField] protected List<Graphic> mGraphics;
        [Header("变色对象"), SerializeField] protected List<TextMeshProColorProxy> mTmpMediators;
        [SerializeField] protected List<SpriteRenderer> mSprites;

        public void SetColorByLevel(int level)
        {
            Color color = GetLevelColor(level);
            foreach (Graphic graphic in mGraphics) graphic.color = color;
            foreach (TextMeshProColorProxy mediator in mTmpMediators) mediator.SetColor(color);
            foreach (SpriteRenderer sprite in mSprites) sprite.color = color;
        }

        protected abstract Color GetLevelColor(int level);
    }
}
