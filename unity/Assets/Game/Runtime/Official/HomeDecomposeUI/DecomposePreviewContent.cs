// Fixed official source current source; original furnace decompose controller.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using UnityEngine.Serialization;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using PlayerItemDataWrap = Zjcs.Official.HomeDecomposeUI.HomeDecomposeItemData;
using Player = Zjcs.Official.HomeDecomposeUI.IHomeDecomposePlayer;
using ItemInfo = Zjcs.Official.HomeDecomposeUI.IHomeDecomposeItemInfo;
using DecomposeItemComparer = Zjcs.Official.HomeDecomposeUI.IHomeDecomposeItemComparer;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using EquipPos = System.Int32;
using PlayerItemStatus = System.Int32;
using Rank = System.Int32;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeDecomposeUI {

[Serializable]
public class DecomposePreviewContent : MonoBehaviour
{
    private IHomeDecomposeViewServices services;
    private IHomeDecomposeViewServices Services => services ?? throw new InvalidOperationException("Bind the original decompose owner before activation.");
    public void Configure(IHomeDecomposeViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original decompose owner while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	public readonly struct SortKey : IComparable<SortKey>
	{
		private readonly IHomeDecomposeViewServices services;
        public int ClassId { get; }

		public SortKey(int classId, IHomeDecomposeViewServices owner)
		{
			ClassId = classId; services = owner;
		}

		public int CompareTo(SortKey other)
		{

			ItemInfo itemInfo = services.GetItemInfo(ClassId);
			ItemInfo itemInfo2 = services.GetItemInfo(other.ClassId);
			if (itemInfo.ItemType != itemInfo2.ItemType)
			{
				return itemInfo.ItemType.CompareTo(itemInfo2.ItemType);
			}
			if (itemInfo.Quality != itemInfo2.Quality)
			{
				return itemInfo2.Quality.CompareTo(itemInfo.Quality);
			}
			return ClassId.CompareTo(other.ClassId);
		}

		public override bool Equals(object obj)
		{
			if (obj is SortKey sortKey)
			{
				return ClassId == sortKey.ClassId;
			}
			return false;
		}

		public override int GetHashCode()
		{
			return HashCode.Combine<int>(ClassId);
		}

		public static bool operator ==(SortKey left, SortKey right)
		{
			return left.Equals(right);
		}

		public static bool operator !=(SortKey left, SortKey right)
		{
			return !(left == right);
		}

		public static bool operator <(SortKey left, SortKey right)
		{
			return left.CompareTo(right) < 0;
		}

		public static bool operator <=(SortKey left, SortKey right)
		{
			return left.CompareTo(right) <= 0;
		}

		public static bool operator >(SortKey left, SortKey right)
		{
			return left.CompareTo(right) > 0;
		}

		public static bool operator >=(SortKey left, SortKey right)
		{
			return left.CompareTo(right) >= 0;
		}
	}

	[SerializeField]
	private WorldStateSwitcher<bool> mShowSwitcher;

	[SerializeField]
	private List<GameObject> mController;

	private SortedList<SortKey, long> mItemToAmount = new SortedList<SortKey, long>();

	private void OnEnable()
	{
		Refresh();
	}

	private void OnDisable()
	{
	}

	public void SetPreviewData(IEnumerable<PlayerItemDataWrap> items)
	{
		mItemToAmount.Clear();
		foreach (KeyValuePair<int, long> item in Services.GetPieceGroupSplitAward(items))
		{
			SortKey key = new SortKey(item.Key, Services);
			if (mItemToAmount.TryGetValue(key, out var value))
			{
				mItemToAmount[key] = value + item.Value;
			}
			else
			{
				mItemToAmount.Add(key, item.Value);
			}
		}
		foreach (PlayerItemDataWrap item2 in items)
		{
			if (item2.Info.ItemType == ItemType.TreasurePiece)
			{
				continue;
			}
			_ = item2.Info.ClassId;
			Dictionary<int, long> recycleReward = item2.Info.RecycleReward;
			int recycleGroupCount = item2.Info.GetRecycleGroupCount();
			long num = item2.Count / recycleGroupCount;
			if (recycleReward == null)
			{
				continue;
			}
			foreach (KeyValuePair<int, long> item3 in recycleReward)
			{
				SortKey key2 = new SortKey(item3.Key, Services);
				if (mItemToAmount.TryGetValue(key2, out var value2))
				{
					mItemToAmount[key2] = value2 + item3.Value * num;
				}
				else
				{
					mItemToAmount.Add(key2, item3.Value * num);
				}
			}
		}
		Refresh();
	}

	private void Refresh()
	{
		bool flag = false;
		IDecomposePreviewContentController decomposePreviewContentController = default;
		foreach (GameObject item in mController)
		{
			if (!flag && item.TryGetComponent<IDecomposePreviewContentController>(out decomposePreviewContentController))
			{
				item.SetActive(true);
				if (decomposePreviewContentController.TryHandleItems(mItemToAmount))
				{
					flag = true;
					continue;
				}
			}
			item.SetActive(false);
		}
		mShowSwitcher.SetState(flag);
	}
}
}
