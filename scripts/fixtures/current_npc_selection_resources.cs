using System;
using System.Collections.Generic;
using UnityEngine;
using N = Zjcs.Official.NpcAdventureUI;
using P = Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.NpcAdventureUI
{
    public sealed class OfflineNpcSelectionResources : P.IProfessionImageResourceLoader
    {
        readonly Dictionary<string,UnityEngine.Object> paths=new Dictionary<string,UnityEngine.Object>(StringComparer.Ordinal);
        readonly Dictionary<string,UnityEngine.Object> guids=new Dictionary<string,UnityEngine.Object>(StringComparer.Ordinal);
        public int OutstandingOperations { get; private set; }
        public OfflineNpcSelectionResources(N.NpcSelectionAssets assets)
        {
            if(!assets || string.IsNullOrEmpty(assets.Manifest))throw new ArgumentException("Use current native NPC selection assets.",nameof(assets));
            foreach(var row in assets.Images)
            {
                Add(paths,row.Path,row.Sprite);
                Add(guids,row.AssetGuid,row.Sprite);
            }
            foreach(var row in assets.ProfessionImages)Add(guids,row.AssetGuid,row.Sprite);
            Add(guids,assets.HintAssetGuid,assets.HintPrefab);
        }
        static void Add(Dictionary<string,UnityEngine.Object> index,string key,UnityEngine.Object value)
        {
            if(string.IsNullOrEmpty(key) || !value)throw new InvalidOperationException("A current NPC resource binding is incomplete.");
            if(index.TryGetValue(key,out var prior))
            {
                if(prior!=value)throw new InvalidOperationException("Conflicting current NPC resource binding: "+key);
            }
            else index.Add(key,value);
        }
        public N.INpcSelectionSpriteLease Sprite(string path) => new SpriteLease(LoadAsset<Sprite>("Assets/Image/"+path));
        public N.INpcSelectionSpriteLease SpriteByGuid(string guid) => new SpriteLease(LoadAssetByGuid<Sprite>(guid));
        public P.IProfessionAssetOperation<T> LoadAsset<T>(string path) where T:UnityEngine.Object => Load<T>(paths,path);
        public P.IProfessionAssetOperation<T> LoadAssetAsync<T>(string path) where T:UnityEngine.Object => LoadAsset<T>(path);
        public P.IProfessionAssetOperation<T> LoadAssetByGuid<T>(string guid) where T:UnityEngine.Object => Load<T>(guids,guid);
        public P.IProfessionAssetOperation<T> LoadAssetAsyncByGuid<T>(string guid) where T:UnityEngine.Object => LoadAssetByGuid<T>(guid);
        P.IProfessionAssetOperation<T> Load<T>(Dictionary<string,UnityEngine.Object> index,string key) where T:UnityEngine.Object
        {
            index.TryGetValue(key,out var value);OutstandingOperations++;
            return new Operation<T>(value as T,()=>OutstandingOperations--);
        }
        sealed class SpriteLease : N.INpcSelectionSpriteLease
        {
            readonly P.IProfessionAssetOperation<Sprite> operation;
            public SpriteLease(P.IProfessionAssetOperation<Sprite> operation){this.operation=operation;}
            public Sprite Result => operation.Result;
            public void Dispose() => operation.Dispose();
        }
        sealed class Operation<T> : P.IProfessionAssetOperation<T> where T:UnityEngine.Object
        {
            T result;
            readonly int status;
            Action release;
            public Operation(T result,Action release){this.result=result;status=result ? 2 : 3;this.release=release;}
            public bool IsValid => release!=null;
            public int Status { get { Check();return status; } }
            public T Result { get { Check();return result; } }
            public event Action<P.IProfessionAssetOperation<T>> Completed
            {
                add { Check();value(this); }
                remove { Check(); }
            }
            public void Dispose(){var callback=release;if(callback==null)return;release=null;result=null;callback();}
            void Check(){if(release==null)throw new ObjectDisposedException(nameof(Operation<T>));}
        }
    }
}
