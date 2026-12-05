using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World.MainlinePlayerState;
using Zjcs.Offline.World.NativeChatEmoji;
using Zjcs.Offline.World.NativeMap14SharedEntities;

public sealed class ChatTipPlayerValidationRunner:MonoBehaviour
{
    Exception error;float deadline;
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Begin(){if(!Application.isEditor)new GameObject("Original chat-tip Player validation").AddComponent<ChatTipPlayerValidationRunner>();}
    void OnEnable(){deadline=Time.realtimeSinceStartup+180;Application.logMessageReceived+=OnLog;}
    void OnDisable(){Application.logMessageReceived-=OnLog;}
    void OnLog(string message,string stack,LogType type){if(error==null&&(type==LogType.Error||type==LogType.Exception||type==LogType.Assert))error=new Exception(message+"\n"+stack);}
    void Update(){if(Time.realtimeSinceStartup>deadline){Debug.LogError("CHAT_TIP_PLAYER_TIMEOUT");Application.Quit(1);}}
    IEnumerator Start()
    {
        Application.runInBackground=true;AudioListener.volume=0;Application.targetFrameRate=60;
        var pending=new Stack<IEnumerator>();pending.Push(Check());
        while(pending.Count>0)
        {
            object next;
            try{if(!pending.Peek().MoveNext()){pending.Pop();continue;}next=pending.Peek().Current;}
            catch(Exception failure){Debug.LogException(failure);Application.Quit(1);yield break;}
            if(next is IEnumerator child){pending.Push(child);continue;}yield return next;
        }
        if(error==null)Debug.Log("CHAT_TIP_PLAYER_PASSED");else Debug.LogException(error);Application.Quit(error==null?0:1);
    }
    static object Get(object value,string name)=>NativeMap14SharedPrefabs.Get(value,name);
    IEnumerator Check()
    {
        using var world=new MainlineSharedWorld(Resources.Load<NativeMap14SharedAssemblyCatalog>("Map14/Native/shared-assembly-catalog"),10,20);
        var loading=world.LoadClient(_=>1,21);while(loading.MoveNext())yield return loading.Current;
        var save=new OfflineMainlineSave();save.Player.CharacterCreated=true;save.Player.CharacterName="Isolated character";save.Player.Level=1;save.Player.SubRank=1;save.Player.InitialWeaponType=201;save.Player.Wardrobe.Sex=1;save.Player.Wardrobe.Profession=1;save.Player.ProfessionLevels.Add(new OfflineProfessionLevel{Profession=1,Level=1});
        var points=((IDictionary)Get(world.Data.Placement,"MaxRegionProgressDict")).Keys.Cast<int>().ToDictionary(r=>r,_=>0);save.World.Maps.Add(new OfflineMapProgress{MapClassId=10,Regions=points.Keys.Select(r=>new OfflineRegionProgress{Region=r}).ToList()});
        var player=MainlineSharedPlayerProjection.Create(world,save,731,_=>points);world.StartClient(player,23,22);
        var parsers=world.Assemblies.Shared.GetType("Parsers",true).GetField("Instance").GetValue(null);var field=parsers.GetType().GetField("mManager",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic);NativeChatEmojiConfiguration.Load(world.Assemblies,(GConfig.ConfigManager)field.GetValue(parsers));
        yield return ChatTipChecks.Verify(world);
    }
}
