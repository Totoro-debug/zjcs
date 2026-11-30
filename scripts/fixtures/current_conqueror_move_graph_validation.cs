using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Threading;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.EntityActions;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityTransformViews;
using Zjcs.Official.EntityViews;
using Zjcs.Official.BattleSkillPlayables;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.BattleNativePlayables;

// Shared action/grid state and its clock are explicit test boundaries. The
// restored native EC view, authored track, original manager and pools execute.
public static class CurrentConquerorMoveGraphValidation
{
    const string Pending="CurrentConquerorMoveGraphValidation.Pending";
    static IEnumerator execution;
    static double deadline;
    [InitializeOnLoadMethod]
    static void Install()
    {
        EditorApplication.playModeStateChanged+=state=>{
            if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Pending,false))
                EditorApplication.delayCall+=Begin;
        };
        if(EditorApplication.isPlaying&&SessionState.GetBool(Pending,false))EditorApplication.delayCall+=Begin;
    }
    public static void Run()
    {
        SessionState.SetBool(Pending,true);
        if(EditorApplication.isPlaying)Begin();else EditorApplication.EnterPlaymode();
    }
    static void Begin()
    {
        if(!SessionState.GetBool(Pending,false))return;SessionState.SetBool(Pending,false);
        execution=Steps();deadline=EditorApplication.timeSinceStartup+120;EditorApplication.update+=Advance;
    }
    static void Advance()
    {
        try
        {
            if(EditorApplication.timeSinceStartup>deadline)throw new TimeoutException("Current native movement timed out");
            if(execution.MoveNext())return;
            EditorApplication.update-=Advance;execution=null;CurrentConquerorCastBatchValidation.Next();
        }
        catch(Exception error)
        {
            EditorApplication.update-=Advance;(execution as IDisposable)?.Dispose();execution=null;
            Debug.LogException(error);EditorApplication.Exit(1);
        }
    }
    sealed class GridInfo : ECGridTransformInfo
    {
        public override Vector2 RealCenter=>Vector2.zero;
        public override List<Pos2d> GetBodyRange()=>new List<Pos2d>{new Pos2d(0,0)};
    }
    sealed class Grid : ECGridTransformData
    {
        public override Pos2d Pos=>new Pos2d(0,0);
        public override Direction Direction=>Direction.Right;
        public override bool FlipX=>false;
        public override ECGridTransformInfo Info {get;}=new GridInfo();
        public override Vector3 GridToPosition(Pos2d position)=>new Vector3(position.X,position.Y,0);
        public override Pos2d PositionToGrid(Vector3 position)=>new Pos2d(Mathf.RoundToInt(position.x),Mathf.RoundToInt(position.y));
        public override void AddPosUpdatedReceiver(IGridTransformPosUpdatedEventReceiver receiver){}
        public override void RemovePosUpdatedReceiver(IGridTransformPosUpdatedEventReceiver receiver){}
    }
    sealed class ActionState : ActionComponentData
    {
        public override EcEntityIdentifier ApplyId=>new EcEntityIdentifier(1,1);
        public override object ComponentInfo=>null;
    }
    sealed class Data : ECViewEntityData
    {
        public bool Role;
        public Grid Grid=new Grid();
        public ActionState Action=new ActionState();
        public FightActionSkillMoveComponent Move;
        public override int ClassId=>Role?1:12103;
        public override EcEntityIdentifier Id=>new EcEntityIdentifier(1,Role?1:2);
        public override T GetComponent<T>()=>Grid is T grid?grid:Move is T move?move:Action is T action?action:default;
    }
    sealed class Lookup : IMyActionEntityLookup
    {
        public MyEntity Role;
        public MyEntity GetEntity(EcEntityIdentifier id)=>Role;
    }
    sealed class Bridge : IECViewBridge
    {
        public ECViewDriver Driver;
        public GameObject GameObject=>Driver.gameObject;
        public IServiceProvider ServiceProvider=>null;
        public CancellationToken DestroyCancellationToken=>CancellationToken.None;
        public IClientVisibilitySupporter ClientVisibilitySupporter=>null;
        public IEntityFadeAnimationBridge EntityFadeAnimationBridge=>null;
        public long StartCoroutine(IEnumerator value)=>throw new InvalidOperationException("Unexpected move coroutine");
        public void StopCoroutine(long id){}
        public T GetView<T>()where T:class,IECView=>Driver.GetView<T>();
    }
    static IEnumerator Steps()
    {
        string work=Path.GetFullPath(Path.Combine(Application.dataPath,"../.."));
        string result=Path.Combine(work,"conqueror-move-12103-result.json");File.Delete(result);
        var host=new GameObject("Native move validation");
        var roleObject=new GameObject("Role state boundary");roleObject.transform.SetParent(host.transform,false);
        var role=roleObject.AddComponent<MyEntity>();role.Entity=new Data{Role=true};
        var grid=roleObject.AddComponent<MyGridTransform>();grid.Bind();grid.OnStart(true);
        var inactive=new GameObject("Inactive native move injection");inactive.transform.SetParent(host.transform);inactive.SetActive(false);
        var prefab=Resources.Load<GameObject>("Combat/ConquerorSkillGraphs/Prefabs/EcEntity/Fight/FightSkill/12100/12103");
        if(!prefab)throw new Exception("Current movement entity is missing");
        var instance=UnityEngine.Object.Instantiate(prefab,inactive.transform);
        foreach(var node in instance.GetComponentsInChildren<Transform>(true))
            if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)
                throw new Exception("Current movement entity has a missing script");
        var driver=instance.GetComponentInChildren<ECViewDriver>(true);
        var view=driver.GetView<ECFightActionSkillMoveView>();
        if(view==null||view.BlockPlayablePrefab)throw new Exception("Current movement view fields differ");
        var refs=new HashSet<GameObject>();view.TryGetPlayables(ref refs);
        if(refs.Count!=1||!refs.Contains(Resources.Load<GameObject>(
            "Combat/ConquerorSkillGraphs/Prefabs/EcEntity/Fight/FightSkill/12100/playable12103_move")))
            throw new Exception("Current movement lost its original track reference");
        var data=new Data{Move=new FightActionSkillMoveComponent{ClassId=12103,Direction=Direction.Right,
            Path=new List<Pos2d>{new Pos2d(1,0),new Pos2d(2,0)},
            Info=new FightActionSkillMoveComponentInfo{MoveDuration=5f}}};
        data.Move.InitializeMovement(new Pos2d(0,0));instance.GetComponent<MyEntity>().Entity=data;
        using(var scope=new OfflineBattleNativePlayableScope(host.transform,null))
        {
            int started=0;scope.NativePlayableStarted+=(source,value)=>started++;
            view.MyPlayableManager=scope;view.EntityLookup=new Lookup{Role=role};view.EntitySlot=host.transform;
            ((IECView)view).Init(new Bridge{Driver=driver});((IECView)view).Load(data,false);
            int initial=Time.frameCount;while(initial==Time.frameCount)yield return null;
            float first=0;
            for(int segment=0;segment<2;segment++)
            {
                // The long supplied action clock lets the actual native track
                // reach its endpoint before the EC view advances the segment.
                for(int frame=0;frame<251;frame++){scope.Tick(.02f);scope.LateTick();yield return null;}
                if(Math.Abs(roleObject.transform.localPosition.x-(segment+1))>.03f)
                    throw new Exception("Native move track did not reach authored endpoint "+(segment+1)+": "+roleObject.transform.localPosition);
                if(segment==0)first=roleObject.transform.localPosition.x;
                view.Advance(5f);
            }
            if(started<4||view.BlockedPlaybackPending||!float.IsPositiveInfinity(view.RemainingMoveTime))
                throw new Exception("Current movement retained an incomplete segment");
            float second=roleObject.transform.localPosition.x;
            ((IECView)view).Unload();
            if(roleObject.transform.localPosition.sqrMagnitude>.0001f)
                throw new Exception("Current movement did not restore its shared grid position");
            int previous=started;data.Move.Path=new List<Pos2d>();data.Move.InitializeMovement(new Pos2d(0,0));
            ((IECView)view).Load(data,false);view.Advance(1f);
            if(started!=previous||view.BlockedPlaybackPending)
                throw new Exception("Empty current movement path invented a playable");
            ((IECView)view).Unload();
            File.WriteAllText(result,"{\"passed\":true,\"entity\":12103,\"segments\":2,\"startedPlayables\":"+started+
                ",\"firstX\":"+first+",\"secondX\":"+second+",\"restoredX\":"+roleObject.transform.localPosition.x+"}");
        }
        grid.OnEnd(null);UnityEngine.Object.Destroy(host);yield return null;
    }
}
