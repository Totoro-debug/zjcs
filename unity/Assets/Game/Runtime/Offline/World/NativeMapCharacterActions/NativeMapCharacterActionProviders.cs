using System;
using System.Collections;
using System.Linq.Expressions;
using System.Runtime.CompilerServices;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityViews;
using Zjcs.Official.MapCharacterActions;
using Zjcs.Official.StoryPlayables;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;

namespace Zjcs.Offline.World.NativeMapCharacterActions
{
    // Read and subscribe to the owning Console objects; never copy action state.
    public sealed class NativeMapCharacterActionProviders : IMapCharacterActionFacts
    {
        private readonly NativeMap14SharedAssemblies shared;
        private readonly ConditionalWeakTable<object, Provider> providers = new ConditionalWeakTable<object, Provider>();
        public NativeMapCharacterActionProviders(NativeMap14SharedAssemblies shared)
        { this.shared = shared ?? throw new ArgumentNullException(nameof(shared)); }
        private static object Get(object owner, string name) => NativeMap14SharedPrefabs.Get(owner, name);
        private object Component(object entity, string name) => entity.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
            .Invoke(entity, new object[] { shared.CommonType(name) });
        public IEnumerable ActionDatas(ActionAgentComponentData agent) => ((IDictionary)Get(agent.Original, "ActionDatas")).Values;
        public object RuntimeEntityId(object data) => Get(data, "EntityId");
        public object GetEntity(ECViewEntityData owner, object originalId)
        {
            var native = owner as NativeMap14SharedViewEntity ?? throw new InvalidOperationException("Original action owner is unbound.");
            var container = Get(native.Original, "Container");
            return container.GetType().GetMethod("GetEntity", new[] { shared.CommonType("EcEntityIdentifier") })
                .Invoke(container, new[] { originalId });
        }
        public object GetActionComponent(object entity) => Component(entity, "ActionComponent");
        public EcEntityIdentifier EntityId(object action)
        {
            var id = Get(Get(action, "Entity"), "Id");
            return new EcEntityIdentifier((long)Get(id, "ContainerId"), (int)Get(id, "EntityId"));
        }
        public int ClassId(object action) => (int)Get(Get(action, "Entity"), "ClassId");
        public IMapCharacterActionProvider GetProvider(object action) => Wrap(Component(Get(action, "Entity"), "IMapCharacterActionDataProvider"));
        private Provider Wrap(object original) => original == null ? null : providers.GetValue(original, value => new Provider(this, value));

        private sealed class Provider : IMapCharacterActionProvider
        {
            private readonly NativeMapCharacterActionProviders owner;
            public object Original { get; }
            public Provider(NativeMapCharacterActionProviders owner, object original) { this.owner = owner; Original = original; }
            public IDisposable Subscribe(Action<IMapCharacterActionProvider> callback)
            {
                var source = Get(Original, "OnMapCharacterActionDataUpdated");
                var method = source.GetType().GetMethod("Subscribe");
                var contract = method.GetParameters()[0].ParameterType;
                var parameter = Expression.Parameter(contract.GetMethod("Invoke").GetParameters()[0].ParameterType, "provider");
                var forward = GetType().GetMethod(nameof(Forward));
                var body = Expression.Call(Expression.Constant(this), forward, Expression.Constant(callback), Expression.Convert(parameter, typeof(object)));
                var native = Expression.Lambda(contract, body, parameter).Compile();
                return (IDisposable)method.Invoke(source, new object[] { native });
            }
            public void Forward(Action<IMapCharacterActionProvider> callback, object original) => callback(owner.Wrap(original));
        }
    }
}
