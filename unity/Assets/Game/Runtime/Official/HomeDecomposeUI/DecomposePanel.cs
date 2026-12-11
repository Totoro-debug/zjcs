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

public class DecomposePanel : MonoBehaviour, IWindowOperator, LoopScrollDataSource
{
    private IHomeDecomposeViewServices services;
    private IHomeDecomposeViewServices Services => services ?? throw new InvalidOperationException("Bind the original decompose owner before activation.");
    public void Configure(IHomeDecomposeViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original decompose owner while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }

	private const int kOnceDecomposeBatchLimit = 99;

	private const string kOnceDecomposeBatchLimitTipKey = "ui_once_decompose_batch_limit_key";

	[Header("EquipList")]
	public LoopVerticalScrollRect myScrollRect;

	[Header("QuickSearch")]
	public List<EquipSplitPanelDetailPanelQuickSelectItem> QuickSelecteItems;

	[Header("Others")]
	public MultiLanguageText myNumTxt;

	public Button myDecomposeBtn;

	public Toggle RetainBetterEquipToggle;

	public GameObject EmptyTipGo;

	[SerializeField]
	private DecomposePreviewContent mPreviewContent;

	public List<PlayerItemDataWrap> SplitItemList = new List<PlayerItemDataWrap>();

	public readonly Dictionary<ulong, long> SelectedItems = new Dictionary<ulong, long>();

	private readonly Dictionary<EquipSplitPanelDetailPanelQuickSelectItem.SplitType, int> mQualityCountDict = new Dictionary<EquipSplitPanelDetailPanelQuickSelectItem.SplitType, int>();

	private readonly List<ulong> mBetterEquipItemIndexList = new List<ulong>();

	private readonly Dictionary<EquipSplitPanelDetailPanelQuickSelectItem.SplitType, List<ulong>> mQuality2IndexListDict = new Dictionary<EquipSplitPanelDetailPanelQuickSelectItem.SplitType, List<ulong>>();

	private readonly Dictionary<EquipSplitPanelDetailPanelQuickSelectItem.SplitType, HashSet<ulong>> mQuality2LockedEquipDict = new Dictionary<EquipSplitPanelDetailPanelQuickSelectItem.SplitType, HashSet<ulong>>();

	private readonly List<IDisposable> mConditionRegistrationList = new List<IDisposable>();

	private HashSet<EquipSplitPanelDetailPanelQuickSelectItem.SplitType> mSplitTypes = new HashSet<EquipSplitPanelDetailPanelQuickSelectItem.SplitType>();

	private Action<PlayerItemDataWrap, bool> mOnToggleValueChanged;

	private Func<bool> mCheckSelectOverflowAndNotify;

	private Rank mJumpRank;

	private int mAllOtherCount;

	public GameObject Operator => ((Component)this).gameObject;

	public DecomposeItemComparer ItemComparer { get; private set; }

	private void Awake()
	{
		if (mCheckSelectOverflowAndNotify == null)
		{
			mCheckSelectOverflowAndNotify = CheckSelectOverflowAndNotify;
		}
		if (mOnToggleValueChanged == null)
		{
			mOnToggleValueChanged = OnToggleValueChanged;
		}
		RefreshQuickSelectItems();
		((UnityEvent)myDecomposeBtn.onClick).AddListener((UnityAction)OnDecomposeEquips);
		((UnityEvent<bool>)(object)RetainBetterEquipToggle.onValueChanged).AddListener((UnityAction<bool>)OnRetainBetterEquipToggleValueChanged);
	}

	private void BeginRefresh()
	{
		RetainBetterEquipToggle.isOn = true;
		RefreshEquips();
	}

	private void OnEnable()
	{
		Services.Player.OnEquipLockedUpdate += MainPlayer_OnEquipLockedUpdate;
		Services.Player.OnEquipUpdate += MainPlayer_OnEquipUpdate;
		Services.Player.OnItemStatusChanged += MainPlayer_OnItemStatusChanged;
        foreach (var condition in Services.SplitFunctionConditions)
            mConditionRegistrationList.Add(Services.SubscribeCondition(condition, RefreshQuickSelectItems));
		RefreshQuickSelectItems();
		ItemComparer = Services.CreateComparer(Services.Player);
		BeginRefresh();
	}

