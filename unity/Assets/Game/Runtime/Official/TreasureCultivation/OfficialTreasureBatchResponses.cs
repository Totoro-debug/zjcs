using System.Collections.Generic;
namespace Zjcs.Official.TreasureCultivation
{
public static class OfficialTreasureBatchResponses
{
public static void ApplyActivation(ITreasureBatchResponsePlayer player, List<int> TreasureList)
{
List<(TreasureItem, int)> list = new List<(TreasureItem, int)>();
		foreach (int treasure in TreasureList)
		{
			TreasureItem itemById = player.GetItemById(treasure);
			if (itemById != null)
			{
				player.TreasureActivateWithoutNortify(itemById);
				player.FireOnTreasureRefresh(itemById, isNew: false);
				list.Add((itemById, 0));
			}
		}
		player.FireOnTreasureListChanged(list, TreasureOperationType.Active);
	}

public static void ApplyPromotion(ITreasureBatchResponsePlayer player, List<(int, int)> TreasureList)
{
List<(TreasureItem, int)> list = new List<(TreasureItem, int)>();
		foreach (var treasure in TreasureList)
		{
			int item = treasure.Item1;
			int item2 = treasure.Item2;
			TreasureItem itemById = player.GetItemById(item);
			if (itemById != null)
			{
				player.UpgradeTreasureStarWithoutNortify(itemById, item2);
				player.FireOnTreasureRefresh(itemById, isNew: false);
				list.Add((itemById, item2));
			}
		}
		player.FireOnTreasureListChanged(list, TreasureOperationType.Promotion);
	}
}
}
