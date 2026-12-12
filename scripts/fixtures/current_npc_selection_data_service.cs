using System;
using System.Collections.Generic;
using System.Linq;
using N = Zjcs.Official.NpcAdventureUI;
using P = Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.NpcAdventureUI
{
    // Projects the selected native level/loadout tables into the original
    // selector's brief-info boundary. No player state or qualification is changed.
    public sealed class OfflineNpcSelectionData
    {
        public sealed class Info : P.IProfessionInfoSkill
        {
            public N.NpcSelectionAssets.ItemRow Source { get; }
            public Info(N.NpcSelectionAssets.ItemRow source) { Source=source; }
            public int ClassId => Source.ClassId;
            public int ItemType => Source.ItemType;
            public int Rank => Source.Rank;
            public string Icon => Source.RawIcon;
            public string IconEffect => Source.IconEffect;
            public P.Quality Quality => (P.Quality)Source.Quality;
            public bool CanOverlap => Source.CanOverlap;
            public object GetFakeIcon() => throw new InvalidOperationException("The selected current NPC skill Sprite must be bound before display.");
        }
        public sealed class Skill : P.IProfessionItemData, P.IProfessionSkillParameter
        {
            public int Id => Info.ClassId;
            public long Count => 1;
            public P.IProfessionItemInfo Info { get; }
            public int Rank { get; }
            public int Level { get; }
            public int SkillSkinId => 0;
            readonly P.Quality quality;
            public Skill(Info info,int rank,int level,P.Quality quality)
            { Info=info;Rank=rank;Level=level;this.quality=quality; }
            public int GetRank() => Rank;
            public P.Quality GetQuality() => quality;
            public bool CanExpire() => false;
        }
        public sealed class Brief : N.PlayerBriefInfo
        {
            public int NpcClassId { get; }
            public int Level { get; }
            public int Rank { get; }
            public int Profession { get; }
            public int ProfessionDetailId { get; }
            readonly int plan;
            readonly Skill[] active,passive;
            public Brief(int id,int level,int rank,int profession,int detailId,int plan,Skill[] active,Skill[] passive)
            { NpcClassId=id;Level=level;Rank=rank;Profession=profession;ProfessionDetailId=detailId;this.plan=plan;this.active=active;this.passive=passive; }
            public P.IProfessionItemData GetActiveSkillItem(int slot,int requestedPlan) => Get(active,slot,requestedPlan);
            public P.IProfessionItemData GetPassiveSkillItem(int slot,int requestedPlan) => Get(passive,slot,requestedPlan);
            P.IProfessionItemData Get(Skill[] items,int slot,int requestedPlan)
            {
                if(requestedPlan!=plan)throw new InvalidOperationException("Bind the selected native NPC snapshot skill plan.");
                return slot>=0 && slot<items.Length ? items[slot] : null;
            }
        }
        readonly N.NpcSelectionAssets assets;
        readonly Dictionary<int,N.NpcSelectionAssets.NpcRow> npcs;
        readonly Dictionary<int,N.NpcSelectionAssets.ProfessionRow> professions;
        readonly Dictionary<int,Info> items;
        readonly Dictionary<int,N.NpcSelectionAssets.RankRow> ranks;
        public OfflineNpcSelectionData(N.NpcSelectionAssets assets)
        {
            this.assets=assets ? assets : throw new ArgumentNullException(nameof(assets));
            if(string.IsNullOrEmpty(assets.Manifest))throw new InvalidOperationException("Use current native NPC selection data.");
            npcs=assets.Npcs.ToDictionary(row=>row.Id);
            professions=assets.Professions.ToDictionary(row=>row.ClassId);
            items=assets.Items.ToDictionary(row=>row.ClassId,row=>new Info(row));
            ranks=assets.Ranks.ToDictionary(row=>row.Rank);
        }
        public Info ItemInfo(int id) => items[id];
        public N.NpcInfo NpcInfo(int id)
        {
            var row=npcs[id];return new N.NpcInfo { Id=id,TravelProfession=row.TravelProfession,
                FigureImage=row.FigureImage,SmallBgImage=row.SmallBgImage,NameKey=row.NameKey };
        }
        public P.ProfessionSkillRankDefinition SkillRank(int rank)
        {
            var row=ranks[rank];return new P.ProfessionSkillRankDefinition { Quality=(P.Quality)row.Quality,RankAddition=row.RankAddition };
        }
        public int MaxRankAddition(P.Quality quality) => ranks.Values.Where(row=>row.Quality==(int)quality).Max(row=>row.RankAddition);
        public Brief CreateBrief(int id,int level,int rank)
        {
            if(!npcs.ContainsKey(id))throw new KeyNotFoundException("Current selectable NPC is absent: "+id);
            var available=assets.Levels.Where(row=>row.ClassId==id).ToArray();
            if(available.Length==0)throw new InvalidOperationException("Current NPC level groups are absent: "+id);
            // Original GetGroupInfoByIdAndRank falls back to the highest group rank.
            int effectiveRank=available.Any(row=>row.Rank==rank) ? rank : available.Max(row=>row.Rank);
            var group=available.Where(row=>row.Rank==effectiveRank).OrderBy(row=>row.MinLevel).ToArray();
            int effectiveLevel=Math.Max(group.Min(row=>row.MinLevel),Math.Min(level,group.Max(row=>row.MaxLevel)));
            var selected=group.FirstOrDefault(row=>effectiveLevel>=row.MinLevel && effectiveLevel<=row.MaxLevel);
            if(selected==null)throw new InvalidOperationException("The original NPC level group has no row for this level.");
            var profession=professions[selected.ProfessionDetailId];
            int skillLevel=effectiveLevel+profession.SkillLevelOffset;
            return new Brief(id,effectiveLevel,effectiveRank,profession.Profession,profession.ClassId,assets.DefaultSkillPlanOfInfoPanel,
                Skills(profession.ActiveSkills,profession.ActiveSkillRanks,skillLevel),
                Skills(profession.PassiveSkills,profession.PassiveSkillRanks,skillLevel));
        }
        Skill[] Skills(int[] ids,int[] configuredRanks,int level)
        {
            if(ids.Length!=configuredRanks.Length)throw new InvalidOperationException("Native skill and rank arrays differ.");
            var result=new Skill[ids.Length];
            for(int index=0;index<ids.Length;index++)
            {
                var info=items[ids[index]];
                int rank=Math.Max(configuredRanks[index],info.Rank);
                result[index]=new Skill(info,rank,level,(P.Quality)ranks[rank].Quality);
            }
            return result;
        }
    }
}
