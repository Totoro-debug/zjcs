// Original treasure list controller; explicit local player and factory ports.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureDetailUI;
namespace Zjcs.Official.TreasurePanelUI
{
using System.Collections.Generic;

using UnityEngine;

public class ItemIconTreasurePiecePanel : ItemIconTreasurePiece
{
	public List<Sprite> QualityBgImages;

	public ItemIconTreasureQualityEffect QualityEffect;

	public override void UpdateQualityImage(Quality quality)
	{
		if ((bool)QualityImg)
		{
			if (quality < Quality.None || (int)quality >= QualityBgImages.Count)
			{
				return;
			}
			QualityImg.sprite = QualityBgImages[(int)quality];
		}
		QualityEffect.SetState(quality);
	}
}

}
