using System;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldPlayerInput;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativeWorldPlayerInput
{
    public sealed class NativeWorldPlayerInputTargets : IMapPlayerInputTargets
    {
        private readonly NativeMap14SharedAssemblies shared;
        public NativeWorldPlayerInputTargets(NativeMap14SharedAssemblies shared)
        { this.shared = shared ?? throw new ArgumentNullException(nameof(shared)); }
        public IMapActorInputTarget Project(object original)
        {
            if (original == null) return null;
            if (!shared.CommonType("ActorTargetData").IsInstanceOfType(original))
                throw new ArgumentException("An original shared actor target is required.", nameof(original));
            return new Target(shared, original);
        }
        public IMapActorInputTarget GetTargetData(CharacterComponentData character)
        {
            if (character == null) throw new ArgumentNullException(nameof(character));
            return Project(NativeMap14SharedPrefabs.Get(character.Original, "TargetData"));
        }
        private sealed class Target : IMapActorInputTarget
        {
            private readonly NativeMap14SharedAssemblies shared;
            private readonly object original;
            public Target(NativeMap14SharedAssemblies shared, object original)
            { this.shared=shared; this.original=original; }
            private object Get(string name) => NativeMap14SharedPrefabs.Get(original,name);
            public ActorTargetType TargetType => (ActorTargetType)Convert.ToInt32(Get("TargetType"));
            public long TargetId => (long)Get("TargetId");
            public long ServerId => Convert.ToInt64(Get("ServerId"));
            public bool IsNpc => (bool)Get("IsNpc");
            public bool IsPlayer => (bool)Get("IsPlayer");
            public bool TryGetActorName(out string name)
            {
                var args=new object[] { null };
                bool result=(bool)original.GetType().GetMethod("TryGetActorName").Invoke(original,args);
                name=(string)args[0];return result;
            }
            public string GetFigurePath(Sex sex) => (string)original.GetType().GetMethod("GetFigurePath")
                .Invoke(original,new[] { Enum.ToObject(shared.CommonType("Sex"),(int)sex) });
            public bool CheckActorCanAssist(int playType) => (bool)original.GetType().GetMethod("CheckActorCanAssist")
                .Invoke(original,new[] { Enum.ToObject(shared.CommonType("RobotInvitePlayType"),playType) });
        }
    }
}
