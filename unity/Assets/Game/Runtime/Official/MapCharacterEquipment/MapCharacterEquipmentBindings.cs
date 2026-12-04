using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ProfessionUI;
namespace Zjcs.Official.MapCharacterEquipment
{
    // Consumed projections of the original shared state and parser rows.
    public abstract class MapEquipAgentData : IEntityComponentInfoSource
    {
        public abstract object ComponentInfo { get; }
        public abstract object Equips { get; }
        public abstract MapEquipItem GetEquipItem(EquipPos position);
    }
    public abstract class MapEquipItem
    {
        public abstract ulong ItemIndex { get; }
        public abstract int Id { get; }
        public abstract MapEquipItemInfo Info { get; }
    }
    public abstract class MapEquipItemInfo
    { public abstract int ItemType { get; } public abstract string Icon { get; } }
    public abstract class MapEquipInfo
    { public abstract int ClassId { get; } public abstract IReadOnlyList<PlayerViewPart> ViewParts { get; } }
    public interface IMapEquipParsers
    {
        int GetProfession(ECViewEntityData entity);
        int CanEquip(int profession, int itemType, EquipPos position);
        MapEquipInfo GetEquipInfo(int itemId);
    }
    public interface IMapEquipResources
    {
        IProfessionAssetOperation<Sprite> LoadSprite(string originalIcon);
        IProfessionAssetOperation<GameObject> LoadPrefab(string originalPath);
    }
}
