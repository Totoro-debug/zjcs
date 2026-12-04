using System;
using System.Collections;
using System.Collections.Generic;
using GConfig;
using Zjcs.Official.EntityViews;
using Zjcs.Official.MapCharacterEquipment;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;

namespace Zjcs.Offline.World.NativeMapEquipmentPresentation
{
    public sealed class NativeMapEquipmentParsers : IMapEquipParsers
    {
        private readonly NativeMap14SharedAssemblies shared;
        private readonly object types, equips;
        public NativeMapEquipmentParsers(NativeMap14SharedAssemblies shared, ConfigManager manager)
        {
            this.shared = shared ?? throw new ArgumentNullException(nameof(shared));
            if (!manager) throw new ArgumentNullException(nameof(manager));
            types = manager.GetParser(shared.CommonType("EquipTypeInfoParser"))
                ?? throw new InvalidOperationException("Original equipment type parser is unbound.");
            equips = manager.GetParser(shared.CommonType("EquipInfoParser"))
                ?? throw new InvalidOperationException("Original equipment parser is unbound.");
        }
        private static object Get(object owner, string name) => NativeMap14SharedPrefabs.Get(owner, name);
        public int GetProfession(ECViewEntityData entity)
        {
            if (!(entity is NativeMap14SharedViewEntity view))
                throw new ArgumentException("An original shared entity projection is required.", nameof(entity));
            var character = view.Original.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(view.Original, new[] { shared.CommonType("CharacterComponent") });
            return Convert.ToInt32(Get(character, "Profession"));
        }
        public int CanEquip(int profession, int itemType, EquipPos position)
        {
            var parameters = new[] { shared.CommonType("Profession"), shared.CommonType("ItemType"), shared.CommonType("EquipPos") };
            return (int)types.GetType().GetMethod("CanEquip", parameters).Invoke(types, new[] {
                Enum.ToObject(parameters[0], profession), Enum.ToObject(parameters[1], itemType),
                Enum.ToObject(parameters[2], (int)position) });
        }
        public MapEquipInfo GetEquipInfo(int itemId)
        {
            var original = equips.GetType().GetMethod("Get", new[] { typeof(int) }).Invoke(equips, new object[] { itemId });
            return original == null ? null : new Info(original);
        }
        private sealed class Info : MapEquipInfo
        {
            private readonly object original;
            public Info(object original) { this.original = original; }
            public override int ClassId => (int)Get(original, "ClassId");
            public override IReadOnlyList<PlayerViewPart> ViewParts => new Parts((IList)Get(original, "ViewParts"));
        }
        private sealed class Parts : IReadOnlyList<PlayerViewPart>
        {
            private readonly IList original;
            public Parts(IList original) { this.original = original; }
            public int Count => original.Count;
            public PlayerViewPart this[int index] => (PlayerViewPart)Convert.ToInt32(original[index]);
            public IEnumerator<PlayerViewPart> GetEnumerator()
            { for (int i = 0; i < Count; i++) yield return this[i]; }
            IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
        }
    }
}
