using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.StoryAttachment;

namespace Zjcs.Official.MapCharacterEquipment
{
    // Complete original MyEquipAgent selection/mount/combine order. The host
    // supplies the same original equipment dictionary, parser decisions and
    // resource handles; no local equipment rule is reconstructed here.
    public sealed class MyEquipAgent : MonoBehaviour
    {
        public sealed class EquipViewInfo
        { public MapEquipItem Item; public MapEquipInfo Info; public EquipPos Position; public List<EquipPart> Parts; }
        public AttachAgent AttachAgent;
        public SkinnedMeshRenderer Renderer;
        public SpriteRenderer[] Weapons;
        public SpriteRenderer[] SecondWeapons;
        public IMapEquipContext Context { get; set; }
        private readonly Dictionary<PlayerViewPart, EquipViewInfo> views = new Dictionary<PlayerViewPart, EquipViewInfo>();
        public EquipViewInfo GetViewInfo(PlayerViewPart part) { views.TryGetValue(part, out var value); return value; }
        public void UpdateEquipments()
        {
            if (Context == null) throw new InvalidOperationException("Original equipment context is not bound.");
            UpdateEquip(EquipPos.Weapon, Weapons); UpdateEquip(EquipPos.SecondWeapon, SecondWeapons); UpdateViewParts();
        }
        private void UpdateEquip(EquipPos position, SpriteRenderer[] renderers)
        {
            if (renderers == null) return;
            Context.Equips.TryGetValue(position, out var item);
            bool valid = item != null && Context.CanEquip(Context.Profession, item.Id, position);
            Sprite sprite = valid ? Context.LoadSprite(item.Info?.ClassId.ToString() ?? string.Empty) : null;
            foreach (var renderer in renderers) { if (!renderer) continue; renderer.gameObject.SetActive(valid); if (valid) renderer.sprite = sprite; }
        }
        public void UpdateViewParts()
        {
            var required = new HashSet<PlayerViewPart>(); var next = new Dictionary<PlayerViewPart, EquipViewInfo>(); var retained = new HashSet<PlayerViewPart>();
            foreach (var pair in Context.Equips)
            {
                var item = pair.Value; if (item?.Info?.ViewParts == null) continue;
                foreach (var part in item.Info.ViewParts)
                {
                    if (!required.Add(part)) continue;
                    if (views.TryGetValue(part, out var old) && old.Item.ItemIndex == item.ItemIndex) { retained.Add(part); continue; }
                    next.Add(part, new EquipViewInfo { Item = item, Info = item.Info, Position = pair.Key });
                }
            }
            foreach (var old in new List<PlayerViewPart>(views.Keys)) if (!retained.Contains(old)) foreach (var part in views[old].Parts ?? new List<EquipPart>()) part.Takeoff();
            views.Clear(); var instantiated = new Dictionary<ulong, Equip>();
            foreach (var pair in next)
            {
                if (!instantiated.TryGetValue(pair.Value.Item.ItemIndex, out var equip))
                {
                    var prefab = Context.LoadPrefab(pair.Value.Info.ClassId); if (!prefab) throw new InvalidOperationException("Original equipment prefab is unavailable: " + pair.Value.Info.ClassId);
                    equip = Instantiate(prefab).GetComponent<Equip>(); if (!equip) throw new InvalidOperationException("Original equipment prefab has no Equip component.");
                    instantiated.Add(pair.Value.Item.ItemIndex, equip);
                }
                pair.Value.Parts = equip.Attach(this, pair.Key); views.Add(pair.Key, pair.Value);
            }
            foreach (var equip in instantiated.Values) if (equip) Destroy(equip.gameObject);
            Combine();
        }
        private void Combine()
        {
            if (!Renderer) return;
            var meshes = new List<CombineInstance>(); var materials = new List<Material>();
            foreach (var view in views.Values) foreach (var part in view.Parts ?? new List<EquipPart>()) if (part is EquipPartCombine combined && combined.Renderer)
            {
                materials.AddRange(combined.Renderer.sharedMaterials);
                for (int i = 0; i < combined.Renderer.sharedMesh.subMeshCount; i++) meshes.Add(new CombineInstance { mesh = combined.Renderer.sharedMesh, subMeshIndex = i });
            }
            if (meshes.Count > 0) { Renderer.sharedMesh = new Mesh(); Renderer.sharedMesh.CombineMeshes(meshes.ToArray(), false, false); Renderer.materials = materials.ToArray(); }
        }
    }
}
