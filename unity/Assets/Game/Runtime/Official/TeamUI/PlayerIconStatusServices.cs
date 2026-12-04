using System;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.TeamUI
{
    public interface IPlayerIconLiteStatusInfo
    {
        long Id { get; }
        bool Online { get; }
        float HpPercent { get; }
        bool IsHpRecovering();
    }
    public interface IPlayerIconStatusServices
    {
        IDisposable Subscribe(long playerId,Action<IPlayerIconLiteStatusInfo> callback,bool immediatelyCall=true);
        bool IsFriend(long playerId);
        ITeamInviteFriendshipData GetFriendshipData(IProfessionInfoTarget target);
    }
}
