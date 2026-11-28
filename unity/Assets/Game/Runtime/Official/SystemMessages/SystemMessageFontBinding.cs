using System;
using System.Collections.Generic;
using System.Reflection;
using TMPro;
using UnityEngine;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;

namespace Zjcs.Official.SystemMessages
{
    // Dynamic glyphs belong to the mounted view. Keep the source atlas immutable.
    public sealed class SystemMessageFontBinding : IDisposable
    {
        static readonly FieldInfo atlasCache=typeof(TMP_FontAsset).GetField("m_AtlasTexture",BindingFlags.Instance|BindingFlags.NonPublic)
            ??throw new MissingFieldException(typeof(TMP_FontAsset).FullName,"m_AtlasTexture");
        readonly List<Object> owned=new List<Object>();
        readonly Dictionary<TMP_FontAsset,TMP_FontAsset> fonts=new Dictionary<TMP_FontAsset,TMP_FontAsset>();
        bool disposed;
        public SystemMessageFontBinding(GameObject instance)
        {
            if(instance==null)throw new ArgumentNullException(nameof(instance));
            try
            {
                foreach(var text in instance.GetComponentsInChildren<TMP_Text>(true))
                {
                    var source=text.font;
                    if(source==null)throw new InvalidOperationException("The current native message font is missing.");
                    if(!fonts.TryGetValue(source,out var font))
                    {
                        font=Object.Instantiate(source);font.name=source.name;owned.Add(font);
                        var textures=new Texture2D[source.atlasTextures.Length];
                        for(int i=0;i<textures.Length;i++)
                        {
                            textures[i]=Object.Instantiate(source.atlasTextures[i]);owned.Add(textures[i]);
                        }
                        font.atlasTextures=textures;
                        // TMP initializes this cache while Instantiate still points at
                        // the source array. Its public array setter leaves it intact.
                        atlasCache.SetValue(font,textures[0]);
                        var material=Object.Instantiate(source.material);owned.Add(material);
                        material.mainTexture=textures[0];font.material=material;
                        font.ReadFontAssetDefinition();
                        if(font.atlasTexture!=textures[0] || font.atlasTexture==source.atlasTexture)
                            throw new InvalidOperationException("The native view must own its primary font atlas cache.");
                        fonts.Add(source,font);
                    }
                    text.font=font;text.fontSharedMaterial=font.material;
                    var language=text.GetComponent<WorldMultiLanguageText>();
                    if(language!=null)language.FontProvider=()=>font;
                }
            }
            catch{Dispose();throw;}
        }
        public void Dispose()
        {
            if(disposed)return;disposed=true;
            for(int i=owned.Count-1;i>=0;i--)if(owned[i]!=null)
            {
                if(Application.isPlaying)Object.Destroy(owned[i]);
                else Object.DestroyImmediate(owned[i]);
            }
            owned.Clear();fonts.Clear();
        }
    }
}
