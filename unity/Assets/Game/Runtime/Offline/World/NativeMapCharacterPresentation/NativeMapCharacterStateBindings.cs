using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Linq.Expressions;
using System.Reflection;
using Zjcs.Official.EntityTransformViews;
using Zjcs.Official.EntityViews;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;

namespace Zjcs.Offline.World.NativeMapCharacterPresentation
{
    // Project the existing Console character and forward its own rules/events.
    // The caller supplies the same entity lookup and actor-info projection used
    // by its native player UI; this class never creates a parallel character.
    public sealed class NativeMapCharacterStateBindings
    {
        private readonly NativeMap14SharedAssemblies shared;
        private readonly Func<object, NativeMap14SharedViewEntity> entityLookup;
        private readonly Func<object, IProfessionInfoTarget> target;
        public NativeMapCharacterStateBindings(NativeMap14SharedAssemblies shared,
            Func<object, NativeMap14SharedViewEntity> entityLookup,
            Func<object, IProfessionInfoTarget> target)
        {
            this.shared = shared ?? throw new ArgumentNullException(nameof(shared));
            this.entityLookup = entityLookup ?? throw new ArgumentNullException(nameof(entityLookup));
            this.target = target ?? throw new ArgumentNullException(nameof(target));
        }
        public void Bind(NativeMap14SharedViewEntity view)
        {
            if (view == null) throw new ArgumentNullException(nameof(view));
            var native = view.Original.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(view.Original, new[] { shared.CommonType("WorldMapCharacterComponent") });
            if (native == null) return;
            var previous = view.GetComponent<IMapCharacter>();
            if (previous != null)
            {
                if (!(previous is Character existing) || !ReferenceEquals(existing.Original, native)
                    || !ReferenceEquals(existing.Bindings, this))
                    throw new InvalidOperationException("Original world character binding identity differs.");
                return;
            }
            view.BindAdditionalComponent<IMapCharacter>(new Character(this, view, native));
        }
        private static object Get(object owner, string name) => NativeMap14SharedPrefabs.Get(owner, name);

        private sealed class Character : IMapCharacter, IMapCharacterIdentity, IMapCharacterContainer, IDisposable
        {
            public NativeMapCharacterStateBindings Bindings { get; }
            public object Original { get; }
            private readonly NativeMap14SharedViewEntity view;
            private readonly Grid grid;
            private readonly StatusEvent updates;
            private readonly object identity;
            private object nativeMembers;
            public Character(NativeMapCharacterStateBindings bindings, NativeMap14SharedViewEntity view, object original)
            {
                Bindings = bindings; this.view = view; Original = original;
                identity = Get(original, "Character");
                if (view.Grid == null || !ReferenceEquals(view.Grid.Original, Get(original, "GridTransform")))
                    throw new InvalidOperationException("Original character grid identity differs.");
                grid = new Grid(view.Grid);
                updates = new StatusEvent(original);
                nativeMembers = Activator.CreateInstance(typeof(List<>).MakeGenericType(bindings.shared.CommonType("IMapCharacter")));
            }
            public object ComponentInfo => Get(Original, "_Info");
            public ECViewEntityData Entity => view;
            IMapCharacterIdentity IMapCharacter.Character => this;
            public long PlayerId => (long)Get(identity, "PlayerId");
            public IProfessionInfoTarget TargetData => Bindings.target(Get(identity, "TargetData"));
            public IMapCharacterGrid GridTransform => grid;
            public IMapCharacterContainer Container => Get(Original, "Container") == null ? null : this;
            public int ClassId => (int)Get(Get(Original, "Container"), "ClassId");
            public int GridToRegion(int mapClassId, Pos2d position)
            {
                var root = Get(Get(Original, "Container"), "RootEntity");
                var area = root.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                    .Invoke(root, new[] { Bindings.shared.CommonType("AreaAgentComponent") });
                var pos = Activator.CreateInstance(Bindings.shared.CommonType("Pos2d"), position.X, position.Y);
                return (int)area.GetType().GetMethod("GridToRegion").Invoke(area, new[] { (object)mapClassId, pos });
            }
            public PlayerStatus PlayerStatus => (PlayerStatus)Convert.ToInt32(Get(Original, "PlayerStatus"));
            public PlayerStatus GetMeTeamStatus() => (PlayerStatus)Convert.ToInt32(
                Original.GetType().GetMethod("GetMeTeamStatus").Invoke(Original, null));
            public bool TryGetTeamAllMembers(ref List<IMapCharacter> members)
            {
                var args = new[] { nativeMembers };
                bool result = (bool)Original.GetType().GetMethod("TryGetTeamAllMembers").Invoke(Original, args);
                nativeMembers = args[0];
                members.Clear();
                foreach (object member in (IEnumerable)nativeMembers)
                {
                    var entity = Bindings.entityLookup(Get(member, "Entity"))
                        ?? throw new InvalidOperationException("Original team character entity is unbound.");
                    Bindings.Bind(entity);
                    var projected = entity.GetComponent<IMapCharacter>();
                    if (!(projected is Character character) || !ReferenceEquals(character.Original, member))
                        throw new InvalidOperationException("Original team member identity differs.");
                    members.Add(projected);
                }
                return result;
            }
            public event Action<PlayerStatus, PlayerStatus> OnPlayerStatusUpdate
            { add => updates.Add(value); remove => updates.Remove(value); }
            public void Dispose() { updates.Dispose(); grid.Dispose(); }
        }