	private void OnDisable()
	{
		myScrollRect.ClearCells();
		SelectedItems.Clear();
		foreach (EquipSplitPanelDetailPanelQuickSelectItem quickSelecteItem in QuickSelecteItems)
		{
			quickSelecteItem.Clear();
		}
		foreach (IDisposable mConditionRegistration in mConditionRegistrationList)
		{
			mConditionRegistration.Dispose();
		}
		mConditionRegistrationList.Clear();
		if (Services.Player != null)
		{
			Services.Player.OnEquipLockedUpdate -= MainPlayer_OnEquipLockedUpdate;
			Services.Player.OnEquipUpdate -= MainPlayer_OnEquipUpdate;
			Services.Player.OnItemStatusChanged -= MainPlayer_OnItemStatusChanged;
		}
	}

	private void MainPlayer_OnEquipUpdate(EquipPos pos, ulong index, ulong toItemIndex)
	{
		PlayerItemDataWrap item = Services.Player.GetItem(toItemIndex);
		if (item != null)
		{
			PublicUnselectEquip(GetSplitType(item), toItemIndex);
		}
		RefreshEquips(isClearSelectEquips: false);
	}

	private void MainPlayer_OnItemStatusChanged(PlayerItemDataWrap itemData, PlayerItemStatus itemStatus)
	{
		EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType = GetSplitType(itemData);
		if (splitType != EquipSplitPanelDetailPanelQuickSelectItem.SplitType.None)
		{
			PublicUnselectEquip(splitType, itemData.ItemIndex);
			RefreshEquips(isClearSelectEquips: false);
		}
	}

	private EquipSplitPanelDetailPanelQuickSelectItem.SplitType GetSplitType(PlayerItemDataWrap itemData)
	{
		Quality quality = itemData.GetQuality();
		if (Services.EquipTypes.Contains(itemData.Info.ItemType))
		{
			return (EquipSplitPanelDetailPanelQuickSelectItem.SplitType)quality;
		}
		return itemData.Info.ItemType switch
		{
			ItemType.PetPiece => EquipSplitPanelDetailPanelQuickSelectItem.SplitType.PetPiece,
			ItemType.TreasurePiece => EquipSplitPanelDetailPanelQuickSelectItem.SplitType.TreasurePiece,
			ItemType.PetAbilityFood => EquipSplitPanelDetailPanelQuickSelectItem.SplitType.PetAbilityFood,
			_ => EquipSplitPanelDetailPanelQuickSelectItem.SplitType.None,
		};
	}

	private void MainPlayer_OnEquipLockedUpdate(ulong arg1, bool arg2)
	{
		PlayerItemDataWrap item = Services.Player.GetItem(arg1);
		EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType = GetSplitType(item);
		if (arg2)
		{
			HomeDecomposeCollections.AddToDictCollection(mQuality2LockedEquipDict, splitType, arg1);
		}
		else
		{
			HomeDecomposeCollections.RemoveFromDictCollection(mQuality2LockedEquipDict, splitType, arg1);
		}
		RefreshQuickItems();
	}

	private void OnDecomposeEquips()
	{
		if (SelectedItems.Count == 0)
		{
			Services.Broadcast("EquipSplitPanel.materials_empty");
			return;
		}
		Dictionary<ulong, long> splitItems = SelectedItems.Where((KeyValuePair<ulong, long> it) =>
		{
			PlayerItemDataWrap item = Services.Player.GetItem(it.Key);
			return item != null && item.Count > 0;
		}).ToDictionary((KeyValuePair<ulong, long> pair) => pair.Key, (KeyValuePair<ulong, long> pair) => pair.Value);
		if (!Services.CheckTreasurePieceCountValid(Services.Player, splitItems, out var groupCount, out var itemId))
		{
			Services.Broadcast("ui_text_treasure_split_count_tip", groupCount, Services.GetItemName(itemId));
			return;
		}
		Player player = Services.Player;
		if (SelectedItems.Any((KeyValuePair<ulong, long> x) => player.GetItem(x.Key).Info.ItemType == ItemType.CommonEquipPiece))
		{
			Services.Confirm("ui_decomposepanel_equip_piece_tip", DecomposeEquip);
		}
		else
		{
			DecomposeEquip();
		}
	}

	private void DecomposeEquip()
	{
		Dictionary<ulong, long> dictionary = SelectedItems.Where((KeyValuePair<ulong, long> it) =>
		{
			PlayerItemDataWrap item = Services.Player.GetItem(it.Key);
			return item != null && item.Count > 0;
		}).ToDictionary((KeyValuePair<ulong, long> pair) => pair.Key, (KeyValuePair<ulong, long> pair) => pair.Value);
		if (dictionary.Count != SelectedItems.Count)
		{
			foreach (ulong key in SelectedItems.Keys)
			{
				if (!dictionary.TryGetValue(key, out var _))
				{
                    Services.ReportInvalidIndex(key);
				}
			}
		}
        Services.Decompose(dictionary, () =>
        {
            SelectedItems.Clear();
            RefreshEquips();
        });
	}

