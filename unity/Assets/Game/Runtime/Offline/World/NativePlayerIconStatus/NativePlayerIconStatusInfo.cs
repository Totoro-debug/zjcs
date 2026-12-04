using System;
using System.Reflection;
using Zjcs.Official.TeamUI;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativePlayerIconStatus
{
    // Borrow the original Console status object. Its original HP recovery and
    // TimeManager logic remain the only implementation of these properties.
    public sealed class NativePlayerIconStatusInfo:IPlayerIconLiteStatusInfo
    {
        public object Original { get; }
        readonly PropertyInfo id,online,hp;
        readonly MethodInfo recovering;
        public NativePlayerIconStatusInfo(NativeMap14SharedAssemblies shared,object original)
        {
            if(shared==null)throw new ArgumentNullException(nameof(shared));
            if(original==null)throw new ArgumentNullException(nameof(original));
            var type=shared.CommonType("CharacterLiteStatusInfo");
            if(!type.IsInstanceOfType(original))throw new ArgumentException("Use the owning original shared status object.",nameof(original));
            Original=original;id=type.GetProperty("Id");online=type.GetProperty("Online");hp=type.GetProperty("HpPercent");
            recovering=type.GetMethod("IsHpRecovering",Type.EmptyTypes);
        }
        public long Id=>(long)id.GetValue(Original);
        public bool Online=>(bool)online.GetValue(Original);
        public float HpPercent=>(float)hp.GetValue(Original);
        public bool IsHpRecovering()=>(bool)recovering.Invoke(Original,null);
    }
}
