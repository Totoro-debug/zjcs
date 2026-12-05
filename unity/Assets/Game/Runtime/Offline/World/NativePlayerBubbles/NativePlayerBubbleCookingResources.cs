using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.PlayerBubbles;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.Cooking;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Offline.World.NativePlayerBubbles
{
    public sealed class NativePlayerBubbleCookingResources : IPlayerBubbleCookingResources, IDisposable
    {
        readonly OfficialCookingCatalog items;
        readonly IProfessionImageResourceLoader resources;
        readonly HashSet<SpriteLease> leases=new HashSet<SpriteLease>();
        bool disposed;
        public int OpenSpriteHandles=>leases.Count;

        public NativePlayerBubbleCookingResources(OfficialCookingCatalog items,IProfessionImageResourceLoader resources)
        {
            this.items=items??throw new ArgumentNullException(nameof(items));
            this.resources=resources??throw new ArgumentNullException(nameof(resources));
        }

        public string ItemIcon(int itemId)
        {
            if(!items.TryGetItem(itemId,out var item))throw new KeyNotFoundException("Original cooking item "+itemId);
            return item.icon;
        }

        public IPlayerBubbleSpriteHandle LoadSprite(string path)
        {
            if(disposed)throw new ObjectDisposedException(nameof(NativePlayerBubbleCookingResources));
            var lease=new SpriteLease(resources.LoadAsset<Sprite>(path),leases);leases.Add(lease);return lease;
        }
        public void Dispose(){if(disposed)return;disposed=true;foreach(var lease in new List<SpriteLease>(leases))lease.Dispose();}

        sealed class SpriteLease : IPlayerBubbleSpriteHandle
        {
            readonly IProfessionAssetOperation<Sprite> operation;
            readonly HashSet<SpriteLease> owner;bool disposed;
            public SpriteLease(IProfessionAssetOperation<Sprite> operation,HashSet<SpriteLease> owner){this.operation=operation;this.owner=owner;}
            public Sprite Result=>operation.Result;
            public void Dispose(){if(disposed)return;disposed=true;operation.Dispose();owner.Remove(this);}
        }
    }
}
