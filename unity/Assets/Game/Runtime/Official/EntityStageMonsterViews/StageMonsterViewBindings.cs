using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityWorldInput;

namespace Zjcs.Official.EntityStageMonsterViews
{
    // The list remains the actual shared List<GameMonsterInfo>. The boundary
    // does not copy or reinterpret the original stage's monster records.
    public abstract class StageBehaviourComponentData : IEntityComponentInfoSource
    {
        public abstract object Original { get; }
        public abstract object ComponentInfo { get; }
        public abstract object GetStageBehInfo(int componentIndex);
    }
    public abstract class StageBehStageComponentData : StageBehaviourComponentData, IStageBehStage
    {
        public abstract int GetStageId(int componentIndex);
        public abstract object GetMonsterList();
    }

    public interface IStageMonsterViewQueries : IWorldStageBehaviourQueries
    {
        int GetMainMonster(object originalMonsters);
    }
}
