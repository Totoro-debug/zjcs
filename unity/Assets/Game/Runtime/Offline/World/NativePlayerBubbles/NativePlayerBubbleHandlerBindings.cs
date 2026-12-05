using System;
using System.Reflection;
using Zjcs.Official.PlayerBubbles;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativePlayerBubbles
{
    public sealed class NativePlayerBubbleRobotState : IPlayerBubbleRobotState
    {
        readonly EventInfo changed;
        public object Original { get; }
        public NativePlayerBubbleRobotState(NativeMap14SharedAssemblies shared,object original)
        {
            if(shared==null)throw new ArgumentNullException(nameof(shared));
            if(original==null||!shared.CommonType("CharacterComponent").IsInstanceOfType(original))
                throw new ArgumentException("Bind the original shared character component.",nameof(original));
            Original=original;changed=original.GetType().GetEvent("OnPlayerRobotStateUpdate")
                ??throw new MissingMemberException(original.GetType().FullName,"OnPlayerRobotStateUpdate");
        }
        public bool IsRobot=>(bool)NativeMap14SharedPrefabs.Get(Original,"IsRobot");
        public event Action<bool> OnPlayerRobotStateUpdate
        { add=>changed.AddEventHandler(Original,value);remove=>changed.RemoveEventHandler(Original,value); }
    }

    public sealed class NativePlayerBubbleHandlerSession : IPlayerBubbleHandlerSession
    {
        readonly NativeMap14SharedAssemblies shared;
        readonly Type manager;
        public NativePlayerBubbleHandlerSession(NativeMap14SharedAssemblies shared)
        {
            this.shared=shared??throw new ArgumentNullException(nameof(shared));manager=shared.Shared.GetType("MeManager",true);
        }
        object Instance=>manager.GetProperty("Instance").GetValue(null);
        public bool HasMeManager=>Instance!=null;
        public bool IsGamePlayback=>(bool)NativeMap14SharedPrefabs.Get(NativeMap14SharedPrefabs.Get(Instance,"GameData"),"IsGamePlayback");
        public IPlayerBubblePlayerContext MainPlayer
        {
            get { var original=manager.GetProperty("MainPlayer").GetValue(null);return original==null?null:new Player(shared,original); }
        }
        sealed class Player : IPlayerBubblePlayerContext
        {
            readonly NativeMap14SharedAssemblies shared;readonly object original;
            public Player(NativeMap14SharedAssemblies shared,object original){this.shared=shared;this.original=original;}
            public long Id=>(long)NativeMap14SharedPrefabs.Get(original,"Id");
            public bool ContainChannel(ChatChannelType type,long id)=>(bool)original.GetType().GetMethod("ContainChannel").Invoke(original,new[]{Enum.ToObject(shared.CommonType("ChatChannelType"),(int)type),(object)id});
        }
    }

    public sealed class NativePlayerBubbleStatusRules : IPlayerBubbleStatusRules
    {
        readonly NativeMap14SharedAssemblies shared;
        public NativePlayerBubbleStatusRules(NativeMap14SharedAssemblies shared){this.shared=shared??throw new ArgumentNullException(nameof(shared));}
        object Get(string parserName,string enumName,int key)
        {
            var parsers=shared.Shared.GetType("Parsers",true).GetField("Instance").GetValue(null);
            var parser=parsers.GetType().GetProperty(parserName).GetValue(parsers)
                ??throw new InvalidOperationException("Load the original bubble parser before enabling handlers: "+parserName);
            var enumType=shared.CommonType(enumName);
            return parser.GetType().GetMethod("Get",new[]{enumType}).Invoke(parser,new[]{Enum.ToObject(enumType,key)});
        }
        public IPlayerBubbleBehaviourRule Behaviour(PlayerBehaviourStatus status)=>new BehaviourRule(Get("PlayerBehaviourStatusInfoParser","PlayerBehaviourStatus",(int)status));
        public IPlayerBubbleChatChannelRule ChatChannel(ChatChannelType type)=>new ChatRule(Get("ChatChannelInfoParser","ChatChannelType",(int)type));
        sealed class BehaviourRule : IPlayerBubbleBehaviourRule
        {
            readonly object original;public BehaviourRule(object original){this.original=original;}
            public bool Trigger=>(bool)NativeMap14SharedPrefabs.Get(original,"Trigger");
        }
        sealed class ChatRule : IPlayerBubbleChatChannelRule
        {
            readonly object original;public ChatRule(object original){this.original=original;}
            public bool ShowBubble=>(bool)NativeMap14SharedPrefabs.Get(original,"ShowBubble");
        }
    }
}
