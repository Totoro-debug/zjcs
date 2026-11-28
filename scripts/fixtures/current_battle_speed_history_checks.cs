using System;
using System.IO;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;

public static class CurrentBattleSpeedHistoryChecks
{
    static void Require(bool value,string detail){if(!value)throw new InvalidOperationException(detail);}
    public static void Run()
    {
        string root=Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"native-speed-profile-"+Guid.NewGuid().ToString("N"));
        var slots=new ProfileSlotCatalog(root);string slot=slots.CreateSlot();
        var profile=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
        Require(!profile.Save.Player.BattleSpeed.Clicked && profile.Save.Player.BattleSpeed.MaximumMultiplier==0,"New local speed markers retain their empty initial state");
        Require(profile.ApplyCharacterMutation(p=>p.GuildName="speed-policy-sentinel").IsApplied,"Prepare an unrelated durable profile field");
        Require(OfflineBattleSpeedHistory.RecordSuccessfulSwitch(profile,1.5f).IsApplied,"A successful switch commits its actual multiplier");
        profile=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
        Require(profile.Save.Player.BattleSpeed.Clicked && profile.Save.Player.BattleSpeed.MaximumMultiplier==1.5f,"The clicked marker and actual multiplier survive reopening the profile");
        Require(profile.Save.Player.GuildName=="speed-policy-sentinel","Recording a speed leaves unrelated save fields intact");
        byte[] before=File.ReadAllBytes(slots.GetProgressPath(slot));
        Require(OfflineBattleSpeedHistory.RecordSuccessfulSwitch(profile,1f).Status==ProgressionResultStatus.Unchanged,"A lower speed never reduces the historical maximum");
        Require(Convert.ToBase64String(File.ReadAllBytes(slots.GetProgressPath(slot)))==Convert.ToBase64String(before),"Unchanged speed history avoids a save rewrite");
        Require(OfflineBattleSpeedHistory.RecordSuccessfulSwitch(profile,2f).IsApplied,"A newly used higher actual multiplier advances history");
        foreach(float invalid in new[]{float.NaN,float.PositiveInfinity,float.NegativeInfinity,0f,-1f})
        {
            bool rejected=false;
            try{OfflineBattleSpeedHistory.RecordSuccessfulSwitch(profile,invalid);}catch(ArgumentOutOfRangeException){rejected=true;}
            Require(rejected,"Invalid local history input is rejected before touching a save");
        }
        profile=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
        Require(profile.Save.Player.BattleSpeed.MaximumMultiplier==2f && profile.Save.Player.GuildName=="speed-policy-sentinel","Reopening retains the updated maximum and unrelated data");
        Debug.Log("Current local speed history passed: isolated actual profile writes, reopen, higher/lower multipliers, unchanged-file ownership and invalid-input rejection.");
    }
}
