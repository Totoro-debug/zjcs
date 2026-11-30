using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.ItemDetailUI
{
    public interface ISkillDetailPropertyBindings
    {
        int MainPlayerSubRank {get;}
        int PlanesRank {get;}
        int MaxSkillSlotBaseLevel(int subRank);
        int SkillPanelShowOrder(ProfessionPropertyType property);
        List<SkillDetailViewPropItem> CalcSkillViewProps(int skillId,int rank,int level,int subRank,int decimalPlaces=-1);
        List<SkillDetailViewPropItem> CalcPetSkillViewProps(object petData,int skillId,int ownerSubRank);
    }
}
