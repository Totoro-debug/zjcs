using System;
using System.Collections.Generic;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityRadar;
using Zjcs.Official.MapCharacterExtenders;
using Zjcs.Official.MapCharacterRegistry;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Offline.World.NativeMapCharacterRegistry
{
    // One original proxy supplies character registration, radar and extension
    // consumers. Controller adapters retain the actual view and entity identity.
    public sealed class NativeMapCharacterManagerBindings:IMapMyCharacterManagerProxy,IRadarCharacterManager,IMapCharacterExtendPlayer,IDisposable
    {
        readonly MapMyCharacterManagerProxy proxy;
        readonly IDisposable subscription;
        readonly Dictionary<IMyMapController,Controller> controllers=new Dictionary<IMyMapController,Controller>();
        GAction<IRadarCharacterController,IRadarCharacterController> radar=new GAction<IRadarCharacterController,IRadarCharacterController>();
        public NativeMapCharacterManagerBindings(MapMyCharacterManagerProxy proxy)
        {
            this.proxy=proxy??throw new ArgumentNullException(nameof(proxy));
            if(proxy.Context==null)throw new ArgumentException("Bind the owning map context before character services.",nameof(proxy));
            subscription=proxy.OnMeMapControllerUpdated.Subscribe((before,after)=>radar.SafeInvoke(Wrap(before),Wrap(after)));
        }
        public IMapCharacterContext Context=>proxy.Context;
        public bool MeMapControllerIniting=>proxy.MeMapControllerIniting;
        public int CharacterCount=>proxy.CharacterCount;
        public IMyMapController MyMeUiCharacter=>proxy.MyMeUiCharacter;
        IRadarCharacterController IRadarCharacterManager.MyMeUiCharacter=>Wrap(proxy.MyMeUiCharacter);
        event Action<IRadarCharacterController,IRadarCharacterController> IRadarCharacterManager.OnMeMapControllerUpdated
        {add=>radar+=value;remove=>radar-=value;}
        public void NotifyMeCharacterIniting(IMyMapController controller)=>proxy.NotifyMeCharacterIniting(controller);
        public void NotifyMeCharacterInited(IMyMapController controller)=>proxy.NotifyMeCharacterInited(controller);
        public void AddCharacter(long playerId,IMyMapController controller)=>proxy.AddCharacter(playerId,controller);
        public bool TryGetCharacter(long playerId,out IMyMapController controller)=>proxy.TryGetCharacter(playerId,out controller);
        public void RemoveCharacter(long playerId)=>proxy.RemoveCharacter(playerId);
        Controller Wrap(IMyMapController value)
        {
            if(value==null)return null;
            if(!controllers.TryGetValue(value,out var controller))controllers.Add(value,controller=new Controller(value));
            return controller;
        }
        sealed class Controller:IRadarCharacterController
        {
            readonly IMyMapController original;
            public Controller(IMyMapController original){this.original=original;}
            public MyEntity MyEntity=>original.MyEntity;
            public Pos2d GridPos=>original.GridPos;
        }
        public void Dispose(){subscription.Dispose();controllers.Clear();radar=new GAction<IRadarCharacterController,IRadarCharacterController>();}
    }
}
