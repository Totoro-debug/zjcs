using System;
using System.Linq;
using UnityEngine;

namespace Zjcs.Offline.World.NativeMap13EntityAssets
{
    public sealed class NativeMap13EntitySpriteLibrary : IDisposable
    {
        private readonly MainlineEntitySpriteLibrary library;

        public NativeMap13EntitySpriteLibrary(NativeMap13EntitySpriteCatalog catalog)
        {
            if (!catalog) throw new ArgumentNullException(nameof(catalog));
            library = new MainlineEntitySpriteLibrary(catalog.manifest, 13,
                catalog.packages.Select(package => (package.key, package.sha256, package.data)),
                catalog.sprites.Select(sprite => (sprite.key, sprite.package, sprite.assetName, sprite.originalName)),
                catalog.renderers.Select(renderer => (renderer.sourceKey, renderer.spriteKey)));
        }

        public Sprite ForRenderer(string sourceKey) => library.ForRenderer(sourceKey);
        public Sprite Require(string key) => library.Require(key);
        public AssetBundle Package(string key) => library.Package(key);
        public T LoadAsset<T>(string key, string alias) where T : UnityEngine.Object => library.LoadAsset<T>(key, alias);
        public void Dispose() => library.Dispose();
    }
}
