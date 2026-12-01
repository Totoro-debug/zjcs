namespace Zjcs.Official.HomeTaskHonorUI
{
using Object = UnityEngine.Object;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.ProfessionUI;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using HonorTitleItemProvider = Zjcs.Official.TeamUI.HonorTitleItemProvider;
using AppendAppearanceInfo = HomeTaskHonorTitleInfo;
using CultureNumberArg = Zjcs.Official.World.NativeLabelUI.Framework.CultureNumberArg;
using System.Collections.Generic;
using UnityEngine;

public class TaskPartialListForHonorTitleTask : TaskPartialList<TaskListTitleItem, TaskListLiteItemForHonorTitleTask>
{
	protected override void SortSources(List<PlayerTask> sources)
	{
		sources.Sort((PlayerTask a, PlayerTask b) => Services.CompareTasks(a, b));
	}

	public override void ProvideData(Transform transform, int index)
	{
		if (mRefreshInfo.TryGetValue(index, out var value))
		{
			((Component)transform).GetComponent<TaskListLiteItemForHonorTitleTask>().SetIsLeft(index % 2 == 0);
			value.ProvideFunc(transform, index);
		}
	}
}

}
