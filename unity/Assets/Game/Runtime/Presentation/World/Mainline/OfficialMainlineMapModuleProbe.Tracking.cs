#if UNITY_EDITOR || DEVELOPMENT_BUILD || ZJCS_MAINLINE_MODULE_VALIDATION
using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.MapTracking;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapModuleProbe
    {
        IEnumerator WaitForTracking()
        {
            float until=Time.realtimeSinceStartup+45;
            while(runtime.DirectionTracking==null && Time.realtimeSinceStartup<until) yield return null;
            Require(runtime.DirectionTracking!=null,"Actual map starts its common tracking services");
            float layout=Time.realtimeSinceStartup+.5f;
            while(Time.realtimeSinceStartup<layout) { TrackingViewport(); yield return null; }
        }
        static void TrackingViewport()
        {
#if UNITY_EDITOR
            const System.Reflection.BindingFlags flags=System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.Public|System.Reflection.BindingFlags.NonPublic;
            var type=typeof(UnityEditor.EditorWindow).Assembly.GetType("UnityEditor.GameView",true);
            foreach(UnityEditor.EditorWindow view in Resources.FindObjectsOfTypeAll(type))
                typeof(UnityEditor.EditorWindow).GetMethod("SetDisplayViewSize",flags).Invoke(view,new object[] { 0,new Vector2(540,960) });
            Canvas.ForceUpdateCanvases();
#endif
        }
        IEnumerator CaptureTracking(string name)
        {
            TrackingViewport(); yield return null;
            var rows=SceneRoot("WorldCanvas").transform.Find("Content/Content/WorldPanel/Anim/Left/LeftBotGo/TrackGos");
            Require(rows && rows.GetComponentsInChildren<TMPro.TMP_Text>().All(text=>!text.text.Contains("{0}")),
                "Visible native tracking rows have initialized progress text");
            yield return Capture(name);
        }
        IEnumerator VerifyMapTracking(Transform canvas,ProfileSlotCatalog slots)
        {
            File.WriteAllText(Path.Combine(slots.GetSlotDirectory(slot),"map-10-save.json"),
                JsonUtility.ToJson(new Map10LocalSave { slotId=slot,completedStories=new[] { "FirstEnterMap","FirstBattle" } }));
            foreach(int id in new[] { 10,11 })
            {
                Open(id,canvas);yield return WaitForTracking();
                var plant=runtime.GetComponentInChildren<OfficialMap10EntityView>().EntityInfos
                    .First(e=>e.Active && (e.TypeId==701 || e.TypeId==702));
                Require(runtime.TrackMapEntity(plant.PlacementId),"A live placed entity starts original direction tracking");
                yield return new WaitForSecondsRealtime(.4f);
                foreach(var c in FindObjectsOfType<Canvas>().Where(c=>c.isRootCanvas || c.name=="WorldCanvas"))
                    Debug.Log("TRACKING_PRODUCTION_CANVAS " + c.name + ": mode=" + c.renderMode + "; rect=" + c.GetComponent<RectTransform>().rect
                        + "; scale=" + c.transform.lossyScale + "; enabled=" + c.enabled + "; sorting=" + c.sortingOrder);
                var worldHud=SceneRoot("WorldCanvas").GetComponent<RectTransform>();
                Debug.Log("TRACKING_PRODUCTION_HUD: rect="+worldHud.rect+"; scale="+worldHud.lossyScale+"; local="+worldHud.localScale);
                Require(runtime.DirectionTracking.TryGetData<MapPosListGuiderData>(DirectionGuiderDataType.MapEntityInteractionGuiderData,out var data)
                    && data.LogicEntityId==plant.PlacementId,"Direction target keeps the actual placement identity");
                yield return CaptureTracking("map-"+id+"-direction");
                yield return Reopen();yield return WaitForTracking();
                Require(!runtime.DirectionTracking.TryGetData<MapPosListGuiderData>(DirectionGuiderDataType.MapEntityInteractionGuiderData,out data),
                    "Original provider Hide clears the interaction request when leaving the map");
                Require(runtime.TrackMapEntity(plant.PlacementId),"A fresh request can start after map restoration");
                runtime.CancelMapTracking();
                Require(!runtime.DirectionTracking.TryGetData<MapPosListGuiderData>(DirectionGuiderDataType.MapEntityInteractionGuiderData,out _),"Cancel removes the active tracking request");
                if(id==11)
                {
                    Require(runtime.TrackCurrentMapTask(),"The actual mainline task creates its official map target");
                    yield return new WaitForSecondsRealtime(.3f);
                    Require(runtime.DirectionTracking.TryGetData<MapEntityGuiderData>(DirectionGuiderDataType.MapPosListGuiderData,out _),
                        "Mainline task tracking publishes its position guidance");
                    yield return CaptureTracking("map-11-task-direction"); runtime.CancelMapTracking();
                    Progress.SetMapRegionProgress(11,0,10000);
                    Require(Progress.ApplyInventoryTransaction("tracking-isolated-stamina",save=> {
                        var stamina=save.Player.Inventory.FirstOrDefault(item=>item.ItemId==57);
                        if(stamina==null) save.Player.Inventory.Add(new OfflineItemStack { ItemId=57,Count=120 });
                        else stamina.Count=120;
                    }).IsApplied,"Isolated hosting profile has ordinary gathering stamina");
                    var goddess=runtime.GetComponentInChildren<OfficialMap10EntityView>().EntityInfos.First(e=>e.TypeId==202 && e.Region==0);
                    var goddessGrid=new Zjcs.Offline.World.MapGridPoint(goddess.Grid[0],goddess.Grid[1]);
                    var adjacent=new[] { new Zjcs.Offline.World.MapGridPoint(0,1),new Zjcs.Offline.World.MapGridPoint(1,0),new Zjcs.Offline.World.MapGridPoint(-1,0),new Zjcs.Offline.World.MapGridPoint(0,-1) }
                        .Select(delta=>goddessGrid+delta).First(point=>mapSession.Movement.IsFit(point));
                    yield return At(adjacent);yield return WaitForTracking();
                    yield return ClickEntity(goddess.PlacementId);
                    yield return new WaitForSecondsRealtime(.5f);
                    Require(FindObjectOfType<Zjcs.Official.WorldUI.GoddessTouchDialog>(),"Actual goddess activation opens its original confirmation");
                    yield return Click(FindObjectOfType<Zjcs.Official.WorldUI.GoddessTouchDialog>().myTouchBtn);
                    yield return new WaitForSecondsRealtime(1.5f);
                    yield return Reopen();yield return WaitForTracking();
                    Require(runtime.TrackMapItem(8101,5),"Actual public wheat can be tracked from its official item location");
                    yield return new WaitForSecondsRealtime(.5f);
                    var panel=SceneRoot("WorldCanvas").GetComponentsInChildren<ShowMapRequireItemCount>(true).Single(p=>p.Services!=null);
                    Require(panel.Content.activeInHierarchy,"Production map shows the native item progress panel");
                    var automatic=(Button)typeof(ShowMapRequireItemCount).GetField("mAutoInteractionBtn",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(panel);
                    var trackingFacts=(Zjcs.Offline.World.MapTracking.SharedMapTrackingFacts)panel.Services.Facts;
                    object limits=trackingFacts.Parser("FunctionLimitInfo");
                    var getLimit=limits.GetType().GetMethods().Single(m=>m.Name=="Get" && m.GetParameters().Length==3);
                    object limit=getLimit.Invoke(limits,new object[] { Enum.ToObject(getLimit.GetParameters()[0].ParameterType,81),0,0 });
                    Debug.Log("TRACKING_AUTO_GATE: localLevel="+Progress.Save.Player.Level+"; limited="+panel.Services.Player.AutoInteractionLimited
                        +"; active="+automatic.gameObject.activeSelf+"; condition="+Zjcs.Offline.World.MapTracking.SharedMapTrackingFacts.Get(limit,"Condition"));
                    Require(automatic.gameObject.activeInHierarchy,"Original hosting function is available in the real map");
                    yield return Click(automatic);yield return new WaitForSecondsRealtime(1);
                    var dialog=FindObjectOfType<AutoInteractionDialog>();Require(dialog,"Production gathering opens its original confirmation");
                    yield return CaptureTracking("map-11-hosting-confirm");
                    var start=(Button)typeof(AutoInteractionDialog).GetField("mStartAutoInteractionBtn",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(dialog);
                    long before=Progress.InventoryCount(8101);
                    yield return Click(start);yield return new WaitForSecondsRealtime(.2f);
                    Require(panel.Services.AutoInteraction.IsStart,"Production hosting starts its original effect and automatic loop");
                    var owner=typeof(OfficialMainlineMapRuntime).GetField("tracking",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(runtime);
                    var auto=(Zjcs.Offline.World.MapTracking.MapAutoInteractionSession)owner.GetType().GetField("autoSession",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(owner);
                    foreach(int entityClass in auto.Handler.AutonInteractionSupporter.TargetEntityClassIds)
                        if(auto.GetEntitiesByClassId(entityClass,out var candidates)) foreach(var candidate in candidates.Take(3))
                            Debug.Log("TRACKING_AUTO_TARGET "+candidate.PlacementId+" class="+candidate.ClassId+" area="+candidate.Area
                                +"; reachable="+auto.CanClick(candidate)+"; costs="+auto.CheckCosts(candidate)+"; activity="+auto.IsActivityRefresh(candidate));
                    float until=Time.realtimeSinceStartup+90;
                    while(panel.Services.AutoInteraction.IsStart && Time.realtimeSinceStartup<until) yield return null;
                    Require(!panel.Services.AutoInteraction.IsStart && Progress.InventoryCount(8101)>=5
                        && Progress.InventoryCount(8101)>before,"Production hosting walks to real public plants, settles actual wheat and stops at the requirement");
                    yield return CaptureTracking("map-11-hosting-complete");
                    Require(runtime.TrackMapItem(8101,10000),"A subsequent hosting request retains the original remaining-count branch");
                    yield return new WaitForSecondsRealtime(.3f);
                    yield return Click(automatic);yield return new WaitForSecondsRealtime(.7f);
                    dialog=FindObjectOfType<AutoInteractionDialog>();Require(dialog,"Hosting confirmation can reopen after completion");
                    start=(Button)typeof(AutoInteractionDialog).GetField("mStartAutoInteractionBtn",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(dialog);
                    yield return Click(start);yield return new WaitForSecondsRealtime(.2f);
                    runtime.CancelMapTracking();Require(!panel.Services.AutoInteraction.IsStart,"Production tracking cancel stops hosting");
                    yield return CaptureTracking("map-11-hosting-cancel");
                    yield return VerifyTrackedMonster();
                }
                yield return ExitMap();
            }
        }
        sealed class ActualBattleTrackingTask : ITrackingTask
        {
            readonly Func<long> read;
            readonly long target;
            public ActualBattleTrackingTask(Func<long> read) { this.read=read;target=read()+1; }
            public long TaskId=>987321;
            public (long current,long target) GetProgress() => (read(),target);
        }
        IEnumerator VerifyTrackedMonster()
        {
            var canvas=canvasRoot;
            yield return ExitMap();
            var table=OfficialCharacterAssetCatalog.LoadDefault().Load();
            var profile=Progress;
            int rank=table.RankOfSubRank(5);
            Require(profile.SetPlayerProgress(50,rank,5,profile.Save.Player.MaxProfessionRank,
                profile.Save.Player.GuildName ?? string.Empty,profile.Save.Player.UnlockedMapClassIds).IsApplied,
                "Isolated battle profile meets the original fast victory level gate");
            var equipment=Zjcs.Offline.Equipment.OfficialEquipmentAssetCatalog.LoadDefault().Load();
            int equipmentLevel=equipment.Rows("system_level_limit")
                .Where(row=>DataInt(row,"SubRank")==5 && DataInt(row,"PlayerLevel")==50 && DataInt(row,"PlayerBlessLevel")==0)
                .Max(row=>DataInt(row,"EquipLevel"));
            Require(profile.ApplyCharacterMutationIfChanged(player=> {
                player.Experience=table.CumulativeLevelExperience[50];
                player.Wardrobe.Profession=2;
                ConfigureFastVictoryEquipment(player,equipment,rank,equipmentLevel);
                return true;
            },"tracking-isolated-battle-equipment").IsApplied,"Battle hosting uses legal current equipment");
            Open(11,canvas);yield return WaitForTracking();
            var owner=typeof(OfficialMainlineMapRuntime).GetField("tracking",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(runtime);
            var world=(Zjcs.Offline.World.MapTracking.SharedMapTrackingWorld)owner.GetType().GetField("world",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(owner);
            var auto=(Zjcs.Offline.World.MapTracking.MapAutoInteractionSession)owner.GetType().GetField("autoSession",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(owner);
            var services=(ITrackingPanelServices)owner;
            Debug.Log("TRACKING_PUBLIC_MONSTER_CLASSES " + string.Join(",",services.PublicMonsterEntities));
            Debug.Log("TRACKING_LIVE_MONSTER_CLASSES " + string.Join(",",world.Entities.Where(e=>e.ClassId>=5000 && e.ClassId<6000)
                .GroupBy(e=>e.ClassId).Select(group=>group.Key+":"+group.Count())));
            var candidates=world.Entities.Where(e=>services.PublicMonsterEntities.Contains(e.ClassId)).ToArray();
            foreach(var candidate in candidates.Take(20)) Debug.Log("TRACKING_MONSTER_TARGET " + candidate.PlacementId
                +" class="+candidate.ClassId+" area="+candidate.Area+"; reachable="+auto.CanClick(candidate));
            Require(candidates.Any(e=>auto.CanClick(e)),"An actual public monster is reachable in the restored map");
            var monster=candidates.OrderBy(e=>e.Area==0 ? 0 : 1).First(e=>auto.CanClick(e));
            int monsterId=auto.Rules.EvaluateStageMainMonster(monster);
            var task=new ActualBattleTrackingTask(()=>Progress.Save.World.StageWinCounts.Sum(row=>(long)row.Count));
            long stamina=Progress.InventoryCount(57),before=task.GetProgress().current;
            var costs=auto.Rules.Costs(monster);
            long expectedCost=costs!=null && costs.TryGetValue(57,out long cost) ? cost : 0;
            Require(runtime.TrackMapMonster(monsterId,task),"An actual normal monster starts task tracking");
            yield return new WaitForSecondsRealtime(.5f);
            var panel=SceneRoot("WorldCanvas").GetComponentsInChildren<ShowMapRequireTaskProcess>(true).Single(p=>p.Services!=null);
            Require(panel.Content.activeInHierarchy,"Monster progress uses the native task tracking panel");
            var automatic=(Button)typeof(ShowMapRequireTaskProcess).GetField("mAutoInteractionBtn",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(panel);
            yield return Click(automatic);yield return new WaitForSecondsRealtime(.7f);
            Require(FindObjectOfType<AutoInteractionKillMonsterDialog>(),"Monster tracking opens its original hosting confirmation");
            yield return CaptureTracking("map-11-monster-hosting-confirm");
            var dialog=FindObjectOfType<AutoInteractionDialog>();
            var start=(Button)typeof(AutoInteractionDialog).GetField("mStartAutoInteractionBtn",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(dialog);
            yield return Click(start);
            float until=Time.realtimeSinceStartup+120;
            while((panel.Services.AutoInteraction.IsStart || task.GetProgress().current==before) && Time.realtimeSinceStartup<until) yield return null;
            Require(!panel.Services.AutoInteraction.IsStart && task.GetProgress().current>before,"Actual monster battle settlement advances the tracked task and stops hosting");
            Require(task.GetProgress().current==before+1 && Progress.InventoryCount(57)==stamina-expectedCost,
                "Monster hosting stops after one task increment and settles its configured stamina cost exactly once");
            yield return CaptureTracking("map-11-monster-hosting-complete"); runtime.CancelMapTracking();
        }
    }
}
#endif
