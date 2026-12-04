using System;
using Zjcs.Official.EntityMapViews;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativeMap14SharedViews
{
    public static class NativeMap14NpcComponentBindings
    {
        public static void Bind(NativeMap14SharedAssemblies shared, NativeMap14SharedViewEntity view)
        {
            if (shared == null || view == null) throw new ArgumentNullException();
            Bind<WorldNpcComponentData>(shared, view, "WorldNpcComponent", value => new Npc(value));
            Bind<EntityLockComponentData>(shared, view, "EntityLockComponent", value => new Lock(value));
            Bind<EntityExtraDataComponentData>(shared, view, "EntityExtraDataComponent", value => new Extra(value));
        }
        private static void Bind<T>(NativeMap14SharedAssemblies shared, NativeMap14SharedViewEntity view,
            string name, Func<object, T> create) where T : class, IEntityMapClientData
        {
            var original = view.Original.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(view.Original, new object[] { shared.CommonType(name) });
            if (original == null) return;
            var previous = view.GetComponent<T>();
            if (previous != null)
            {
                if (!ReferenceEquals(previous.Original, original)) throw new InvalidOperationException("Original NPC component identity differs.");
                return;
            }
            view.BindAdditionalComponent<T>(create(original));
        }
        private sealed class Npc : WorldNpcComponentData
        {
            public override object Original { get; }
            public override object ComponentInfo => NativeMap14SharedPrefabs.Get(Original, "_Info");
            public Npc(object value) { Original = value; }
        }
        private sealed class Lock : EntityLockComponentData
        {
            public override object Original { get; }
            public override object ComponentInfo => NativeMap14SharedPrefabs.Get(Original, "_Info");
            public Lock(object value) { Original = value; }
        }
        private sealed class Extra : EntityExtraDataComponentData
        {
            public override object Original { get; }
            public override object ComponentInfo => NativeMap14SharedPrefabs.Get(Original, "_Info");
            public Extra(object value) { Original = value; }
        }
    }
}
