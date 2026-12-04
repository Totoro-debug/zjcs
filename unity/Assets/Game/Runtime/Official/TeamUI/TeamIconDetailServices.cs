using System.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.TeamUI
{
    // Additional original PlayerIconOther calls, including explicit battle-plan
    // references. A host must bind these before using the corresponding branch.
    public interface ITeamIconDetailServices
    {
        IProfessionInfoTarget CreatePlayerTarget(long playerId);
        Task<object> GetPlayerBriefInfo(long playerId,int equipPlanRef,int treasurePlanRef);
        void PopupPlayer(Component owner,object briefInfo,int popupScene,int skillGroup,int explicitSkillPlanIndex);
    }
}
