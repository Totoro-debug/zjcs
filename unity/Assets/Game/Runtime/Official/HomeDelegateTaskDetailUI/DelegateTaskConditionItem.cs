using UnityEngine;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.HomeDelegateTaskDetailUI
{
    // Original DelegateTaskConditionItem; reuse the common task condition colors.
    public sealed class DelegateTaskConditionItem : TaskConditionItemBase
    {
        [SerializeField] WorldStateSwitcher<bool> mStateSwitcher;

        public override void Populate(ICondition condition, ICondition.DataHub dataHub)
        {
            var color = GetColor();
            var description = condition.GetDescComponent(dataHub, null, color.Item1, color.Item2);
            mText.SetKey(description.Key, description.TextProcessor, null, description.Args);
            bool state = condition.IsMet(dataHub);
            mStateSwitcher.SetState(state);
        }
    }
}