	private bool IsEquipment(EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType)
	{
		return splitType switch
		{
			EquipSplitPanelDetailPanelQuickSelectItem.SplitType.WhiteEquip => true,
			EquipSplitPanelDetailPanelQuickSelectItem.SplitType.BlueEquip => true,
			EquipSplitPanelDetailPanelQuickSelectItem.SplitType.PurpleEquip => true,
			EquipSplitPanelDetailPanelQuickSelectItem.SplitType.OrangeEquip => true,
			EquipSplitPanelDetailPanelQuickSelectItem.SplitType.GoldEquip => true,
			EquipSplitPanelDetailPanelQuickSelectItem.SplitType.RedEquip => true,
			EquipSplitPanelDetailPanelQuickSelectItem.SplitType.RainbowEquip => true,
			_ => false,
		};
	}

	private void RefreshQuickSelectItems()
	{
		foreach (EquipSplitPanelDetailPanelQuickSelectItem quickSelecteItem in QuickSelecteItems)
		{
			bool flag = IsEquipment(quickSelecteItem.QuickSelectSplitType);
			if ((flag && Services.Player.IsFunctionLimit((int)quickSelecteItem.QuickSelectSplitType)) || (!flag && !mSplitTypes.Contains(quickSelecteItem.QuickSelectSplitType)))
			{
				((Component)quickSelecteItem).gameObject.SetActive(false);
				continue;
			}
			((Component)quickSelecteItem).gameObject.SetActive(true);
			quickSelecteItem.OnClickQuickSelect = OnClickQuickSelect;
			mQualityCountDict[quickSelecteItem.QuickSelectSplitType] = 0;
		}
	}

	private EquipSplitPanelSelectedType OnClickQuickSelect(EquipSplitPanelDetailPanelQuickSelectItem item)
	{
		EquipSplitPanelDetailPanelQuickSelectItem.SplitType quickSelectSplitType = item.QuickSelectSplitType;
		if (!mQuality2IndexListDict.TryGetValue(quickSelectSplitType, out var value))
		{
			if (item.CurrentType == EquipSplitPanelSelectedType.None)
			{
				return EquipSplitPanelSelectedType.All;
			}
			return EquipSplitPanelSelectedType.None;
		}
		EquipSplitPanelSelectedType result = QuickSelect(item.CurrentType, quickSelectSplitType, value);
		UpdateNum();
		myScrollRect.RefreshCells();
		return result;
	}

	private EquipSplitPanelSelectedType QuickSelect(EquipSplitPanelSelectedType currentType, EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType, List<ulong> indexList)
	{
		if (currentType == EquipSplitPanelSelectedType.Part)
		{
			currentType = ((SelectedItems.Count >= 99) ? EquipSplitPanelSelectedType.All : EquipSplitPanelSelectedType.None);
		}
		return currentType switch
		{
			EquipSplitPanelSelectedType.None => QuickSelectAll(currentType, splitType, indexList),
			EquipSplitPanelSelectedType.All => QuickSelectCancel(splitType),
			_ => currentType,
		};
	}

	private EquipSplitPanelSelectedType QuickSelectAll(EquipSplitPanelSelectedType currentType, EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType, List<ulong> indexList)
	{
		if (CheckSelectOverflowAndNotify())
		{
			return currentType;
		}
		long num = 0L;
		for (int i = 0; i < indexList.Count; i++)
		{
			ulong num2 = indexList[i];
			PlayerItemDataWrap item = Services.Player.GetItem(num2);
			if (GetSplitType(item) == EquipSplitPanelDetailPanelQuickSelectItem.SplitType.None)
			{
				continue;
			}
			bool flag = Services.EquipTypes.Contains(item.Info.ItemType);
			if (!flag || !IsFilterBetterEquip(num2))
			{
				SelectEquip(splitType, num2);
				if (SelectedItems.ContainsKey(num2) || (flag && Services.Player.IsEquipLocked(num2)))
				{
					num++;
				}
				if (CheckSelectOverflowAndNotify())
				{
					return EquipSplitPanelSelectedType.Part;
				}
			}
		}
		if (num < indexList.Count)
		{
			return EquipSplitPanelSelectedType.Part;
		}
		return EquipSplitPanelSelectedType.All;
	}

