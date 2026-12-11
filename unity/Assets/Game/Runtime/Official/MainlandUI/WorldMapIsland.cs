// Fixed source current source; source math, serialized fields and update order retained.
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Object = UnityEngine.Object;
namespace Zjcs.Official.MainlandUI
{
public class WorldMapIsland : MonoBehaviour
{
	public IMainlandMapServices Services { get; set; }
	[SerializeField]
	private WorldMapBase mWorldMapBase;

	[SerializeField]
	private Image mFogMapImage;

	[SerializeField]
	private float mFogMapFadeOutDuration;

	private void OnEnable()
	{
		Services.WorldMapActivated += OnWorldMapActived;
		Refresh(immediatly: true);
	}

	private void OnDisable()
	{
		if (Services.PlayerAvailable)
		{
			Services.WorldMapActivated -= OnWorldMapActived;
		}
	}

	private void OnWorldMapActived(int mapClassId)
	{
		if (ContainsIslandMap(mapClassId))
		{
			Refresh();
		}
	}

	private void Refresh(bool immediatly = false)
	{








		if (!IsAllUnlocked())
		{
			((Graphic)mFogMapImage).color = new Color(((Graphic)mFogMapImage).color.r, ((Graphic)mFogMapImage).color.g, ((Graphic)mFogMapImage).color.b, 1f);
		}
		else if (!immediatly)
		{
			((Graphic)mFogMapImage).CrossFadeAlpha(0f, mFogMapFadeOutDuration, false);
		}
		else
		{
			((Graphic)mFogMapImage).color = new Color(((Graphic)mFogMapImage).color.r, ((Graphic)mFogMapImage).color.g, ((Graphic)mFogMapImage).color.b, 0f);
		}
	}

	private bool ContainsIslandMap(int mapClassId)
	{
		MapSelectPanelItem mapSelectPanelItem;
		return mWorldMapBase.TryGetMapSelectPanelItem(mapClassId, out mapSelectPanelItem);
	}

	private bool IsAllUnlocked()
	{
		foreach (KeyValuePair<int, MapSelectPanelItem> item in mWorldMapBase.ForeachIslandMapItems())
		{
			if (!Services.IsMapAccessible(item.Key))
			{
				return false;
			}
		}
		return true;
	}
}
}
