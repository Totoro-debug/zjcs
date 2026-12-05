using System;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.CompilerServices;
using Zjcs.Official.ChatTips;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.PlayerBubbles;
using Zjcs.Offline.World.NativeChatTips;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativePlayerBubbles
{
    // Borrows MeManager.MainPlayer. This forwards the original receive callback;
    // it does not open a channel, add messages or implement an online service.
    public sealed class NativePlayerBubbleChatSession : IPlayerBubbleChatSession,IDisposable
    {
        readonly NativeMap14SharedAssemblies shared;
        readonly PropertyInfo mainPlayer;
        readonly Dictionary<object,Player> players=new Dictionary<object,Player>();
        bool disposed;
        public NativePlayerBubbleChatSession(NativeMap14SharedAssemblies shared)
        {
            this.shared=shared??throw new ArgumentNullException(nameof(shared));
            mainPlayer=shared.Shared.GetType("MeManager",true).GetProperty("MainPlayer");
        }
        public IPlayerBubbleChatPlayer MainPlayer
        {
            get
            {
                if(disposed)throw new ObjectDisposedException(nameof(NativePlayerBubbleChatSession));
                var original=mainPlayer.GetValue(null);if(original==null)return null;
                if(!players.TryGetValue(original,out var player))players.Add(original,player=new Player(shared,original));
                return player;
            }
        }
        public int SubscriptionCount
        {get{int count=0;foreach(var player in players.Values)count+=player.Count;return count;}}
        public void Dispose()
        {if(disposed)return;disposed=true;foreach(var player in players.Values)player.Dispose();players.Clear();}

        sealed class Player:IPlayerBubbleChatPlayer,IDisposable
        {
            readonly NativeMap14SharedAssemblies shared;
            readonly object original;
            readonly FieldInfo receive;
            readonly List<KeyValuePair<Action<IChatInfo>,Delegate>> callbacks=new List<KeyValuePair<Action<IChatInfo>,Delegate>>();
            readonly ConditionalWeakTable<object,NativeChatInfo> messages=new ConditionalWeakTable<object,NativeChatInfo>();
            public int Count=>callbacks.Count;
            public Player(NativeMap14SharedAssemblies shared,object original)
            {
                if(!shared.CommonType("Player").IsInstanceOfType(original))throw new ArgumentException("Bind the original shared main player.");
                this.shared=shared;this.original=original;
                receive=original.GetType().GetField("OnReceiveChatMsg")??throw new MissingMemberException("Player.OnReceiveChatMsg");
            }
            public event Action<IChatInfo> OnReceiveChatMsg
            {
                add
                {
                    if(value==null)return;
                    var actionType=typeof(Action<>).MakeGenericType(shared.CommonType("ChatInfo"));
                    // Bind the source Action<T> to a receiver retaining this exact
                    // listener, so the original callback owns exception dispatch.
                    var bridge=new Receiver(this,value);
                    var receiver=typeof(Receiver).GetMethod(nameof(Receiver.Forward)).MakeGenericMethod(shared.CommonType("ChatInfo"));
                    var callback=Delegate.CreateDelegate(actionType,bridge,receiver);
                    var source=receive.GetValue(original);
                    receive.SetValue(original,receive.FieldType.GetMethod("op_Addition").Invoke(null,new[]{source,(object)callback}));
                    callbacks.Add(new KeyValuePair<Action<IChatInfo>,Delegate>(value,callback));
                }
                remove
                {
                    // Original GAction subtraction removes the first match.
                    for(int i=0;i<callbacks.Count;i++)if(Equals(callbacks[i].Key,value))
                    {Remove(callbacks[i].Value);callbacks.RemoveAt(i);return;}
                }
            }
            void Remove(Delegate callback)
            {receive.SetValue(original,receive.FieldType.GetMethod("op_Subtraction").Invoke(null,new[]{receive.GetValue(original),(object)callback}));}
            sealed class Receiver
            {
                readonly Player owner;readonly Action<IChatInfo> callback;
                public Receiver(Player owner,Action<IChatInfo> callback){this.owner=owner;this.callback=callback;}
                public void Forward<T>(T raw)
                {
                    object original=raw;
                    var message=owner.messages.GetValue(original,key=>new NativeChatInfo(owner.shared,key));
                    callback(message);
                }
            }
            public void Dispose(){foreach(var pair in callbacks)Remove(pair.Value);callbacks.Clear();}
        }
    }

    public sealed class NativePlayerBubbleMapCharacters:IPlayerBubbleMapCharacters
    {
        readonly Func<IMyMapController> current;
        public NativePlayerBubbleMapCharacters(Func<IMyMapController> current)
        {this.current=current??throw new ArgumentNullException(nameof(current));}
        public IMyMapController MyMeUiCharacter=>current();
    }
}
