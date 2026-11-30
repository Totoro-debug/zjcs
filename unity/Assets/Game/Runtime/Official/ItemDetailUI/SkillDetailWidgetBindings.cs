using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Pos2d=Zjcs.Official.World.NativeTerrain.Common.Pos2d;

namespace Zjcs.Official.ItemDetailUI
{
    public sealed class SkillDetailWidgetInfo
    {
        public int ClassId;
        public List<ESkillTag> Tags;
    }
    public sealed class SkillDetailRangeData
    {
        public int ShowDiameterSize;
        public Pos2d ShowRangeCenterOffset;
        public Pos2d[] RangeArray;
        public int[] TypeArray;
    }
    public interface ISkillDetailWidgetBindings
    {
        SkillDetailWidgetInfo Skill(int id);
        bool TryGetRangeData(int id,out SkillDetailRangeData range);
        string SkillTagKey(ESkillTag tag);
        void DestroyActiveChildren(Transform slot);
        SkillTagItem InstantiateTag(GameObject prefab,Transform slot);
        bool IsPreProfession(int profession,int ancestor);
        string FirstProfessionIconPath(int profession);
        IProfessionAssetOperation<Sprite> LoadSprite(string path);
    }
}
