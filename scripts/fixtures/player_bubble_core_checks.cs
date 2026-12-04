using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.PlayerBubbles;
using Object=UnityEngine.Object;

public sealed class PlayerBubbleCoreProbe:PlayerBubbleBase
{
    public List<string> Events;public bool FinishOnPause;
    public override void Play(){Events.Add(name+":play");base.Play();}
    public override void Stop(bool instant=false){Events.Add(name+":stop:"+instant);base.Stop(instant);if(instant)FireOnStop();}
    public override void Pause(){Events.Add(name+":pause");if(FinishOnPause)FireOnStop();}
    public void Finish()=>FireOnStop();
}
public static class PlayerBubbleCoreChecks
{
    static void Need(bool ok,string reason){if(!ok)throw new InvalidOperationException("Current player bubble core: "+reason);}
    static object Get(object owner,string name)=>owner.GetType().GetField(name,BindingFlags.NonPublic|BindingFlags.Instance).GetValue(owner);
    static PlayerBubbleBase Current(PlayerBubbleController owner)=>(PlayerBubbleBase)Get(owner,"mCurrentBubble");
    static List<PlayerBubbleBase> Queue(PlayerBubbleController owner)=>(List<PlayerBubbleBase>)Get(owner,"mBubbleList");
    public static IEnumerator Verify()
    {
        var owner=new GameObject("Original player bubble arbitration");var controller=owner.AddComponent<PlayerBubbleController>();var events=new List<string>();
        PlayerBubbleCoreProbe Bubble(string name,PlayerBubblePriority priority,bool trigger=false)
        {
            var go=new GameObject(name);go.transform.SetParent(owner.transform,false);var bubble=go.AddComponent<PlayerBubbleCoreProbe>();bubble.Events=events;
            bubble.Init(PlayerBubbleType.Behaviour,priority,trigger,owner);return bubble;
        }
        var low=Bubble("Low",PlayerBubblePriority.Low);var medium=Bubble("Medium",PlayerBubblePriority.Medium);var high=Bubble("High",PlayerBubblePriority.High);
        var lowerTrigger=Bubble("LowerTrigger",PlayerBubblePriority.Low,true);var equal=Bubble("Equal",PlayerBubblePriority.High);
        Need(controller.CanPlayBubble(PlayerBubblePriority.Low,true),"empty source controller accepts trigger bubbles");
        Need(low.Type==PlayerBubbleType.Behaviour&&low.Priority==PlayerBubblePriority.Low&&!low.Trigger&&low.AttachTarget==owner,"source Init retains type, priority, trigger and attach-target identity");
        controller.PlayBubble(low);Need(Current(controller)==low&&low.State==PlayerBubbleState.Show&&Queue(controller).SequenceEqual(new[]{low}),"first source bubble becomes current and queued");
        controller.PlayBubble(medium);Need(events.TakeLast(2).SequenceEqual(new[]{"Medium:play","Low:pause"})&&Current(controller)==medium,"higher priority starts before pausing the previous bubble");
        Need(!controller.CanPlayBubble(PlayerBubblePriority.Low,true)&&controller.CanPlayBubble(PlayerBubblePriority.Low,false),"source admission distinguishes trigger and persistent lower priority");
        controller.PlayBubble(lowerTrigger);Need(!Queue(controller).Contains(lowerTrigger)&&lowerTrigger.State==PlayerBubbleState.Show,"direct lower trigger is ignored without changing its default source enum state");
        controller.PlayBubble(high);Need(Queue(controller).SequenceEqual(new PlayerBubbleBase[]{high,medium,low}),"source queue is ordered descending by priority");
        controller.PlayBubble(equal);Need(Current(controller)==equal&&events.TakeLast(2).SequenceEqual(new[]{"Equal:play","High:pause"})&&Queue(controller)[0]==equal,"equal priority preempts and inserts before its predecessor");
        controller.StopBubble(equal,true);Need(Current(controller)==high&&events.TakeLast(2).SequenceEqual(new[]{"Equal:stop:True","High:play"}),"synchronous stop resumes the highest queued bubble");
        controller.StopBubble(low);Need(!Queue(controller).Contains(low)&&events.Contains("Low:stop:True"),"noncurrent source stop is forced instant");
        controller.StopBubble(high);Need(Current(controller)==high&&high.State==PlayerBubbleState.Hide&&events.Last()=="High:stop:False","noninstant current stop waits for the bubble's completion callback");
        controller.PlayBubble(equal);Need(events.TakeLast(2).SequenceEqual(new[]{"Equal:play","High:stop:True"})&&!Queue(controller).Contains(high),"preempting an already hidden current bubble stops it instantly after new playback");
        controller.StopBubble(equal,true);controller.StopBubble(medium,true);Need(Current(controller)==null&&Queue(controller).Count==0,"source stop drains the original queue");
        var pausedTrigger=Bubble("PausedTrigger",PlayerBubblePriority.Low,true);pausedTrigger.FinishOnPause=true;
        controller.PlayBubble(pausedTrigger);controller.PlayBubble(medium);
        Need(Current(controller)==medium&&!Queue(controller).Contains(pausedTrigger),"callback during pause removes the preempted trigger while keeping the new current bubble");
        controller.StopBubble(medium,true);
        var persistent=Bubble("Persistent",PlayerBubblePriority.Low);controller.PlayBubble(high);controller.PlayBubble(persistent);
        Need(events.Last()=="High:play"&&Queue(controller).SequenceEqual(new PlayerBubbleBase[]{high,persistent}),"lower persistent bubble queues without playing");
        controller.StopBubble(high,true);Need(Current(controller)==persistent&&events.Last()=="Persistent:play","queued persistent bubble starts after the active one finishes");
        controller.StopBubble(persistent,true);
        controller.PlayBubble(low);controller.PlayBubble(low);
        Need(Queue(controller).Count==2&&Current(controller)==low&&events.TakeLast(2).SequenceEqual(new[]{"Low:play","Low:pause"}),"original duplicate play preserves duplicate queue entries and self-pause order");
        controller.StopBubble(low,true);
        Need(Current(controller)==null&&Queue(controller).Count==0,"source duplicate callbacks remove both original duplicate entries");
        low.Init(PlayerBubbleType.Chat,PlayerBubblePriority.High,true,medium.gameObject);low.Play();low.Stop();
        Need(low.State==PlayerBubbleState.Hide&&low.Type==PlayerBubbleType.Chat&&low.Trigger&&low.AttachTarget==medium.gameObject,"base Stop changes state while retaining source initialization fields");
        low.OnGameObjectPoolReset();low.OnGameObjectPoolClear();
        Need(low.State==PlayerBubbleState.Hide&&low.AttachTarget==medium.gameObject,"source base pool callbacks do not invent state resets");
        controller.PlayBubble(low);int count=Queue(controller).Count;low.enabled=false;yield return null;
        Need(Queue(controller).Count==count&&Current(controller)==low,"source disabling the bubble does not add an implicit queue stop");
        controller.StopBubble(low,true);Object.Destroy(owner);yield return null;
        Debug.Log("PLAYER_BUBBLE_CORE_CHECKS_PASSED");
    }
}
