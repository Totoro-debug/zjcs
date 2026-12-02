using UnityEngine;

namespace Zjcs.Offline.World.NativeMap14EntityAssets
{
    public sealed class NativeMap14EntitySpriteBinding : MonoBehaviour
    {
        public string SourceKey;
        public SpriteRenderer Renderer;
        public SpriteMask Mask;

        public void Bind(NativeMap14EntitySpriteLibrary library) =>
            MainlineEntitySpriteBinding.Bind(Renderer, Mask, library.ForRenderer, SourceKey);
    }
}
