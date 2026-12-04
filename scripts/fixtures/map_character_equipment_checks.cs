using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.MapCharacterEquipment;
using Zjcs.Official.StoryAttachment;
using Object = UnityEngine.Object;
using EquipPos = Zjcs.Official.MapCharacterEquipment.EquipPos;

public static class MapCharacterEquipmentChecks
{
    static void Need(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    public static IEnumerator Verify()
    {
        var owner = new GameObject("Isolated original equipment lifecycle");
        owner.AddComponent<Zjcs.Official.EntityLifecycle.MyEntity>();
        var agent = owner.AddComponent<MyEquipAgent>(); var services = new Services();
        agent.ResourceLoader = services; agent.ParsersContext = services;
        var state = new State(); agent.Component = state;
        var attach = owner.AddComponent<AttachAgent>(); agent.myAttachAgent = attach;
        attach.AddBoneNode("weapon", owner.transform);
        services.Prefab = new GameObject("Original Equip contract fixture"); services.Prefab.SetActive(false);
        var equip = services.Prefab.AddComponent<Equip>(); equip.PartList = new List<EquipPart>();
        var child = new GameObject("Weapon part"); child.transform.SetParent(services.Prefab.transform, false);
        var part = child.AddComponent<EquipPartAttach>(); part.ViewPart = PlayerViewPart.Weapon; part.myAttachBone = "weapon";
        equip.PartList.Add(part);
        var info = new Info(); services.Info = info;
        // Reversed dictionary insertion must not change original EquipPos order.
        state.Items.Add(EquipPos.SecondWeapon, new Item(2)); state.Items.Add(EquipPos.Weapon, new Item(1));
        var weapon = new GameObject("Weapon sprite").AddComponent<SpriteRenderer>(); weapon.transform.SetParent(owner.transform, false);
        var second = new GameObject("Second weapon sprite").AddComponent<SpriteRenderer>(); second.transform.SetParent(owner.transform, false);
        agent.Weapons = new[] { weapon }; agent.SecondWeapons = new[] { second }; agent.OnStart(false);
        Need(weapon.gameObject.activeSelf && !second.gameObject.activeSelf && services.SpriteLoads == 1
            && services.LastIcon == "original/icon", "Original startup uses item icon and CanEquip result zero");
        Need(agent.GetViewInfo(PlayerViewPart.Weapon) == null, "Original startup does not implicitly rebuild view parts");
        agent.UpdateViewParts(); var selected = agent.GetViewInfo(PlayerViewPart.Weapon);
        Need(selected.myItem.ItemIndex == 1 && selected.myPos == EquipPos.Weapon && services.Loads == 1,
            "Official slot enumeration wins over dictionary insertion order");
        Need(selected.myEquipParts.Count == 1 && selected.myEquipParts[0].transform.parent == owner.transform,
            "Original Equip attaches its selected part through real AttachAgent");
        var retained = selected.myEquipParts[0];
        agent.UpdateViewParts(); Need(ReferenceEquals(selected, agent.GetViewInfo(PlayerViewPart.Weapon)) && services.Loads == 1,
            "Repeated update retains original view entry and part identity");
        state.Items[EquipPos.Weapon] = new Item(3); agent.UpdateViewParts();
        Need(agent.GetViewInfo(PlayerViewPart.Weapon).myItem.ItemIndex == 3 && services.Loads == 2,
            "Changed item index loads and replaces the source equipment part");
        yield return null; Need(!retained, "Original Takeoff destroys removed part");
        state.Items.Clear(); agent.UpdateViewParts(); Need(agent.GetViewInfo(PlayerViewPart.Weapon) == null,
            "Original empty equipment removes every view part");
        Object.Destroy(owner); yield return null; Need(services.Disposals == 3, "Destroy releases sprite and prefab operations");
        Object.Destroy(services.Prefab); yield return null;
        Debug.Log("MAP_CHARACTER_EQUIPMENT_CHECKS_PASSED");
    }
    sealed class State : MapEquipAgentData
    {
        public readonly Dictionary<EquipPos, MapEquipItem> Items = new Dictionary<EquipPos, MapEquipItem>();
        public override object ComponentInfo => null;
        public override object Equips => Items;
        public override MapEquipItem GetEquipItem(EquipPos pos) { Items.TryGetValue(pos, out var item); return item; }
    }
    sealed class Item : MapEquipItem
    {
        readonly ulong index; public Item(ulong index) { this.index = index; }
        public override ulong ItemIndex => index; public override int Id => 10;
        public override MapEquipItemInfo Info => new ItemInfo();
    }
    sealed class ItemInfo : MapEquipItemInfo { public override int ItemType => 201; public override string Icon => "original/icon"; }
    sealed class Info : MapEquipInfo
    {
        public override int ClassId => 10;
        public override IReadOnlyList<PlayerViewPart> ViewParts => new[] { PlayerViewPart.Weapon };
    }
    sealed class Services : IMapEquipParsers, IMapEquipResources
    {
        public GameObject Prefab; public Info Info; public int Loads, Disposals, SpriteLoads; public string LastIcon;
        public int GetProfession(ECViewEntityData entity) => 1;
        public int CanEquip(int profession, int type, EquipPos pos) => pos == EquipPos.Weapon ? 0 : 1;
        public MapEquipInfo GetEquipInfo(int id) => Info;
        public IProfessionAssetOperation<Sprite> LoadSprite(string icon) { SpriteLoads++; LastIcon = icon; return new SpriteLease(() => Disposals++); }
        public IProfessionAssetOperation<GameObject> LoadPrefab(string path)
        { Need(path == "Equip/10.prefab", "Original prefab address"); Loads++; return new Lease(Prefab, () => Disposals++); }
    }
    sealed class SpriteLease : IProfessionAssetOperation<Sprite>
    {
        Action release; public SpriteLease(Action release) { this.release = release; }
        public Sprite Result => null; public bool IsValid => release != null; public int Status => 2;
        public event Action<IProfessionAssetOperation<Sprite>> Completed { add { } remove { } }
        public void Dispose() { var action = release; release = null; action?.Invoke(); }
    }
    sealed class Lease : IProfessionAssetOperation<GameObject>
    {
        Action release; public Lease(GameObject value, Action release) { Result = value; this.release = release; }
        public GameObject Result { get; } public bool IsValid => release != null; public int Status => 2;
        public event Action<IProfessionAssetOperation<GameObject>> Completed { add { } remove { } }
        public void Dispose() { var action = release; release = null; action?.Invoke(); }
    }
}
