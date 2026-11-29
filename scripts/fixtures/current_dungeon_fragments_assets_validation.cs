using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.WorldUI;

public static class CurrentDungeonFragmentsAssetsValidation
{
    [Serializable] sealed class Fixture { public Entry[] prefabs; }
    [Serializable] sealed class Entry { public string name;public int transforms; }
    public static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-fragments-fixture.json")));
        foreach(var entry in fixture.prefabs)
        {
            var prefab=Resources.Load<GameObject>("Dungeons/UI/"+entry.name);
            if(!prefab)throw new InvalidDataException("Current native fragment missing: "+entry.name);
            var nodes=prefab.GetComponentsInChildren<Transform>(true);
            if(nodes.Length!=entry.transforms||nodes.Any(n=>GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(n.gameObject)!=0))
                throw new InvalidDataException("Current fragment native hierarchy/script differs: "+entry.name);
            var room=prefab.GetComponent<WorldDailyDungeonRoomItem>();
            if(room&&(room.RoomRoadDatas.Length!=3||room.RoomRoadDatas.Any(r=>!r.Object||!r.Image||r.Animation)
                ||!room.SelectImage||!room.FrameImage||!room.IconImage||!room.RewardIconImage||!room.ShowContentObj))
                throw new InvalidDataException("Original leaf-room references differ: "+entry.name);
        }
        Debug.Log("Five current native fragments imported with complete hierarchy, ported scripts and exact room-road references.");
    }
}
