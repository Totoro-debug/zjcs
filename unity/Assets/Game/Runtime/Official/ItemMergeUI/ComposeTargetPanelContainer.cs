// Complete original merge controller; application services explicitly supplied.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemMerge;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.ItemFilterListUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using Object = UnityEngine.Object;
namespace Zjcs.Official.ItemMergeUI {

public class ComposeTargetPanelContainer : MonoBehaviour
{
	public Transform Slot;

	private List<ComposeTargetPanelListItem> mComposeTargetPanelListItems = new List<ComposeTargetPanelListItem>();

	private GameObjectPool<ComposeTargetPanelListItem> mPool;

	public void Init(GameObjectPool<ComposeTargetPanelListItem> pool)
	{
		mPool = pool;
		Clear();
	}

	private void OnDisable()
	{
		Clear();
	}

	public void AddItem(ComposeTargetPanelListItem listItem)
	{
		mComposeTargetPanelListItems.Add(listItem);
	}

	public void Clear()
	{
		foreach (ComposeTargetPanelListItem mComposeTargetPanelListItem in mComposeTargetPanelListItems)
		{
			mPool.Return(mComposeTargetPanelListItem);
		}
		mComposeTargetPanelListItems.Clear();
	}
}

}
