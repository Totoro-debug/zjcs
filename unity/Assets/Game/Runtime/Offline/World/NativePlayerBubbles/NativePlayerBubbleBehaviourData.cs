using System;
using Zjcs.Official.PlayerBubbles;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativePlayerBubbles
{
    // Retain the actual Console status instance; no parallel status or rules.
    public class NativePlayerBubbleBehaviourData:IPlayerBubbleBehaviourData
    {
        public object Original {get;}
        protected NativePlayerBubbleBehaviourData(object original){Original=original;}
        public PlayerBehaviourStatus Status=>(PlayerBehaviourStatus)Convert.ToInt32(NativeMap14SharedPrefabs.Get(Original,"Status"));
        public static NativePlayerBubbleBehaviourData Create(NativeMap14SharedAssemblies shared,object original)
        {
            if(shared==null)throw new ArgumentNullException(nameof(shared));
            if(original==null||!shared.CommonType("PlayerBehaviourStatusData").IsInstanceOfType(original))
                throw new ArgumentException("Bind the original shared behaviour-status object.",nameof(original));
            return shared.CommonType("PlayerEatCookingStatusData").IsInstanceOfType(original)?new EatCooking(original):new NativePlayerBubbleBehaviourData(original);
        }
        sealed class EatCooking:NativePlayerBubbleBehaviourData,IPlayerBubbleEatCookingData
        {
            public EatCooking(object original):base(original){}
            public int UseItemId=>(int)NativeMap14SharedPrefabs.Get(Original,"UseItemId");
        }
    }
}
