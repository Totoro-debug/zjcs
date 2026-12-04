using System;
using Zjcs.Official.MapUniformFloat;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;

namespace Zjcs.Offline.World.NativeMapUniformFloat
{
    public sealed class NativeMapUniformFloatBindings
    {
        private readonly NativeMap14SharedAssemblies shared;
        public NativeMapUniformFloatBindings(NativeMap14SharedAssemblies shared)
        { this.shared=shared??throw new ArgumentNullException(nameof(shared)); }
        public void Bind(NativeMap14SharedViewEntity view)
        {
            if(view==null)throw new ArgumentNullException(nameof(view));
            var original=view.Original.GetType().GetMethod("GetComponent",new[]{typeof(Type)})
                .Invoke(view.Original,new[]{shared.CommonType("CharacterComponent")});
            if(original==null)return;
            var previous=view.GetComponent<UniformFloatCharacterData>();
            if(previous!=null)
            {
                if(!(previous is Character character)||!ReferenceEquals(character.Original,original))
                    throw new InvalidOperationException("Original float character identity differs.");
                return;
            }
            view.BindAdditionalComponent<UniformFloatCharacterData>(new Character(original));
        }
        private static object Get(object owner,string name)=>NativeMap14SharedPrefabs.Get(owner,name);
        private sealed class Character:UniformFloatCharacterData
        {
            public object Original{get;}
            public Character(object original){Original=original;}
            public override object ComponentInfo=>Get(Original,"_Info");
            public override long PlayerId=>(long)Get(Original,"PlayerId");
            public override IUniformFloatEntity Entity
            { get { var entity=Get(Original,"Entity");return entity==null?null:new Entity(entity); } }
        }
        private sealed class Entity:IUniformFloatEntity
        {
            private readonly object original;
            public Entity(object original){this.original=original;}
            public bool Ended=>(bool)Get(original,"Ended");
        }
    }
}
