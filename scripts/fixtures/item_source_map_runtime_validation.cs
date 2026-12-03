using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.ItemSources;
using Original=ItemSourceMapOriginal;

namespace Zjcs.Validation.SourceMaps
{
    public static class ItemSourceMapRuntimeValidation
    {
        static int checks,states;
        sealed class Player : IItemSourcePlayer
        {
            public bool HasItem(int id,long count)=>false;
            public bool RegionIsActived(int map,int region)=>false;
            public bool IsArenaFunctionLimited=>false;
            public int ArenaAwardSeasonId=>0;
        }
        static void Need(bool condition,string text){checks++;if(!condition)throw new InvalidOperationException(text);}
        static string Describe(bool found,int map,List<int> areas)=>found+":"+map+":"+(areas==null?"null":string.Join(",",areas));
        static string Rewards(IEnumerable<(int,double)> values)=>string.Join(";",values.Select(row=>row.Item1+":"+BitConverter.DoubleToInt64Bits(row.Item2)));
        static void AddMap(OfflineMainlineSave save,OfflineItemSourceMapTables maps,int map,IEnumerable<int> publicRegions)
        {
            save.World.Maps.Add(new OfflineMapProgress {MapClassId=map,Regions=maps.RegionIds(map).Select(id=>new OfflineRegionProgress {Region=id,Progress=10000}).ToList()});
            foreach(int region in publicRegions)save.World.ActivatedGoddessRegions.Add(new OfflineMapRegionKey{MapClassId=map,Region=region});
        }
        static void Compare(OfflineMainlineSave save,OfflineItemSourceMapTables maps,Original.RawConfiguration original,HashSet<int> blocked)
        {
            states++;
            string before=JsonUtility.ToJson(save);
            var player=original.Project(save,blocked.Contains);
            foreach(int map in maps.MapIds)
            {
                Need(maps.IsMapAccessible(map)==player.IsMapAccessible(map),"Original map accessibility at "+map);
                bool actual=maps.TryGetMapRegionVisibilityList(map,out var actualList);
                bool expected=player.TryGetMapRegionVisibilityList(map,out var expectedList);
                Need(actual==expected&&(!actual||actualList.Select(id=>(int)id).SequenceEqual(expectedList.Select(id=>(int)id))),"Original public/private region projection at "+map);
            }
            foreach(int id in maps.LocationItemIds)
            {
                var location=maps.GetLocationInfos(id);var expectedLocation=original.Locations[id];
                bool found=maps.TryFindItemMapAndAreaInfo(location.AreaDatas,out var actual);
                bool expected=player.TryFindItemMapAndAreaInfo(expectedLocation.AreaDatas,out var wanted);
                Need(Describe(found,actual.mapClassId,actual.areaList)==Describe(expected,wanted.mapClassId,wanted.areaList),"Original map and descending area selection for "+id);
                Need(maps.CanGetItemFromMapLocation(location)==player.CanGetItemFromMapLocation(expectedLocation),"Original final function limit for "+id);
            }
            Need(before==JsonUtility.ToJson(save),"Source map queries cannot modify the role.");
        }
        static void Reject(Action change,string text)
        {
            bool rejected=false;
            try{change();}catch(FormatException){rejected=true;}catch(ArgumentException){rejected=true;}catch(KeyNotFoundException){rejected=true;}
            Need(rejected,text);
        }
        static void CheckProfile(string work,string json)
        {
            var slots=new ProfileSlotCatalog(Path.Combine(work,"map-profile"));string slot=slots.CreateSlot();
            var catalog=OfficialMainlineTaskCatalog.LoadDefault();
            var session=OfflineMainlineProgressSession.Open(slots,slot,catalog);
            var blocked=new HashSet<int>();
            var maps=new OfflineItemSourceMapTables(json,()=>session.Save,(type,id)=>blocked.Contains(id),message=>{throw new InvalidOperationException(message);});
            var location=maps.GetLocationInfos(1);int map=location.AreaDatas.First().MapClassId;
            Need(!maps.CanGetItemFromMapLocation(location),"A new role has no public source map.");
            Need(session.InitializeMap(map,maps.RegionIds(map)).IsApplied,"Initialize the actual original source map.");
            Need(maps.IsMapAccessible(map)&&!maps.CanGetItemFromMapLocation(location),"Map initialization alone does not publish a region.");
            Need(session.ApplyInventoryTransaction("map-source:exploration",next=>{foreach(var region in next.World.Maps.Single(row=>row.MapClassId==map).Regions)region.Progress=10000;}).IsApplied,"Persist actual exploration progress.");
            Need(!maps.CanGetItemFromMapLocation(location),"Full exploration cannot replace a goddess activation.");
            int regionId=maps.GetByArea(map,location.AreaDatas.First().Areas.First()).Region;
            Need(session.ApplyInventoryTransaction("map-source:goddess",next=>next.World.ActivatedGoddessRegions.Add(new OfflineMapRegionKey{MapClassId=map,Region=regionId})).IsApplied,"Persist the actual goddess activation.");
            Need(maps.CanGetItemFromMapLocation(location),"The existing owner observes the committed activation immediately.");
            blocked.Add(map);Need(!maps.CanGetItemFromMapLocation(location),"A live function limit still prevents source access.");blocked.Clear();
            string path=slots.GetProgressPath(slot);byte[] disk=File.ReadAllBytes(path);string snapshot=JsonUtility.ToJson(session.Save);
            for(int i=0;i<20;i++)Need(maps.CanGetItemFromMapLocation(location),"Repeated live source queries remain available.");
            Need(disk.SequenceEqual(File.ReadAllBytes(path))&&snapshot==JsonUtility.ToJson(session.Save),"Live source queries do not write the profile or RNG.");
            session=OfflineMainlineProgressSession.Open(slots,slot,catalog);
            Need(maps.CanGetItemFromMapLocation(location),"The owner reads a cold-restored role rather than retaining an old Save instance.");
            Need(disk.SequenceEqual(File.ReadAllBytes(path)),"Cold source reconstruction does not write the role.");
        }
        public static void Run()
        {
            try
            {
                string work=Environment.GetEnvironmentVariable("ZJCS_SOURCE_MAP_OUTPUT");
                string json=Resources.Load<TextAsset>("Treasure/workbench-map-sources").text;
                var raw=(JObject)JObject.Parse(File.ReadAllText(Path.Combine(work,"map-source-reference-tables.json")))["tables"];
                var original=new Original.RawConfiguration(raw);
                var save=new OfflineMainlineSave();var blocked=new HashSet<int>();
                var maps=new OfflineItemSourceMapTables(json,()=>save,(type,map)=>blocked.Contains(map),message=>{throw new InvalidOperationException(message);});
                foreach(int item in JObject.Parse(json)["VerifiedItemIds"].Values<int>())
                {
                    var location=maps.GetLocationInfos(item);bool exists=original.Locations.TryGetValue(item,out var expected);
                    Need((location!=null)==exists,"Complete current map-location membership for "+item);
                    if(exists)Need(JToken.DeepEquals(JObject.FromObject(location),JObject.FromObject(expected)),"Original area and reward-rule order for "+item);
                }
                Compare(save,maps,original,blocked);
                save.Player.UnlockedMapClassIds.AddRange(maps.MapIds);
                Compare(save,maps,original,blocked);
                Need(maps.MapIds.All(id=>!maps.IsMapAccessible(id)),"Unlock IDs alone cannot create a MapWorldActived record.");
                foreach(int map in maps.MapIds)
                {
                    save=new OfflineMainlineSave();AddMap(save,maps,map,Array.Empty<int>());Compare(save,maps,original,blocked);
                    foreach(int region in maps.RegionIds(map))
                    {
                        save.World.ActivatedGoddessRegions.Clear();save.World.ActivatedGoddessRegions.Add(new OfflineMapRegionKey{MapClassId=map,Region=region});
                        Compare(save,maps,original,blocked);blocked.Add(map);Compare(save,maps,original,blocked);blocked.Clear();
                    }
                }
                var random=new System.Random(301209);
                for(int index=0;index<240;index++)
                {
                    save=new OfflineMainlineSave();blocked.Clear();
                    foreach(int map in maps.MapIds)
                    {
                        if(random.Next(3)!=0)AddMap(save,maps,map,maps.RegionIds(map).Where(id=>random.Next(3)==0));
                        if(random.Next(4)==0)blocked.Add(map);
                        if(random.Next(2)==0)save.Player.UnlockedMapClassIds.Add(map);
                    }
                    Compare(save,maps,original,blocked);
                }
                foreach(int current in new[]{0,11,25,999})foreach(int order in new[]{-1,0,1,6,211})
                    foreach(int target in raw["map_world"].Select(row=>row.Value<int>("ClassId")).Concat(new[]{-999,999999}))
                    {
                        int actual=maps.MapCompareToAndReturnOrder(current,order,target,out int a);
                        int expected=Original.MapUtils.MapCompareToAndReturnOrder(current,order,target,out int b);
                        Need(actual==expected&&a==b,"Original map-world order and non-world fallback.");
                    }
                var hub=new ItemSourceRewardDataHub(new Player());
                hub.Supply(ItemSourceConditionDataType.PlayerLevel,100);hub.Supply(ItemSourceConditionDataType.PlayerSubRank,8);hub.Supply(ItemSourceConditionDataType.PlayerMapClassId,11);
                var referencePlayer=original.Project(save,blocked.Contains);
                foreach(int rule in maps.LocationItemIds.SelectMany(id=>maps.GetLocationInfos(id).RuleIds).Distinct())
                {
                    var actual=maps.GetRewardItemsAndProbabilities(rule,hub).Select(row=>(row.Key,row.Value));
                    var expected=original.Rewards.GetRewardItemsAndProbabilities(rule,new Original.ICondition.DataHub(referencePlayer));
                    Need(Rewards(actual)==Rewards(expected),"Actual current rule/package construction and original probability at "+rule);
                }
                Reject(()=>maps.GetLocationInfos(999999),"Unbound items cannot be reported as location-free.");
                Reject(()=>maps.GetByArea(999999,0),"Unbound regions cannot be reported as absent.");
                foreach(Action<JObject> change in new Action<JObject>[] {
                    data=>data["Rewards"][0]["Order"]=0,
                    data=>data["Rewards"][0]["Condition"]=new JObject(),
                    data=>data["Packages"][0]["IdList"]=new JArray(),
                    data=>data["Packages"][0]["RandomItemRangeSelector"]=new JObject(),
                    data=>data["Regions"][0]["Region"]=999,
                    data=>data["Locations"][0]["Data"]["RuleIds"]=new JArray(999999) })
                {
                    var invalid=JObject.Parse(json);change(invalid);
                    Reject(()=>new OfflineItemSourceMapTables(invalid.ToString(),()=>save,(type,map)=>false,_=>{}),"Reject an unbound parser branch or incomplete original closure.");
                }
                CheckProfile(work,json);
                File.WriteAllText(Path.Combine(work,"map-runtime-result.json"),"{\"passed\":true,\"checks\":"+checks+",\"states\":"+states+"}");
                Debug.Log("SOURCE_MAP_RUNTIME_PASSED: "+checks+" / "+states);EditorApplication.Exit(0);
            }
            catch(Exception exception){Debug.LogException(exception);EditorApplication.Exit(1);}
        }
    }
}
