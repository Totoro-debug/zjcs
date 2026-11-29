using System;
using System.Linq;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Official.BattleStatusPlayables;
using Zjcs.Official.EntityLifecycle;
namespace Zjcs.Presentation.Combat
{
 public sealed partial class OfficialBattleGraphCapabilityValidation
 {
  private static bool ValidateWindShieldStart => Environment.GetEnvironmentVariable("ZJCS_WIND_SHIELD_START") == "1";
  private static bool ValidateWindShieldBreak => Environment.GetEnvironmentVariable("ZJCS_WIND_SHIELD_BREAK") == "1";
  private bool windShieldView, windShieldFrame;
  private bool windShieldBroken, windShieldBurstNative;
  private int windShieldBurstFrames;
  private float windShieldBurstClock;
  private float windShieldClock;
  private static OfficialBattleGraphCapabilityValidation ConfigureWindShieldStart(FightBattleCheckpoint checkpoint)
  {
   var basis=ConfigureSwordCounterattack(checkpoint);
   // The original 10870 reaction has no player-body animation cue. Its native
   // skill/hit entities, shield End graph and 10873 movement supply the view.
   var probe=new OfficialBattleGraphCapabilityValidation(basis.catalog,basis.finisher,
    ValidateWindShieldBreak ? 10870 : 10990,ValidateWindShieldBreak ? "" : "100/skill_14") { previousCaptureFramerate=basis.previousCaptureFramerate };
   var player=checkpoint.Units.Single(unit=>unit.Id==1);
   player.Statuses.Clear();
   player.Statuses.Add(basis.catalog.CreateStatus(25006,player.Id,player.Id,9925006,25006,10513,2,20,player.SubRank,player.Properties));
   if(ValidateWindShieldBreak)
   {
    var enemy=checkpoint.Units.First(unit=>unit.Side!=player.Side);
    SetWindShieldProbeProperty(enemy,basis.catalog.PropertyType("Attack"),1000000);
    SetWindShieldProbeProperty(player,basis.catalog.PropertyType("BaseEffectRate"),10000);
    SetWindShieldProbeProperty(enemy,basis.catalog.PropertyType("BaseEffectDodge"),10000);
   }
   checkpoint.RandomSeed=13;
   return probe;
  }
  private bool ObserveWindShieldStartStep(OfficialBattleRuntimeController controller)
  {
   if(!ValidateWindShieldStart)return false;
   if(settled)
   {
    if(ValidateWindShieldBreak && !windShieldBroken)
    {
     var brokenCheckpoint=controller.Checkpoint;var brokenStep=brokenCheckpoint.Receipts.Last().Event;
     var burst=brokenStep.SkillCasts.SingleOrDefault(value=>value.ActorId==1 && value.SkillEntityId==10870);
     if(burst==null)return true;
     var source=brokenCheckpoint.Units.Single(value=>value.Id==1);
     var incoming=brokenStep.DamageEvents.Single(value=>value.TargetId==1 && value.SkillEntityId==59460);
     var hit=brokenStep.DamageEvents.Single(value=>value.SourceId==1 && value.SkillEntityId==10870);
     var push=brokenStep.Movements.Single(value=>value.UnitId==hit.TargetId && value.MoveBehaviourId==10873);
     Require(source.Hp>0 && incoming.ShieldDamage>0 && !source.Statuses.Any(value=>value.ClassId==24175)
      && burst.SkillItemId==10513 && burst.Slot<0 && hit.HitEntityId==10871 && hit.DamageEntityId==10872
      && hit.ElementType==100 && hit.Damage<0 && !hit.TrueDamage && push.Path.Count==2
      && Math.Abs(push.Path[1].X-push.Path[0].X)+Math.Abs(push.Path[1].Y-push.Path[0].Y)==1,
      "Original shield depletion did not dispatch its wind damage and one-cell knockback.");
     string saved=FightBattleCheckpointSerializer.Save(brokenCheckpoint);
     Require(FightBattleCheckpointSerializer.Save(FightBattleCheckpointSerializer.Load(saved))==saved,
      "Wind shield depletion checkpoint differs.");
     System.IO.File.WriteAllText(System.IO.Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),
      "wind-shield-break.json"),saved);
     foreach(var unit in brokenCheckpoint.Units){unit.Skills.Clear();unit.SkillState.Slots.Clear();}
     windShieldBroken=true;
     Debug.Log("[Wind shield break] Original 24175 depletion, 10870/10871/10872 wind damage, 10873 knockback and checkpoint passed.");
    }
    return true;
   }
   var cp=controller.Checkpoint; var player=cp.Units.Single(unit=>unit.Id==1);
   var step=cp.Receipts.Last().Event;
   var shield=player.Statuses.SingleOrDefault(status=>status.ClassId==24175);
   if(shield==null)return true;
   Require(shield.ShieldInitialized && shield.ShieldRemainValue>0 && shield.ApplyingSkillItemId==10513 && player.SkillState.Round==0 && step.DamageEvents.Count==0 && step.StatusViewEvents.Any(e=>e.Kind==FightBattleStatusViewEventKind.Start && e.Status.ClassId==24175),"Wind shield pre-battle state or view receipt differs.");
   string save=FightBattleCheckpointSerializer.Save(cp);
   Require(FightBattleCheckpointSerializer.Save(FightBattleCheckpointSerializer.Load(save))==save,"Wind shield checkpoint differs.");
   settled=true; Debug.Log("[Wind shield] Pre-battle shield and checkpoint passed."); return true;
  }
  private bool ObserveWindShieldStartFrame(OfficialBattleRuntimeController controller)
  {
   if(!ValidateWindShieldStart)return false;
   if(!settled)return true;
   var view=UnityEngine.Object.FindObjectsOfType<MyFightStatus>().FirstOrDefault(v=>v.GetComponent<MyEntity>()?.ClassId==24175);
   if(!windShieldView && view) {var body=controller.TryGetUnitTransform(1);Require(body && view.Context.Owner==body.gameObject,"Wind shield view lost owner.");windShieldView=true;windShieldClock=Time.time;}
   if(!windShieldView)return true;
   if(!windShieldFrame && Time.time-windShieldClock>=.35f){windShieldFrame=true;CaptureName="wind-shield-start-native";return true;}
   if(!windShieldFrame)return true;
   if(ValidateWindShieldBreak)
   {
    if(!windShieldBroken)return true;
    foreach(var skill in UnityEngine.Object.FindObjectsOfType<Zjcs.Official.BattleSkillPlayables.MyFightSkill>())
     if(skill.Component?.Entity?.ClassId==10870)
     {
      Require(skill.Source && skill.Source.transform==controller.TryGetUnitTransform(1),
       "Original wind shield burst lost its source view.");
      if(!windShieldBurstNative){windShieldBurstNative=true;windShieldBurstClock=Time.time;}
     }
    if(!windShieldBurstNative)return true;
    float[] phases={.035f,.07f,.12f,.35f};
    if(windShieldBurstFrames<phases.Length && Time.time-windShieldBurstClock>=phases[windShieldBurstFrames])
    {CaptureName="wind-shield-burst-phase-"+(++windShieldBurstFrames);return true;}
    if(windShieldBurstFrames<phases.Length)return true;
    var player=controller.Checkpoint.Units.Single(value=>value.Id==1);
    // Let the ordinary cleanup slash approach the enemy after its real push.
    player.MoveDist=3;
    SetWindShieldProbeProperty(player,catalog.PropertyType("MoveDist"),3);
    SetWindShieldProbeProperty(player,catalog.PropertyType("FixedMoveDist"),3);
   }
   if(!finisherScheduled){var player=controller.Checkpoint.Units.Single(v=>v.Id==1);player.Skills.Add(finisher);player.SkillState.Slots.Add(catalog.CreateSkillSlot(finisher,0));foreach(var prop in player.Properties.Concat(player.BaseProperties ?? player.Properties))if(prop.Id==catalog.PropertyType("Attack"))prop.Value=1000000000;finisherScheduled=true;}
   return true;
  }
  private void VerifyWindShieldStart(FightBattleCheckpoint checkpoint)
  {
   Time.captureFramerate=previousCaptureFramerate;
   Require(settled && windShieldView && windShieldFrame && checkpoint.Finished,"Wind shield native view or completed battle missing.");
   if(ValidateWindShieldBreak)
   {
    Require(windShieldBroken && windShieldBurstNative && windShieldBurstFrames==4 && nativeCasts==1,
     "Original wind shield burst, native phases or single reaction is incomplete.");
    Debug.Log("[Wind shield break] Native shield End, burst source, four phases and finished battle passed.");
   }
   Debug.Log("[Wind shield] Native view and finished battle passed.");
  }
  private static void SetWindShieldProbeProperty(FightBattleUnitState unit,int id,long value)
  {
   foreach(var list in new[]{unit.Properties,unit.BaseProperties}.Where(candidate=>candidate!=null).Distinct())
   {
    var property=list.FirstOrDefault(candidate=>candidate.Id==id);
    if(property==null)list.Add(new FightPropertyValue{Id=id,Value=value});else property.Value=value;
   }
  }
 }
}
