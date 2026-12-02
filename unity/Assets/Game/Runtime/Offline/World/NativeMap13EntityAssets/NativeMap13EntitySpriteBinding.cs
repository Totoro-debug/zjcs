using UnityEngine;

namespace Zjcs.Offline.World.NativeMap13EntityAssets
{
    public sealed class NativeMap13EntitySpriteBinding : MonoBehaviour
    {
        public string SourceKey;
        public SpriteRenderer Renderer;
        public SpriteMask Mask;

        public void Bind(NativeMap13EntitySpriteLibrary library) =>
            MainlineEntitySpriteBinding.Bind(Renderer, Mask, library.ForRenderer, SourceKey);
    }
}
