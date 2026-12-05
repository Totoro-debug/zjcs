using System;
using UnityEngine;
using Zjcs.Official.MapCharacterWaiting;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Object=UnityEngine.Object;

namespace Zjcs.Offline.World.NativeMapCharacterWaiting
{
    public sealed class NativeMapCharacterWaitingServices:IMapCharacterWaitingActions,IMapCharacterWaitingScene
    {
        readonly NativeMap14SharedAssemblies shared;
        readonly Action<GameObject> inject;
        public NativeMapCharacterWaitingServices(NativeMap14SharedAssemblies shared,Action<GameObject> inject)
        {this.shared=shared??throw new ArgumentNullException(nameof(shared));this.inject=inject??throw new ArgumentNullException(nameof(inject));}
        public bool TryGetByMapCharActionId(int playerActionId,out IMapCharacterWaitingAction info)
        {
            var parsers=shared.Shared.GetType("Parsers",true).GetField("Instance").GetValue(null);
            var parser=parsers.GetType().GetProperty("ChatActionInfoParser").GetValue(parsers)
                ??throw new InvalidOperationException("Load the original ChatActionInfoParser before character presentation.");
            var args=new object[]{playerActionId,null};
            bool found=(bool)parser.GetType().GetMethod("TryGetByMapCharActionId").Invoke(parser,args);
            info=found?new Info(args[1]):null;return found;
        }
        sealed class Info:IMapCharacterWaitingAction
        {
            readonly object original;
            public Info(object original){this.original=original??throw new ArgumentNullException(nameof(original));}
            public string SubResourcePath=>(string)NativeMap14SharedPrefabs.Get(original,"SubResourcePath");
        }
        public GameObject Instantiate(GameObject prefab,Transform parent,bool worldPositionStays)
        {
            var staging=new GameObject("Original waiting-icon service injection");staging.SetActive(false);staging.transform.SetParent(parent,false);
            GameObject instance=null;
            try
            {
                instance=Object.Instantiate(prefab,staging.transform,false);instance.SetActive(false);inject(instance);
                instance.transform.SetParent(parent,worldPositionStays);return instance;
            }
            catch{if(instance)Object.Destroy(instance);throw;}
            finally{Object.Destroy(staging);}
        }
    }
}
