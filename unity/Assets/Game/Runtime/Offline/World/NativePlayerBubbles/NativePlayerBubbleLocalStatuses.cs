using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.PlayerBubbles;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativePlayerBubbles
{
    // The local host schedules initial requests; subsequent updates come from
    // the unchanged Player upsert/remove events and consume its live dictionary.
    public sealed class NativePlayerBubbleLocalStatuses : IPlayerBubbleLiteStatusInfoManager,IDisposable
    {
        readonly NativeMap14SharedAssemblies shared;
        readonly Func<long,object> playerById;
        readonly Action<Action> initialRequest;
        readonly HashSet<Subscription> subscriptions=new HashSet<Subscription>();
        bool disposed;
        public int SubscriptionCount=>subscriptions.Count;
        public NativePlayerBubbleLocalStatuses(NativeMap14SharedAssemblies shared,Func<long,object> playerById,Action<Action> initialRequest)
        {
            this.shared=shared??throw new ArgumentNullException(nameof(shared));
            this.playerById=playerById??throw new ArgumentNullException(nameof(playerById));
            this.initialRequest=initialRequest??throw new ArgumentNullException(nameof(initialRequest));
        }
        public IDisposable Subscribe(long playerId,Action<IPlayerBubbleLiteStatusInfo> callback,bool immediatelyCall=true)
        {
            if(disposed)throw new ObjectDisposedException(nameof(NativePlayerBubbleLocalStatuses));
            if(playerId<=0||callback==null)throw new ArgumentException("Bind a valid original local player status subscription.");
            var player=playerById(playerId);
            if(player==null||!shared.CommonType("Player").IsInstanceOfType(player)||(long)NativeMap14SharedPrefabs.Get(player,"Id")!=playerId)
                throw new ArgumentException("The local status registry must return the original requested player.");
            var subscription=new Subscription(this,player,callback);subscriptions.Add(subscription);
            if(immediatelyCall)initialRequest(subscription.Publish);
            return subscription;
        }
        public void Dispose()
        {if(disposed)return;disposed=true;foreach(var subscription in new List<Subscription>(subscriptions))subscription.Dispose();}

        sealed class Info : IPlayerBubbleLiteStatusInfo
        {
            readonly NativeMap14SharedAssemblies shared;
            public object OriginalPlayer {get;}
            public Dictionary<PlayerBehaviourStatus,IPlayerBubbleBehaviourData> BehaviourStatusDict {get;}
            public Info(NativeMap14SharedAssemblies shared,object player)
            {
                this.shared=shared;OriginalPlayer=player;
                var source=NativeMap14SharedPrefabs.Get(OriginalPlayer,"BehaviourStatusDict") as IDictionary;
                if(source==null)return;
                BehaviourStatusDict=new Dictionary<PlayerBehaviourStatus,IPlayerBubbleBehaviourData>();
                foreach(DictionaryEntry entry in source)BehaviourStatusDict.Add((PlayerBehaviourStatus)Convert.ToInt32(entry.Key),NativePlayerBubbleBehaviourData.Create(shared,entry.Value));
            }
        }
        sealed class Subscription : IDisposable
        {
            readonly NativePlayerBubbleLocalStatuses owner;readonly object player;
            readonly EventInfo upsert,remove;readonly Delegate upsertReceiver,removeReceiver;
            Action<IPlayerBubbleLiteStatusInfo> callback;
            public Subscription(NativePlayerBubbleLocalStatuses owner,object player,Action<IPlayerBubbleLiteStatusInfo> callback)
            {
                this.owner=owner;this.player=player;this.callback=callback;
                upsert=player.GetType().GetEvent("OnBehaviourStatusUpsert")??throw new MissingMemberException("OnBehaviourStatusUpsert");
                remove=player.GetType().GetEvent("OnBehaviourStatusRemove")??throw new MissingMemberException("OnBehaviourStatusRemove");
                upsertReceiver=Receiver(upsert);removeReceiver=Receiver(remove);
                upsert.AddEventHandler(player,upsertReceiver);remove.AddEventHandler(player,removeReceiver);
            }
            Delegate Receiver(EventInfo source)
            {
                var parameter=source.EventHandlerType.GetMethod("Invoke").GetParameters()[0].ParameterType;
                var method=GetType().GetMethod(nameof(Changed),BindingFlags.Instance|BindingFlags.NonPublic).MakeGenericMethod(parameter);
                return Delegate.CreateDelegate(source.EventHandlerType,this,method);
            }
            void Changed<T>(T value)=>Publish();
            public void Publish()
            {if(callback==null)return;try{callback(new Info(owner.shared,player));}catch(Exception error){Debug.LogException(error);}}
            public void Dispose()
            {
                if(callback==null)return;callback=null;
                upsert.RemoveEventHandler(player,upsertReceiver);remove.RemoveEventHandler(player,removeReceiver);owner.subscriptions.Remove(this);
            }
        }
    }
}
