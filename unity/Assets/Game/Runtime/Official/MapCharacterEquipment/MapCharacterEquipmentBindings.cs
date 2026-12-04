using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.StoryAttachment;

namespace Zjcs.Official.MapCharacterEquipment
{
    public enum EquipPos { Weapon = 10, Helmet, Clothes, Boot, SecondWeapon }
    public enum PlayerViewPart { None, Body, Face, Hair, Weapon, Defence }
    public sealed class MapEquipItem
    {
        public ulong ItemIndex { get; set; }
        public int Id { get; set; }
        public MapEquipInfo Info { get; set; }
    }
    public sealed class MapEquipInfo
    {
        public int ClassId { get; set; }
        public IReadOnlyList<PlayerViewPart> ViewParts { get; set; } = Array.Empty<PlayerViewPart>();
    }
    public interface IMapEquipContext
    {
        IReadOnlyDictionary<EquipPos, MapEquipItem> Equips { get; }
        int Profession { get; }
        bool CanEquip(int profession, int itemId, EquipPos position);
        Sprite LoadSprite(string icon);
        GameObject LoadPrefab(int equipClassId);
    }
    public interface IMapEquipRenderer
    {
        SkinnedMeshRenderer Renderer { get; }
        AttachAgent AttachAgent { get; }
        SpriteRenderer[] Weapons { get; }
        SpriteRenderer[] SecondWeapons { get; }
    }
}
