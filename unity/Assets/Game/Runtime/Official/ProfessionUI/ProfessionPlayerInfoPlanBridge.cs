using System;

namespace Zjcs.Official.ProfessionUI
{
    public interface IProfessionPlayerInfoPlanBindings
    {
        object BuildBriefInfo(IProfessionInfoPlayer player,bool online,int equipPlanRef,int treasurePlanRef);
    }
    public interface IProfessionPlayerInfoPlanDetailPanel:IProfessionPlayerInfoDetailPanel
    {
        void Init(object briefInfo,int popupScene,int skillGroupId,int explicitSkillPlanIndex);
    }
    // Typed boundaries for the original brief constructor and detail overload.
    public static class ProfessionPlayerInfoPlanBridge
    {
        public static object BuildBriefInfo(IProfessionPlayerInfoBindings bindings,IProfessionInfoPlayer player,
            bool online,int equipPlanRef,int treasurePlanRef)
        {
            if(!(bindings is IProfessionPlayerInfoPlanBindings plans))
                throw new InvalidOperationException("Bind the original explicit equipment/treasure brief-info constructor.");
            return plans.BuildBriefInfo(player,online,equipPlanRef,treasurePlanRef);
        }
        public static void Init(IProfessionPlayerInfoDetailPanel panel,object briefInfo,int popupScene,int skillGroupId,int explicitSkillPlanIndex)
        {
            if(panel is IProfessionPlayerInfoPlanDetailPanel plans)
                plans.Init(briefInfo,popupScene,skillGroupId,explicitSkillPlanIndex);
            else if(explicitSkillPlanIndex==-1)
                panel.Init(briefInfo,popupScene,skillGroupId);
            else throw new InvalidOperationException("Bind the original detail-panel overload with an explicit skill-plan index.");
        }
    }
}
