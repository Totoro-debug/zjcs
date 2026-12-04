using System;
using System.Collections.Generic;
using Zjcs.Official.MapCharacterEquipment;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;

namespace Zjcs.Offline.World.NativeMapEquipmentPresentation
{
    // Read the owning original component; do not build another equipment state.
    public sealed class NativeMapEquipmentStateBindings
    {
        private readonly NativeMap14SharedAssemblies shared;
        public NativeMapEquipmentStateBindings(NativeMap14SharedAssemblies shared)
        { this.shared = shared ?? throw new ArgumentNullException(nameof(shared)); }

        public void Bind(NativeMap14SharedViewEntity view)
        {
            if (view == null) throw new ArgumentNullException(nameof(view));
            var original = view.Original.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(view.Original, new[] { shared.CommonType("EquipAgentComponent") });
            if (original == null) return;
            var previous = view.GetComponent<MapEquipAgentData>();
            if (previous != null)
            {
                if (!(previous is State state) || !ReferenceEquals(state.Original, original))
                    throw new InvalidOperationException("Original map equipment component identity differs.");
                return;
            }
            view.BindAdditionalComponent<MapEquipAgentData>(new State(shared, original));
        }

        private static object Get(object owner, string name) => NativeMap14SharedPrefabs.Get(owner, name);
        private sealed class State : MapEquipAgentData
        {
            public object Original { get; }
            private readonly Type positionType;
            private readonly Dictionary<EquipPos, Item> items = new Dictionary<EquipPos, Item>();
            public State(NativeMap14SharedAssemblies shared, object original)
            { Original = original; positionType = shared.CommonType("EquipPos"); }
            public override object ComponentInfo => Get(Original, "_Info");
            public override object Equips => Get(Original, "Equips");
            public override MapEquipItem GetEquipItem(EquipPos position)
            {
                var original = Original.GetType().GetMethod("GetEquipItem", new[] { positionType })
                    .Invoke(Original, new[] { Enum.ToObject(positionType, (int)position) });
                if (original == null) { items.Remove(position); return null; }
                if (items.TryGetValue(position, out var previous) && ReferenceEquals(previous.Original, original))
                    return previous;
                var item = new Item(original); items[position] = item; return item;
            }
        }
        private sealed class Item : MapEquipItem
        {
            public object Original { get; }
            private object previousInfo;
            private ItemInfo info;
            public Item(object original) { Original = original; }
            public override ulong ItemIndex => (ulong)Get(Original, "ItemIndex");
            public override int Id => (int)Get(Original, "Id");
            public override MapEquipItemInfo Info
            {
                get
                {
                    var original = Get(Original, "Info");
                    if (original == null) return null;
                    if (!ReferenceEquals(original, previousInfo))
                    { previousInfo = original; info = new ItemInfo(original); }
                    return info;
                }
            }
        }
        private sealed class ItemInfo : MapEquipItemInfo
        {
            private readonly object original;
            public ItemInfo(object original) { this.original = original; }
            public override int ItemType => Convert.ToInt32(Get(original, "ItemType"));
            public override string Icon => (string)Get(original, "Icon");
        }
    }
}