	private EquipSplitPanelSelectedType QuickSelectCancel(EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType)
	{
		foreach (ulong item2 in new List<ulong>(SelectedItems.Keys))
		{
			PlayerItemDataWrap item = Services.Player.GetItem(item2);
			EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType2 = GetSplitType(item);
			if (splitType2 != EquipSplitPanelDetailPanelQuickSelectItem.SplitType.None && splitType2 == splitType)
			{
				UnselectEquip(splitType, item2);
			}
		}
		return EquipSplitPanelSelectedType.None;
	}

	public bool CheckSelectOverflowAndNotify()
	{
		if (SelectedItems.Count >= 99)
		{
			Services.Broadcast("ui_once_decompose_batch_limit_key", 99);
			return true;
		}
		return false;
	}

	private void RefreshEquips(bool isClearSelectEquips = true)
	{
		IReadOnlyCollection<PlayerItemDataWrap> readOnlyCollection = Services.Player.FindItemsByType(Services.SplitItemTypes);
		mSplitTypes.Clear();
		SplitItemList.Clear();
		mAllOtherCount = 0;
		foreach (PlayerItemDataWrap item in readOnlyCollection)
		{
			if (GetItemCanSplitCount(item) > 0 && IsItemDataSplitValid(item))
			{
				EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType = GetSplitType(item);
				if (splitType == EquipSplitPanelDetailPanelQuickSelectItem.SplitType.None)
				{
					mAllOtherCount++;
				}
				SplitItemList.Add(item);
				mSplitTypes.Add(splitType);
			}
		}
		RefreshQuickSelectItems();
		ItemComparer.ClearEquiptScoreCache();
		SplitItemList.Sort(ItemComparer.DecomposeComparer);
		RefreshBetterEquipItems();
		RefreshQucikSelectEquipItems(SplitItemList);
		RefreshQuickItems();
		UpdateNum();
		myScrollRect.ClearCells();
		myScrollRect.dataSource = this;
		myScrollRect.totalCount = SplitItemList.Count;
		myScrollRect.RefillCells();
		TryShowEmptyTips();
		if (isClearSelectEquips)
		{
			ClearSelectEquips();
		}
	}

	public void RefreshBetterEquipItems()
	{
		mBetterEquipItemIndexList.Clear();
		if (!RetainBetterEquipToggle.isOn)
		{
			return;
		}
		Player mainPlayer = Services.Player;
		foreach (PlayerItemDataWrap item in mainPlayer.FindItemsByType(Services.EquipTypes))
		{
			if (!mainPlayer.IsEquipWorn(item.ItemIndex) && mainPlayer.IsBetterEquipItem(item, ItemComparer, out var _))
			{
				mBetterEquipItemIndexList.Add(item.ItemIndex);
			}
		}
	}

	public void RefreshQucikSelectEquipItems(List<PlayerItemDataWrap> equips)
	{
		mQuality2IndexListDict.Clear();
		mQuality2LockedEquipDict.Clear();
		foreach (PlayerItemDataWrap equip in equips)
		{
			EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType = GetSplitType(equip);
			if (splitType == EquipSplitPanelDetailPanelQuickSelectItem.SplitType.None)
			{
				continue;
			}
			bool flag = Services.EquipTypes.Contains(equip.Info.ItemType);
			if (!flag || !IsFilterBetterEquip(equip.ItemIndex))
			{
				HomeDecomposeCollections.AddToDictCollection(mQuality2IndexListDict, splitType, equip.ItemIndex);
				if (flag && Services.Player.IsEquipLocked(equip.ItemIndex))
				{
					HomeDecomposeCollections.AddToDictCollection(mQuality2LockedEquipDict, splitType, equip.ItemIndex);
				}
			}
		}
	}

	private void TryShowEmptyTips()
	{
		EmptyTipGo.SetActive(SplitItemList.Count <= 0);
	}

	public void PublicSelectEquip(EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType, ulong index)
	{
		if (!SelectedItems.ContainsKey(index) && !CheckSelectOverflowAndNotify())
		{
			SelectEquip(splitType, index);
			UpdateNum();
			RefreshQuickItems();
		}
	}

	public void PublicUnselectEquip(EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType, ulong index)
	{
		UnselectEquip(splitType, index);
		UpdateNum();
		RefreshQuickItems();
	}

	private void SelectEquip(EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType, ulong index)
	{
		PlayerItemDataWrap item = Services.Player.GetItem(index);
		if (splitType == EquipSplitPanelDetailPanelQuickSelectItem.SplitType.None)
		{
			SelectedItems[index] = GetItemCanSplitCount(item);
			return;
		}
		bool flag = Services.EquipTypes.Contains(item.Info.ItemType);
		if ((!flag || !Services.Player.IsEquipLocked(index)) && !SelectedItems.ContainsKey(index))
		{
			SelectedItems.Add(index, flag ? 1 : GetItemCanSplitCount(item));
			mQualityCountDict[splitType]++;
		}
	}

