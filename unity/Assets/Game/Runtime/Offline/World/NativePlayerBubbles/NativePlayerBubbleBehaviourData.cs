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
            if(shared.CommonType("PlayerEatCookingStatusData").IsInstanceOfType(original))return new EatCooking(original);
            return shared.CommonType("PlayerChatStatusData").IsInstanceOfType(original)?new Chat(shared,original):new NativePlayerBubbleBehaviourData(original);
        }
        sealed class EatCooking:NativePlayerBubbleBehaviourData,IPlayerBubbleEatCookingData
        {
            public EatCooking(object original):base(original){}
            public int UseItemId=>(int)NativeMap14SharedPrefabs.Get(Original,"UseItemId");
        }
        sealed class Chat:NativePlayerBubbleBehaviourData,IPlayerBubbleChatStatusData
        {
            readonly NativeMap14SharedAssemblies shared;
            public Chat(NativeMap14SharedAssemblies shared,object original):base(original){this.shared=shared;}
            public ChatChannelType ChannelType=>(ChatChannelType)Convert.ToInt32(NativeMap14SharedPrefabs.Get(Original,"ChannelType"));
            public long ChannelId=>(long)NativeMap14SharedPrefabs.Get(Original,"ChannelId");
            public bool IsSameChannel(ChatChannelType type,long id)=>(bool)Original.GetType().GetMethod("IsSameChannel").Invoke(Original,new[]{Enum.ToObject(shared.CommonType("ChatChannelType"),(int)type),(object)id});
        }
    }
}
