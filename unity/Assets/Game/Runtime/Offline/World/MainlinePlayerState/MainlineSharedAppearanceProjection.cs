using System;
using System.Collections;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.MainlinePlayerState
{
    // Restore the same wardrobe protocol used by the native player UI, before
    // ClientInit. No appearance transaction, new timestamp or live event is made.
    public static class MainlineSharedAppearanceProjection
    {
        public static void Restore(NativeMap14SharedAssemblies shared,object player,OfflineWardrobeProgress wardrobe)
        {
            if(shared==null)throw new ArgumentNullException(nameof(shared));
            if(player==null||!shared.CommonType("Player").IsInstanceOfType(player))throw new ArgumentException("Bind the original detached player.",nameof(player));
            var source=OfflineProfessionAppearanceBindings.ReadAppearance(wardrobe,0);
            var target=Get(Get(player,"AppearanceData"),"RawData");
            var skins=(IDictionary)Get(target,"SkinMap");skins.Clear();
            foreach(var pair in source.SkinMap)
            {
                var skin=Activator.CreateInstance(shared.CommonType("SkinData"));
                Set(skin,"Type",EnumValue(shared.CommonType("SkinType"),pair.Value.Type));Set(skin,"SkinId",pair.Value.SkinId);
                skins.Add(EnumValue(skins.GetType().GetGenericArguments()[0],pair.Key),skin);
            }
            var dyes=(IDictionary)Get(target,"DyeMap");dyes.Clear();
            foreach(var pair in source.DyeMap)
            {
                var dye=Activator.CreateInstance(shared.CommonType("SkinDyeData"));Set(dye,"ColorId",pair.Value.ColorId);
                Set(dye,"Hsv",Activator.CreateInstance(shared.CommonType("Hsv"),pair.Value.Hsv.H,pair.Value.Hsv.S,pair.Value.Hsv.V));
                dyes.Add(EnumValue(dyes.GetType().GetGenericArguments()[0],pair.Key),dye);
            }
            CopyValues(target,"AppendAppearanceDict",source.AppendAppearanceDict);
            CopyValues(target,"EquipSkinDict",source.EquipSkinDict);
            CopyValues(target,"HonorItemDict",source.HonorItemDict);
            CopyValues(target,"AppendAppearanceWearTimeDict",source.AppendAppearanceWearTimeDict);
            Set(target,"ModifyTimeStamp",source.ModifyTimeStamp);Set(target,"AppearanceLevel",source.AppearanceLevel);
            Set(target,"FullBodyAppearanceId",source.FullBodyAppearanceId);
            var limited=(ISet<int>)Get(target,"LimitItemExpSet");limited.Clear();foreach(int value in source.LimitItemExpSet)limited.Add(value);
        }
        static void CopyValues(object target,string name,IDictionary source)
        {
            var dictionary=(IDictionary)Get(target,name);var keyType=dictionary.GetType().GetGenericArguments()[0];dictionary.Clear();
            foreach(DictionaryEntry entry in source)dictionary.Add(EnumValue(keyType,entry.Key),entry.Value);
        }
        static object EnumValue(Type type,object source)
        {
            var value=Enum.ToObject(type,Convert.ToInt32(source));
            if(Enum.GetName(type,value)!=Enum.GetName(source.GetType(),source))throw new InvalidOperationException("Original appearance enum ABI differs: "+type.FullName);
            return value;
        }
        static object Get(object owner,string name)=>NativeMap14SharedPrefabs.Get(owner,name);
        static void Set(object owner,string name,object value)=>NativeMap14SharedPrefabs.Set(owner,name,value);
    }
}