        private sealed class Grid : IMapCharacterGrid, IDisposable
        {
            private readonly ECGridTransformData original;
            private readonly List<Receiver> receivers = new List<Receiver>();
            public Grid(ECGridTransformData original) { this.original = original; }
            public Pos2d Pos => original.Pos;
            private sealed class Receiver : IGridTransformPosUpdatedEventReceiver
            {
                public Grid Owner;
                public Action<IMapCharacterGrid, Pos2d> Callback;
                public void GridTransform_OnPosUpdated(ECGridTransformData transform, Pos2d previous)
                {
                    if (!ReferenceEquals(transform, Owner.original)) throw new InvalidOperationException("Original grid event identity differs.");
                    Callback(Owner, previous);
                }
            }
            public event Action<IMapCharacterGrid, Pos2d> PosUpdatedEvent
            {
                add
                {
                    if (value == null) return;
                    var receiver = new Receiver { Owner = this, Callback = value };
                    original.AddPosUpdatedReceiver(receiver); receivers.Add(receiver);
                }
                remove
                {
                    for (int i = receivers.Count - 1; i >= 0; i--)
                        if (Equals(receivers[i].Callback, value))
                        { original.RemovePosUpdatedReceiver(receivers[i]); receivers.RemoveAt(i); return; }
                }
            }
            public void Dispose()
            { foreach (var receiver in receivers) original.RemovePosUpdatedReceiver(receiver); receivers.Clear(); }
        }

        private sealed class StatusEvent : IDisposable
        {
            private readonly object owner;
            private readonly EventInfo source;
            private readonly List<KeyValuePair<Action<PlayerStatus, PlayerStatus>, Delegate>> registrations =
                new List<KeyValuePair<Action<PlayerStatus, PlayerStatus>, Delegate>>();
            public StatusEvent(object owner)
            {
                this.owner = owner;
                source = owner.GetType().GetEvent("OnPlayerStatusUpdate")
                    ?? throw new MissingMemberException(owner.GetType().FullName, "OnPlayerStatusUpdate");
            }
            public void Add(Action<PlayerStatus, PlayerStatus> callback)
            {
                if (callback == null) return;
                var parameters = source.EventHandlerType.GetMethod("Invoke").GetParameters()
                    .Select(p => Expression.Parameter(p.ParameterType, p.Name)).ToArray();
                var body = Expression.Invoke(Expression.Constant(callback),
                    parameters.Select(p => Expression.Convert(p, typeof(PlayerStatus))));
                var native = Expression.Lambda(source.EventHandlerType, body, parameters).Compile();
                source.AddEventHandler(owner, native);
                registrations.Add(new KeyValuePair<Action<PlayerStatus, PlayerStatus>, Delegate>(callback, native));
            }
            public void Remove(Action<PlayerStatus, PlayerStatus> callback)
            {
                for (int i = registrations.Count - 1; i >= 0; i--)
                    if (Equals(registrations[i].Key, callback))
                    { source.RemoveEventHandler(owner, registrations[i].Value); registrations.RemoveAt(i); return; }
            }
            public void Dispose()
            { foreach (var pair in registrations) source.RemoveEventHandler(owner, pair.Value); registrations.Clear(); }
        }
    }
}
