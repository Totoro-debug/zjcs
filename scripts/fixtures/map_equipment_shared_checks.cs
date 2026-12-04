using System;
using System.Collections;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.MapCharacterEquipment;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Offline.World.NativeMapEquipmentPresentation;

public static class MapEquipmentSharedChecks
{
    static object Get(object owner, string name) => NativeMap14SharedPrefabs.Get(owner, name);
    static void Need(bool value, string message)
    { if (!value) throw new InvalidOperationException("Original shared equipment: " + message); }
    static IDictionary Rows(object parser)
    {
        for (Type type = parser.GetType(); type != null; type = type.BaseType)
        {
            var field = type.GetField("configs", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.DeclaredOnly);
            if (field != null) return (IDictionary)field.GetValue(parser);
        }
        throw new MissingFieldException("Original parser configs");
    }
    public static IEnumerator Verify(MainlineSharedWorld world)
    {
        var shared = world.Assemblies; var manager = world.Configuration.Manager;
        var oldLoader = manager.FileLoader; var oldTransform = manager.PathTransformFunc;
        var oldFactory = GConfig.FileLoader.sFileLoader;
        NativeMapEquipmentConfiguration.Load(shared, manager);
        Need(ReferenceEquals(oldLoader, manager.FileLoader) && ReferenceEquals(oldTransform, manager.PathTransformFunc)
            && ReferenceEquals(oldFactory, GConfig.FileLoader.sFileLoader), "restore the owning parser loader scope");
        var parser = new NativeMapEquipmentParsers(shared, manager);
        var types = manager.GetParser(shared.CommonType("EquipTypeInfoParser"));
        var equips = manager.GetParser(shared.CommonType("EquipInfoParser"));
        var typeRows = Rows(types); var equipRows = Rows(equips);
        Need(typeRows.Count > 0 && equipRows.Count > 0, "complete current tables are parsed");
        var nativeTypes = new[] { shared.CommonType("Profession"), shared.CommonType("ItemType"), shared.CommonType("EquipPos") };
        var nativeCanEquip = types.GetType().GetMethod("CanEquip", nativeTypes);
        int decisions = 0;
        foreach (DictionaryEntry entry in typeRows)
        {
            int itemType = Convert.ToInt32(entry.Key);
            var professions = ((IEnumerable)Get(entry.Value, "Professions")).Cast<object>().ToArray();
            foreach (var profession in professions.Concat(new[] { Enum.ToObject(nativeTypes[0], 0) }))
                foreach (EquipPos pos in Enum.GetValues(typeof(EquipPos)))
                {
                    int expected = (int)nativeCanEquip.Invoke(types, new[] { profession, entry.Key, Enum.ToObject(nativeTypes[2], (int)pos) });
                    Need(parser.CanEquip(Convert.ToInt32(profession), itemType, pos) == expected, "forward original CanEquip result");
                    decisions++;
                }
        }
        Need(parser.CanEquip(1, int.MaxValue, EquipPos.Weapon) == 1139, "unknown item type error code");
        foreach (DictionaryEntry entry in equipRows)
        {
            var projected = parser.GetEquipInfo((int)entry.Key);
            Need(projected.ClassId == (int)Get(entry.Value, "ClassId"), "original equipment class ID");
            Need(projected.ViewParts.Select(p => (int)p).SequenceEqual(((IEnumerable)Get(entry.Value, "ViewParts")).Cast<object>().Select(Convert.ToInt32)),
                "all original view parts and order");
        }
        var native = world.ClientCharacter;
        var component = native.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
            .Invoke(native, new[] { shared.CommonType("EquipAgentComponent") });
        Need(component != null, "real map player contains the original equip component");
        var originalEquips = Get(component, "Equips");
        using var view = new NativeMap14SharedViewEntity(shared, native);
        var bindings = new NativeMapEquipmentStateBindings(shared); bindings.Bind(view);
        var data = view.GetComponent<MapEquipAgentData>(); bindings.Bind(view);
        Need(ReferenceEquals(data, view.GetComponent<MapEquipAgentData>()) && ReferenceEquals(data.Equips, originalEquips),
            "same original component and live dictionary, including repeated binding");
        Need(ReferenceEquals(data.ComponentInfo, Get(component, "_Info")), "original component info identity");
        var character = native.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
            .Invoke(native, new[] { shared.CommonType("CharacterComponent") });
        Need(parser.GetProfession(view) == Convert.ToInt32(Get(character, "Profession")), "owning original character profession");
        try
        {
            component.GetType().GetMethod("Init").Invoke(component, new[] { null, Enum.ToObject(shared.CommonType("Rank"), 0) });
            var item = Activator.CreateInstance(shared.CommonType("PlayerItemDataWrap"));
            int itemId = equipRows.Keys.Cast<int>().First();
            NativeMap14SharedPrefabs.Set(item, "Id", itemId); NativeMap14SharedPrefabs.Set(item, "ItemIndex", 931UL);
            var pos = Enum.ToObject(nativeTypes[2], (int)EquipPos.Weapon);
            component.GetType().GetMethod("Equip").Invoke(component, new[] { pos, item });
            var projected = data.GetEquipItem(EquipPos.Weapon);
            Need(projected != null && projected.Id == itemId && projected.ItemIndex == 931UL, "read original equipped item");
            Need(ReferenceEquals(projected, data.GetEquipItem(EquipPos.Weapon)), "retain projection for the same original item");
            var info = Get(item, "Info");
            Need(projected.Info.Icon == (string)Get(info, "Icon") && projected.Info.ItemType == Convert.ToInt32(Get(info, "ItemType")),
                "original item icon and type");
            NativeMap14SharedPrefabs.Set(item, "ItemIndex", 932UL);
            Need(projected.ItemIndex == 932UL, "read live original item changes");
            component.GetType().GetMethod("TakeOff").Invoke(component, new[] { pos });
            Need(data.GetEquipItem(EquipPos.Weapon) == null, "read original takeoff immediately");
        }
        finally { NativeMap14SharedPrefabs.Set(component, "Equips", originalEquips); }
        Debug.Log("MAP_EQUIPMENT_SHARED_CHECKS_PASSED decisions=" + decisions + " equips=" + equipRows.Count);
        yield return null;
    }
}
