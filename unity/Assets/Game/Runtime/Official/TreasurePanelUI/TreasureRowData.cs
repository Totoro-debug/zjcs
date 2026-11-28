using System.Collections.Generic;

namespace Zjcs.Official.TreasurePanelUI
{

public class TreasureRowData
{
	public static readonly int kCountPerRow = 5;

	public string TitleKey;

	public bool IsPieces;

	public List<int> Treasures = new List<int>(kCountPerRow);
}

}
