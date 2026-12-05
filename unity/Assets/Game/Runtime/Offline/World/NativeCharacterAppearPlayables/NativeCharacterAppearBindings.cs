using System;
using Zjcs.Official.CharacterAppearPlayables;
using Zjcs.Official.World.Map13EntityFadeHandlers;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;

namespace Zjcs.Offline.World.NativeCharacterAppearPlayables
{
    // Borrows the same source character, main player and scene loading state.
    public sealed class NativeCharacterAppearBindings:ICharacterAppearScene
    {
        readonly NativeMap14SharedAssemblies shared;
        readonly Func<Map13LoadingPanelState> loadingPanel;
        public NativeCharacterAppearBindings(NativeMap14SharedAssemblies shared,Func<Map13LoadingPanelState> loadingPanel)
        {
            this.shared=shared??throw new ArgumentNullException(nameof(shared));
            this.loadingPanel=loadingPanel??throw new ArgumentNullException(nameof(loadingPanel));
        }
        public long MainPlayerId
        {
            get
            {
                var player=shared.Shared.GetType("MeManager",true).GetProperty("MainPlayer").GetValue(null);
                return (long)NativeMap14SharedPrefabs.Get(player,"Id");
            }
        }
        public Map13LoadingPanelState LoadingPanel=>loadingPanel();
        public void Bind(NativeMap14SharedViewEntity view)
        {
            if(view==null)throw new ArgumentNullException(nameof(view));
            var original=view.Original.GetType().GetMethod("GetComponent",new[]{typeof(Type)}).Invoke(view.Original,new[]{shared.CommonType("MapCharacterBaseComponent")});
            if(original==null)return;
            var existing=view.GetComponent<ICharacterAppearState>();
            if(existing!=null)
            {
                if(!(existing is Character character)||!ReferenceEquals(character.Original,original)||!ReferenceEquals(character.Owner,this))
                    throw new InvalidOperationException("Original character appearance binding identity differs.");
                return;
            }
            view.BindAdditionalComponent<ICharacterAppearState>(new Character(this,original));
        }
        sealed class Character:ICharacterAppearState
        {
            public NativeCharacterAppearBindings Owner{get;}
            public object Original{get;}
            public Character(NativeCharacterAppearBindings owner,object original){Owner=owner;Original=original;}
            public long PlayerId=>(long)NativeMap14SharedPrefabs.Get(NativeMap14SharedPrefabs.Get(Original,"Character"),"PlayerId");
            public bool IsWorldCharacter=>Owner.shared.CommonType("WorldMapCharacterComponent").IsInstanceOfType(Original);
            public bool IsAppearPlayableBlocked()=>(bool)Original.GetType().GetMethod("IsAppearPlayableBlocked").Invoke(Original,null);
        }
    }
}
