using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class EquipmentIconTypeInfo { public int EquipPos; }
    public sealed class EquipmentIconInfo
    {
        public int Rank;
        public EquipmentIconTypeInfo TypeInfo;
    }
    public interface IEquipmentIconInfo : IProfessionItemInfo
    {
        int ItemType { get; }
        object PartInfo { get; }
    }
    public interface IEquipmentIconItem : IEquipmentListItem
    {
        ulong PlayerId { get; }
        void ValidateEquipmentParameters();
    }
    public sealed class EquipmentIconGemInfo { public int GemType; }
    public interface IEquipmentIconPlayer
    {
        ulong Id { get; }
        int Rank { get; }
        event Action<int, int> OnEquipUpgrade;
        event Action<int, int, int> OnInlayGem, OnTakeOffGem;
        event Action<int, ulong, ulong> OnEquipUpdate;
        event Action<ulong, bool> OnEquipLockedUpdate;
        bool IsEquipWorn(ulong index);
        bool IsEquipLocked(ulong index);
        bool TryGetEquip(int position, out IEquipmentIconItem item);
        Dictionary<int, int> GetGemsByEquipItem(IProfessionItemData item);
        int GetEquipUpgradeLevel(int position, int planesRank, out int blessLevel);
        bool IsLimitInlayGem(int index, int position, int rank);
        bool IsBetterEquipItem(IProfessionItemData item, out long scoreDiff);
        bool CanUpgradeEquip(int position);
    }
    public interface IEquipmentIconServices
    {
        IEquipmentIconPlayer Player { get; }
        int EquipInlayCountLimit { get; }
        int PlanesRank { get; }
        int PositionForItemType(int itemType);
        int CanEquip(int profession, int itemType, int position);
        EquipmentIconGemInfo GemInfo(int classId);
        string InlaidIconPath(int position);
        string MiniGemIconPath(int gemType);
        IProfessionAssetOperation<Sprite> LoadSprite(string path);
        ItemIconMiniGem InstantiateMiniGem(GameObject prefab, Transform parent);
        void SetEquipLocked(ulong index, bool locked, Action<object, int> completed);
        void SystemMessage(string key);
    }
}
