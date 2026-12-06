using System;
using System.Reflection;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Official.EntityStageMonsterViews;
using Zjcs.Official.EntityWorldInput;

namespace Zjcs.Offline.World.NativeStageMonsterViews
{
    // Calls the one owning original world's component, parser and formula.
    public sealed class NativeStageMonsterViewBindings : IStageMonsterViewQueries
    {
        readonly MainlineSharedWorld world;
        public NativeStageMonsterViewBindings(MainlineSharedWorld world)
        { this.world = world ?? throw new ArgumentNullException(nameof(world)); }

        public void Bind(NativeMap14SharedViewEntity entity)
        {
            if (entity == null) throw new ArgumentNullException(nameof(entity));
            var original = entity.Original.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(entity.Original, new object[] { world.Assemblies.CommonType("StageBehStageComponent") });
            if (original == null) return;
            var projection = entity.GetComponent<StageBehStageComponentData>();
            if (projection == null) projection = new StageData(original);
            if (!ReferenceEquals(projection.Original, original)) throw new InvalidOperationException("Original monster stage identity differs.");
            entity.BindAdditionalComponent<StageBehStageComponentData>(projection);
            entity.BindAdditionalComponent<IStageBehStage>(projection);
        }

        object Parsers => world.Assemblies.Shared.GetType("Parsers", true).GetField("Instance").GetValue(null);
        public WorldInputStageInfo GetStageInfo(int stageId)
        {
            var parser = world.Configuration.Manager.GetParser(world.Assemblies.CommonType("StageInfoParser"));
            var info = parser.GetType().GetMethod("Get", new[] { typeof(int) }).Invoke(parser, new object[] { stageId });
            return info == null ? null : new WorldInputStageInfo { SupportTeam = (bool)NativeMap14SharedPrefabs.Get(info, "SupportTeam") };
        }
        public int GetMainMonster(object originalMonsters)
        {
            var type = world.Assemblies.CommonType("Formula");
            var formula = type.GetField("Instance", BindingFlags.Static | BindingFlags.Public)?.GetValue(null)
                ?? type.GetProperty("Instance", BindingFlags.Static | BindingFlags.Public).GetValue(null);
            return (int)formula.GetType().GetMethod("GetMainMonster").Invoke(formula, new[] { Parsers, originalMonsters });
        }

        sealed class StageData : StageBehStageComponentData
        {
            public override object Original { get; }
            public override object ComponentInfo => NativeMap14SharedPrefabs.Get(Original, "Info");
            public StageData(object original) { Original = original; }
            public override int GetStageId(int componentIndex) => (int)Call("GetStageId", componentIndex);
            public override object GetStageBehInfo(int componentIndex) => Call("GetStageBehInfo", componentIndex);
            public override object GetMonsterList() => Original.GetType().GetMethod("GetMonsterList").Invoke(Original, null);
            object Call(string name, int index) => Original.GetType().GetMethod(name, new[] { typeof(int) }).Invoke(Original, new object[] { index });
        }
    }
}
