using System.Collections.Generic;

namespace Zjcs.Official.World.Map13MiniMap
{
using Object=UnityEngine.Object;
using EcEntityIdentifier=Zjcs.Official.StoryPlayables.EcEntityIdentifier;
using Zjcs.Official.World.NativeLabelUI;
using TabItem=Zjcs.Official.WorldUI.WorldTabItem;
using IGameObjectPoolItem=Zjcs.Official.ProfessionUI.IGameObjectPoolItem;
using Zjcs.Official.ProfessionUI;
public class MiniMapMarkUIFilterSetting
{
	public enum SelectionType
	{
		None,
		All,
		Free
	}

	public int Id { get; set; }

	public Dictionary<string, bool> FilterState { get; set; } = new Dictionary<string, bool>();

	public SelectionType SelectionState { get; set; }

	public static SelectionType GetSelectionType(IEnumerable<bool> selections)
	{
		bool anySelected = false;
		bool anyUnselected = false;
		foreach (bool selected in selections)
		{
			if (selected) anySelected = true;
			else anyUnselected = true;
			if (anySelected && anyUnselected) return SelectionType.Free;
		}
		return anyUnselected ? SelectionType.None : SelectionType.All;
	}

	public static bool GetSelection(IDictionary<string, bool> saved, string markName, bool resourceLayer)
	{
		if (saved.TryGetValue(markName, out bool selected)) return selected;
		if (resourceLayer) return false;
		saved.Add(markName, true);
		return true;
	}
}

}
