using System;
using System.Collections.Generic;
using System.Reflection;
using TMPro;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

namespace Zjcs.Validation.HomeCommon
{
    public static class HomeValidationFonts
    {
        private sealed class Operation<T> : IProfessionAssetOperation<T> where T : Object
        {
            public T Result { get; set; }
            public Action Released;
            public bool IsValid => true;
            public int Status => 1;
            public event Action<IProfessionAssetOperation<T>> Completed { add { } remove { } }
            public void Dispose() => Released?.Invoke();
        }

        private sealed class Loader : IProfessionImageResourceLoader
        {
            public Font Font;
            public TextAsset Config;
            public int Loaded, Released;
            public IProfessionAssetOperation<T> LoadAsset<T>(string path) where T : Object
            {
                if (typeof(T) == typeof(TextAsset)) return new Operation<T> { Result = Config as T };
                if (typeof(T) != typeof(Font) || path != "verified-font") throw new InvalidOperationException(path);
                Loaded++;
                return new Operation<T> { Result = Font as T, Released = () => Released++ };
            }
            public IProfessionAssetOperation<T> LoadAssetAsync<T>(string path) where T : Object => LoadAsset<T>(path);
            public IProfessionAssetOperation<T> LoadAssetByGuid<T>(string guid) where T : Object => throw new NotSupportedException();
            public IProfessionAssetOperation<T> LoadAssetAsyncByGuid<T>(string guid) where T : Object => throw new NotSupportedException();
        }

        // Exercise the resource lifetime with real TMP clones and the verified font.
        // The loader only counts leases; no font, glyph or material is substituted.
        public static void CheckDuplicateNativeFonts(TMP_FontAsset native, Action<bool, string> require)
        {
            require(native && native.sourceFontFile, "Font lease check uses an already bound native font");
            var clones = new TMP_FontAsset[3];
            var config = new TextAsset("{}");
            var loader = new Loader { Font = native.sourceFontFile, Config = config };
            var service = new FontAssetFontService(loader, _ => new FontAssetFontConfig {
                FontAssetInfoDict = new Dictionary<string, FontAssetFontConfig.Info> {
                    [native.name] = new FontAssetFontConfig.Info { FontPath = "verified-font" }
                }
            });
            try {
                var source = typeof(TMP_FontAsset).GetField("m_SourceFontFile", BindingFlags.NonPublic | BindingFlags.Instance);
                for (int index = 0; index < clones.Length; index++) {
                    clones[index] = Object.Instantiate(native);
                    clones[index].name = native.name;
                    source.SetValue(clones[index], null);
                }
                service.SetupFont(clones[0]); service.SetupFont(clones[1]); service.SetupFont(clones[0]);
                require(loader.Loaded == 1 && loader.Released == 0 &&
                    clones[0].sourceFontFile == native.sourceFontFile && clones[1].sourceFontFile == native.sourceFontFile,
                    "Distinct same-name native fonts bind one retained raw-font lease");
                require(clones[0].material == native.material && clones[1].atlasTextures[0] == native.atlasTextures[0] &&
                    clones[0].glyphTable.Count == native.glyphTable.Count,
                    "Binding preserves native material, atlas and glyph table");
                service.ReleaseFont(native.name); service.ReleaseFont(native.name);
                require(loader.Released == 1, "Explicit font release disposes the retained lease exactly once");
                service.SetupFont(clones[2]);
                require(loader.Loaded == 2 && clones[2].sourceFontFile == native.sourceFontFile,
                    "A later native instance reacquires its font after release");
                service.Dispose(); service.Dispose();
                require(loader.Released == 2, "Service disposal releases the remaining lease exactly once");
            }
            finally {
                service.Dispose();
                foreach (var clone in clones) if (clone) Object.Destroy(clone);
                Object.Destroy(config);
            }
        }
    }
}
