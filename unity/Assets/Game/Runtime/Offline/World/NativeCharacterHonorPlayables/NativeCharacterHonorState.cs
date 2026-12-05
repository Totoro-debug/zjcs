using System;
using System.Collections;
using System.Threading;
using Cysharp.Threading.Tasks;
using Zjcs.Official.CharacterHonorPlayables;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldPlayerInput;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeWorldPlayerInput;

namespace Zjcs.Offline.World.NativeCharacterHonorPlayables
{
    // Single-player lite-info boundary: read the same local player's actual
    // appearance object. No remote player or replacement appearance is created.
    public sealed class NativeCharacterHonorState:IHonorTitleState
    {
        private readonly NativeMap14SharedAssemblies shared;
        private readonly NativeWorldPlayerInputTargets targets;
        public NativeCharacterHonorState(NativeMap14SharedAssemblies shared)
        { this.shared=shared??throw new ArgumentNullException(nameof(shared));targets=new NativeWorldPlayerInputTargets(shared); }
        private object MainPlayer=>shared.Shared.GetType("MeManager",true).GetProperty("MainPlayer").GetValue(null);
        private static object Get(object owner,string name)=>NativeMap14SharedPrefabs.Get(owner,name);
        public long MainPlayerId=>(long)Get(MainPlayer,"Id");
        public int WorldFastTransferActionId=>(int)Get(shared.Shared.GetType("Parsers",true).GetProperty("GameSettings").GetValue(null),"WorldFastTranserActionId");
        public int ActionClassId(ActionAgentActionData action)=>(int)Get(Get(action.Original,"Entity"),"ClassId");
        public IMapActorInputTarget GetTargetData(CharacterComponentData character)=>targets.GetTargetData(character);
        public UniTask<IHonorTitleLiteInfo> GetLiteInfo(IMapActorInputTarget target,CancellationToken cancellationToken)
        {
            cancellationToken.ThrowIfCancellationRequested();
            if(target==null||!target.IsPlayer||target.TargetId!=MainPlayerId)
                throw new InvalidOperationException("The offline honor-title service requires the owning local player.");
            return UniTask.FromResult<IHonorTitleLiteInfo>(new Info(Get(Get(MainPlayer,"AppearanceData"),"RawData")));
        }
        public IHonorTitleCancellation CreateCancellation()=>new Cancellation(Activator.CreateInstance(Type.GetType("R3.CancellationDisposable, R3",true)));
        private sealed class Cancellation:IHonorTitleCancellation
        {
            private readonly object original;
            public Cancellation(object original){this.original=original;}
            public CancellationToken Token=>(CancellationToken)Get(original,"Token");
            public void Dispose()=>((IDisposable)original).Dispose();
        }
        private sealed class Info:IHonorTitleLiteInfo,IHonorTitleAppearance,IHonorTitleItems
        {
            private readonly object original;
            public Info(object original){this.original=original;}
            public IHonorTitleAppearance AppearanceData=>this;
            public IHonorTitleItems HonorItemDict=>this;
            public bool TryGetValue(HonorType type,out int value)
            {
                var source=Get(original,"HonorItemDict");var method=source.GetType().GetMethod("TryGetValue");
                var key=Enum.ToObject(method.GetParameters()[0].ParameterType,(int)type);var args=new object[]{key,0};
                bool found=(bool)method.Invoke(source,args);value=(int)args[1];return found;
            }
        }
    }
}
