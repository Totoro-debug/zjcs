using System;
using System.Collections.Generic;
using TMPro;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Offline.World.NativeChatEmoji
{
    // The official launch installs TextMeshProResourceLoader; its LoadAsset
    // returns the original resource operation's Result. Stock desktop TMP
    // exposes the equivalent request boundary through OnSpriteAssetRequest.
    public sealed class NativeChatEmojiTmpResources:IDisposable
    {
        readonly IProfessionImageResourceLoader resources;
        readonly Dictionary<string,string> paths=new Dictionary<string,string>(StringComparer.Ordinal);
        readonly Dictionary<string,IProfessionAssetOperation<TMP_SpriteAsset>> retained=new Dictionary<string,IProfessionAssetOperation<TMP_SpriteAsset>>(StringComparer.Ordinal);
        bool disposed;
        public int OpenHandles=>retained.Count;
        public NativeChatEmojiTmpResources(IProfessionImageResourceLoader resources,OfflineProfessionImageCatalog catalog)
        {
            this.resources=resources??throw new ArgumentNullException(nameof(resources));
            if(!catalog||catalog.Entries==null)throw new ArgumentNullException(nameof(catalog));
            foreach(var entry in catalog.Entries)
                if(entry.Asset is TMP_SpriteAsset sprite)paths.Add(sprite.name,entry.Path);
            TMP_Text.OnSpriteAssetRequest+=Load;
        }
        TMP_SpriteAsset Load(int hash,string name)
        {
            if(disposed||!paths.TryGetValue(name,out var path))return null;
            if(!retained.TryGetValue(name,out var operation))
            {
                operation=resources.LoadAsset<TMP_SpriteAsset>(path);retained.Add(name,operation);
            }
            return operation.Result;
        }
        public void Dispose()
        {
            if(disposed)return;disposed=true;TMP_Text.OnSpriteAssetRequest-=Load;
            foreach(var operation in retained.Values)operation.Dispose();retained.Clear();
        }
    }
}
