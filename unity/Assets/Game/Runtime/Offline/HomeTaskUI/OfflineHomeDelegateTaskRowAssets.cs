using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Offline.HomeTaskUI
{
    // Original row addresses and public monster locations. This view neither
    // unlocks maps nor infers availability from a task's level or inventory.
    public sealed class OfflineHomeDelegateTaskRowAssets : ScriptableObject
    {
        public TextAsset Data;
        public OfflineProfessionImageCatalog Images;
        Dictionary<int, Npc> npcs;
        Dictionary<int, JObject> monsters;
        Dictionary<int, string> backgrounds;
        Dictionary<string, string> spriteGuids;
        OfflineProfessionImageResourceLoader images;

        sealed class Npc : IHomeDelegateNpcInfo
        {
            public bool IsStarGodNpc { get; }
            public string FigureImage { get; }
            public Npc(JObject row) { IsStarGodNpc = (int)row["NpcRoleType"] == 2; FigureImage = (string)row["FigureImage"]; }
        }

        public static OfflineHomeDelegateTaskRowAssets LoadDefault()
        {
            var result = Resources.Load<OfflineHomeDelegateTaskRowAssets>("Home/OfflineHomeDelegateTaskRowAssets");
            if (!result) throw new InvalidOperationException("Original delegate row assets are unavailable.");
            result.Load(); return result;
        }

        void Load()
        {
            if (npcs != null) return;
            if (!Data || !Images) throw new InvalidOperationException("Bind the original delegate row data and images.");
            var data = JObject.Parse(Data.text);
            if (string.IsNullOrEmpty((string)data["manifest"])) throw new FormatException("Review the delegate row's original source.");
            var npcRows = ((JArray)data["npcs"]).Cast<JObject>().ToDictionary(row => (int)row["Id"], row => new Npc(row));
            monsters = ((JArray)data["monsters"]).Cast<JObject>().ToDictionary(row => (int)row["Id"]);
            backgrounds = ((JArray)data["maps"]).Cast<JObject>().ToDictionary(row => (int)row["MapClassId"], row => (string)row["MapBgPath"]);
            spriteGuids = ((JObject)data["spriteGuids"]).Properties().ToDictionary(pair => pair.Name, pair => (string)pair.Value, StringComparer.Ordinal);
            images = new OfflineProfessionImageResourceLoader(Images);
            npcs = npcRows;
        }

        public IHomeDelegateNpcInfo NpcInfo(int id) { Load(); return npcs[id]; }
        public string MonsterIconPath(int id) { Load(); return (string)monsters[id]["IconPath"]; }
        public string MapBackgroundPath(int id) { Load(); return backgrounds.TryGetValue(id, out var path) ? path : null; }
        public IProfessionAssetOperation<Sprite> LoadSprite(string path)
        {
            Load();
            var operation = images.LoadAssetByGuid<Sprite>(spriteGuids[path]);
            if (!operation.Result) { operation.Dispose(); throw new InvalidOperationException("Original delegate row sprite is unavailable: " + path); }
            return operation;
        }

        // TaskJumpableUtils.GetFirstMapClassIdByMonsterId and Player.AreaIsActived:
        // inspect public map IDs descending, then map each source area to its
        // region and query the actual owner. No match returns the original zero.
        public int FirstMapForMonster(int id, OfflineHomeDelegateTaskWorldData world, Func<int, int, bool> regionActive)
        {
            if (world == null) throw new ArgumentNullException(nameof(world));
            if (regionActive == null) throw new ArgumentNullException(nameof(regionActive));
            Load();
            foreach (var map in ((JArray)monsters[id]["Maps"]).Cast<JObject>().OrderByDescending(row => (int)row["MapClassId"]))
            {
                int mapId = (int)map["MapClassId"];
                var active = map["Areas"].Values<int>().Where(area => {
                    int region = world.AreaToRegion(mapId, area);
                    return region >= 0 && regionActive(mapId, region);
                }).OrderByDescending(area => area).ToArray();
                if (active.Length > 0) return mapId;
            }
            return 0;
        }
    }
}