	public long GetItemCanSplitCount(PlayerItemDataWrap itemData) => Services.GetFinallyCanSplitCount(itemData);

	public bool IsItemDataSplitValid(PlayerItemDataWrap itemData) => Services.CheckCanShow(itemData, Services.GetFinallyCanSplitCount(itemData), out _);

	private void UnselectEquip(EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType, ulong index)
	{
		if (SelectedItems.ContainsKey(index))
		{
			if (splitType == EquipSplitPanelDetailPanelQuickSelectItem.SplitType.None)
			{
				SelectedItems.Remove(index);
				return;
			}
			SelectedItems.Remove(index);
			mQualityCountDict[splitType]--;
		}
	}

	private void ClearSelectEquips()
	{
		SelectedItems.Clear();
		foreach (EquipSplitPanelDetailPanelQuickSelectItem quickSelecteItem in QuickSelecteItems)
		{
			mQualityCountDict[quickSelecteItem.QuickSelectSplitType] = 0;
		}
		UpdateNum();
		RefreshQuickItems();
	}

	private void RefreshQuickItems()
	{
		foreach (EquipSplitPanelDetailPanelQuickSelectItem quickSelecteItem in QuickSelecteItems)
		{
			mQualityCountDict.TryGetValue(quickSelecteItem.QuickSelectSplitType, out var value);
			mQuality2IndexListDict.TryGetValue(quickSelecteItem.QuickSelectSplitType, out var value2);
			mQuality2LockedEquipDict.TryGetValue(quickSelecteItem.QuickSelectSplitType, out var value3);
			int num = value2?.Count ?? 0;
			int num2 = value3?.Count ?? 0;
			quickSelecteItem.Init(value, num - num2);
		}
	}

	private void UpdateNum()
	{
		int num = 0;
		foreach (ulong key in SelectedItems.Keys)
		{
			PlayerItemDataWrap item = Services.Player.GetItem(key);
			EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType = GetSplitType(item);
			if (item != null && splitType != EquipSplitPanelDetailPanelQuickSelectItem.SplitType.None)
			{
				num++;
			}
		}
		myNumTxt.Format(num, SplitItemList.Count - mAllOtherCount);
		RefreshPreview();
	}

	private void RefreshPreview()
	{
		mPreviewContent.SetPreviewData(GetSelectedItems(SelectedItems));
		IEnumerable<PlayerItemDataWrap> GetSelectedItems(Dictionary<ulong, long> selected)
		{
			Player player = Services.Player;
			foreach (KeyValuePair<ulong, long> item2 in selected)
			{
				PlayerItemDataWrap item = player.GetItem(item2.Key);
				if (item != null)
				{
					PlayerItemDataWrap playerItemDataWrap = item.CloneWrapForAnother();
					playerItemDataWrap.SetCount(GetItemCanSplitCount(playerItemDataWrap));
					yield return playerItemDataWrap;
				}
			}
		}
	}

	public bool IsFilterBetterEquip(ulong index)
	{
		if (!RetainBetterEquipToggle.isOn)
		{
			return false;
		}
		if (!mBetterEquipItemIndexList.Contains(index))
		{
			return false;
		}
		return true;
	}

	private void OnRetainBetterEquipToggleValueChanged(bool isOn)
	{
		RefreshBetterEquipItems();
		RefreshQucikSelectEquipItems(SplitItemList);
		RefreshQuickItems();
	}

	public void ProvideData(Transform transform, int idx)
	{
		DecomposePanelListItem component = ((Component)transform).GetComponent<DecomposePanelListItem>();
		PlayerItemDataWrap playerItemDataWrap = SplitItemList[idx].CloneWrapForAnother();
		playerItemDataWrap.SetCount(GetItemCanSplitCount(playerItemDataWrap));
		component.Init(playerItemDataWrap, SelectedItems.ContainsKey(playerItemDataWrap.ItemIndex), mOnToggleValueChanged, mCheckSelectOverflowAndNotify);
	}

	private void OnToggleValueChanged(PlayerItemDataWrap itemData, bool isOn)
	{
		EquipSplitPanelDetailPanelQuickSelectItem.SplitType splitType = GetSplitType(itemData);
		if (isOn)
		{
			PublicSelectEquip(splitType, itemData.ItemIndex);
		}
		else
		{
			PublicUnselectEquip(splitType, itemData.ItemIndex);
		}
	}
}
}
