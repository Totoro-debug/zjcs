using System;
using Zjcs.Official.EntityTipDotViews;
using Zjcs.Official.MapDisplays;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.World.EntityStoryOperations;
using Zjcs.Offline.World.NativeMap14ClientComponents;
using Zjcs.Offline.World.NativeMap14RootComponents;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativeMap14Visibility;
using Zjcs.Offline.World.NativeMap14WorldInput;

namespace Zjcs.Offline.World.NativeMapNpcPresentation
{
    // A single original map/player context supplies all NPC view projections.
    // No map tables, ownership rules or component state are reconstructed.
    public sealed class NativeMapNpcStateBindings
    {
        private readonly MainlineSharedWorld world;
        private readonly NativeMap14ClientComponentBindings client;
        private readonly NativeMap14WorldInputQueries input;
        private readonly NativeMap14RootComponentBindings root;
        public NativeEntityStoryContext StoryContext { get; }
        public Zjcs.Official.EntityClientComponents.IMapEntityMovementRuntime MovementRuntime { get; }
        public NativeMapNpcStateBindings(MainlineSharedWorld world, object player)
        {
            this.world = world ?? throw new ArgumentNullException(nameof(world));
            client = new NativeMap14ClientComponentBindings(world.Assemblies);
            input = new NativeMap14WorldInputQueries(world.Assemblies);
            root = new NativeMap14RootComponentBindings(world.Assemblies);
            StoryContext = new NativeEntityStoryContext(world, player);
            MovementRuntime = new NativeMap14MovementRuntime(world);
        }
        public void Bind(NativeMap14SharedViewEntity view)
        {
            client.Bind(view); root.Bind(view); input.Bind(view); NativeMap14NpcComponentBindings.Bind(world.Assemblies, view);
            NativeMap14VisibilityData.Bind(world.Assemblies, view); StoryContext.BindExtraData(view);
            var display = view.GetComponent<IMapDisplayEntityState>();
            if (display == null) view.BindAdditionalComponent<IMapDisplayEntityState>(new Display(view, StoryContext));
            else if (!(display is Display existing) || !ReferenceEquals(existing.Context, StoryContext))
                throw new InvalidOperationException("Original NPC map-display context differs.");
            var source = Component(view, "EntitySourceComponent");
            if (source == null) return;
            var tip = view.GetComponent<ECEntityTipDotSourceData>();
            if (tip == null) view.BindAdditionalComponent<ECEntityTipDotSourceData>(new TipSource(view, source));
            else if (!(tip is TipSource previous) || !ReferenceEquals(previous.Original, source))
                throw new InvalidOperationException("Original NPC tip-dot source identity differs.");
        }
        private object Component(NativeMap14SharedViewEntity view, string name) => view.Original.GetType()
            .GetMethod("GetComponent", new[] { typeof(Type) }).Invoke(view.Original, new[] { world.Assemblies.CommonType(name) });
        private sealed class Display : IMapDisplayEntityState
        {
            private readonly NativeMap14SharedViewEntity view;
            public NativeEntityStoryContext Context { get; }
            public Display(NativeMap14SharedViewEntity view, NativeEntityStoryContext context) { this.view = view; Context = context; }
            public bool Removing => (bool)NativeMap14SharedPrefabs.Get(view.Original, "Removing");
            public Pos2d GridPosition => view.Grid.Pos;
            public string EntityTag => Context.GetEntityTag(view);
        }
        private sealed class TipSource : ECEntityTipDotSourceData
        {
            public object Original { get; }
            public override Zjcs.Official.EntityViews.ECViewEntityData Entity { get; }
            public TipSource(NativeMap14SharedViewEntity view, object original) { Entity = view; Original = original; }
            public override EntityOwnershipData Ownership
            {
                get
                {
                    var data = NativeMap14SharedPrefabs.Get(Original, "Ownership");
                    return data == null ? null : new EntityOwnershipData {
                        Type = (EntityOwnershipType)Convert.ToInt32(NativeMap14SharedPrefabs.Get(data, "Type")),
                        OwnerId = (long)NativeMap14SharedPrefabs.Get(data, "OwnerId") };
                }
            }
        }
    }
}
