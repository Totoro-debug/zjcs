using System;
using UnityEngine;

namespace Zjcs.Offline.World
{
    public static class MainlineEntitySpriteBinding
    {
        public static void Bind(SpriteRenderer renderer, SpriteMask mask, Func<string, Sprite> resolve, string sourceKey)
        {
            if ((renderer ? 1 : 0) + (mask ? 1 : 0) != 1)
                throw new InvalidOperationException("Original sprite component target is not unique.");
            Sprite sprite = resolve(sourceKey);
            if (renderer) renderer.sprite = sprite;
            else mask.sprite = sprite;
        }
    }
}
