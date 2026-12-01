// Fixed official task panel; state and window operations remain explicit host services.
using System;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
namespace Zjcs.Official.HomeTaskUI
{
using Zjcs.Official.PartnersUI;
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Threading;
using UnityEngine;
using UnityEngine.UI;

public class TaskListLiteItemForDelegateTask : BaseTaskListLiteItem, IShowSequenceItem
{
	public enum GoalType
	{
		None,
		Item,
		Monster
	}

	public enum DelegateTaskStyleType
	{
		Normal,
		HighValue,
		StarGod
	}


	public GameObject ContentGo;

	public WorldItemProgress GoalProgress;

	public Transform ItemsSlot;

	public Image MonsterIcon;

	public GameObject EnoughGo;

	public WorldStateSwitcher<GoalType> GoalStateSwitcher;

	public WorldStateSwitcher<DelegateTaskStyleType> TaskStyleSwitcher;

	public WorldStateSwitcher<bool> NpcMeetStateSwitcher;

	[SerializeField]
	private NpcFriendshipLevelShowGroup mNpcFriendshipLevelShowGroup;

	[SerializeField]
	private Image mNpcImage;

	[SerializeField]
	private Image mNpcImageDark;

	[SerializeField]
	private Image mMapImage;

	[SerializeField]
	private NpcMeetProgressItem mNpcMeetProgressItem;

	[SerializeField]
	private Animation mShowAnimation;

	private readonly List<IDisposable> mAssetHandles = new List<IDisposable>();

	private List<ItemIcon> mIconCache = new List<ItemIcon>();

	private HashSet<int> mMaterialItemIdSet = new HashSet<int>();

	private ListItemShowSequence mShowSequence;

	private IItemIconManager ItemIconManager => Services.ItemIconManager;

	private IHomeDelegateTaskRowServices DelegateServices => (IHomeDelegateTaskRowServices)Services;
    private Sprite LoadSprite(string path)
    {
        var handle = DelegateServices.LoadSprite(path);
        mAssetHandles.Add(handle);
        return handle.Result;
    }

	private void Awake()
	{

	}

	protected override void OnDestroy()
	{
		foreach (var handle in mAssetHandles) handle.Dispose();
        mAssetHandles.Clear();
		base.OnDestroy();
	}

	protected override void OnEnable()
	{
		base.OnEnable();
		Services.Player.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
	}

	protected override void OnDisable()
	{
		if (Services.Player != null)
		{
			Services.Player.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
		((MonoBehaviour)this).StopAllCoroutines();
		base.OnDisable();
	}

	private void MainPlayer_OnItemCountUpdate(PlayerItemDataWrap itemData, long preCount, AwardSourceData sourceData)
	{
		Dictionary<int, long> dictionary = MyData?.GetNeedHandInItemsDict();
		if (dictionary != null && (dictionary.ContainsKey(itemData.Info.ClassId) || IsMergeMaterialInProductDict(dictionary, itemData.Info.ClassId)))
		{
			RefreshItemIconStatus(dictionary);
			RefreshStatus();
		}
	}

	private bool IsMergeMaterialInProductDict(Dictionary<int, long> productDict, int itemId)
	{
		foreach (int key in productDict.Keys)
		{
			mMaterialItemIdSet.Clear();
			DelegateServices.GetMergeMaterialIds(key, mMaterialItemIdSet, true);
			if (mMaterialItemIdSet.Contains(itemId))
			{
				return true;
			}
		}
		return false;
	}

	public void SetListItemShowSequence(ListItemShowSequence sequence)
	{
		mShowSequence = sequence;
		if ((UnityEngine.Object)(object)mShowSequence != (UnityEngine.Object)null)
		{
			mShowSequence.AddItem(this);
		}
	}

	public void ClearListItemShowSequence()
	{
		if ((UnityEngine.Object)(object)mShowSequence != (UnityEngine.Object)null)
		{
			mShowSequence.RemoveItem(this);
		}
		mShowSequence = null;
	}

	public override void Clear()
	{
		RecycleItems();
	}

	public override void Show(PlayerTaskDataWrap task)
	{
		if (!ContentGo.activeSelf)
		{
			ContentGo.SetActive(true);
		}
		DelegateTaskStyleType taskStyle = GetTaskStyle(Services.Info(task));
		TaskStyleSwitcher.SetState(taskStyle);
		base.Show(task);
		RefreshHandInItem();
	}

	private DelegateTaskStyleType GetTaskStyle(IHomeTaskRowInfo info)
	{
		if (!info.IsHighValueTask)
		{
			return DelegateTaskStyleType.Normal;
		}
		IHomeDelegateNpcInfo npcInfo = DelegateServices.NpcInfo(info.PublishNpcId);
		if (npcInfo != null && npcInfo.IsStarGodNpc)
		{
			return DelegateTaskStyleType.StarGod;
		}
		return DelegateTaskStyleType.HighValue;
	}

	protected override void Refresh()
	{
		base.Refresh();
		ShowNpcContent();
	}

	protected override void OnJumpBtnClick()
	{
		if (GetCurrentGoalType() != GoalType.Item)
		{
			base.OnJumpBtnClick();
			return;
		}
		KeyValuePair<int, long> keyValuePair = DelegateServices.MissingHandInItems(MyData).First();
		long num = DelegateServices.CanMergeAmount(keyValuePair.Key, true);
		if (keyValuePair.Value > num)
		{
			TryBuyInTradingPost(keyValuePair.Key, keyValuePair.Value);
		}
		else
		{
			OpenAutoMergeDialog(keyValuePair.Key, keyValuePair.Value);
		}
	}

	private void OpenAutoMergeDialog(int itemId, long count)
    {
        DelegateServices.OpenAutoMergeConfirmation(itemId, count,
            () => DelegateServices.QuickMerge(itemId, count, success => { if (success) OnClickHandInBtn(); }),
            () => base.OnJumpBtnClick());
    }


	private void TryBuyInTradingPost(int itemId, long count)
    {
        if (count <= 0) { UnityEngine.Debug.LogError("购买数量不能小于等于0！"); return; }
        // Confirmed single-player policy disables real-player trade. The original
        // locked-trading branch navigates to the task source without a purchase.
        base.OnJumpBtnClick();
    }


	private void ShowMapContent(int mapClassId)
	{
		string mapUIDisplayInfo = DelegateServices.MapBackgroundPath(mapClassId);
		if (mapUIDisplayInfo != null)
		{
			mMapImage.sprite = LoadSprite(mapUIDisplayInfo);
		}
	}

	private void ShowNpcContent()
	{
		int publishNpcId = mTaskInfo.PublishNpcId;
		if (publishNpcId <= 0)
		{
			UnityEngine.Debug.LogError(string.Concat(new object[] { "TaskListLiteItemForSevenDayTask", ".", "ShowNpcContent", " -> 委托任务[", mTaskInfo.ClassId, "]配置错误，未获取到NpcId，请检查" }));
			return;
		}
		IHomeDelegateNpcInfo npcInfo = DelegateServices.NpcInfo(publishNpcId);
		mNpcImage.sprite = LoadSprite(npcInfo.FigureImage);
		mNpcImageDark.sprite = mNpcImage.sprite;
		if (DelegateServices.HasMetNpc(publishNpcId))
		{
			NpcMeetStateSwitcher.SetState(state: true);
			var byNpcClassId = DelegateServices.Npc(publishNpcId);
			if (byNpcClassId != null)
			{
				long value = DelegateServices.NpcFriendshipReward(MyData, byNpcClassId.NpcClassId);
				FriendshipShowStyle showStyle = FriendshipShowStyle.Normal;
				if (npcInfo.IsStarGodNpc)
				{
					showStyle = FriendshipShowStyle.StarGod;
				}
				mNpcFriendshipLevelShowGroup.Init(showStyle, byNpcClassId.NpcClassId, byNpcClassId.FriendshipExp, byNpcClassId.FriendshipLevel, value);
			}
		}
		else
		{
			var hasItemCanMeetCondition = DelegateServices.NpcMeetProgress(publishNpcId);
            if (hasItemCanMeetCondition.HasValue)
            {
                var (curValue, targetValue) = hasItemCanMeetCondition.Value;
				mNpcMeetProgressItem.SetProgress(curValue, targetValue);
			}
			NpcMeetStateSwitcher.SetState(state: false);
		}
	}

	protected void RefreshHandInItem()
	{
		GoalType currentGoalType = GetCurrentGoalType();
		GoalStateSwitcher.SetState(currentGoalType);
		switch (currentGoalType)
		{
		case GoalType.Item:
			PopulateItems();
			break;
		case GoalType.Monster:
			PopulateMonster();
			break;
		case GoalType.None:
			break;
		}
	}

	protected override void RefreshAward()
	{
		RefreshAwardCommon();
	}

	private GoalType GetCurrentGoalType()
    {
        return DelegateServices.GoalType(MyData);
    }

	protected void RecycleItems()
	{
		if (ItemIconManager != null)
		{
			for (int i = 0; i < mIconCache.Count; i++)
			{
				ItemIconManager.RecycleIcon(mIconCache[i]);
			}
		}
		mIconCache.Clear();
	}

	protected void PopulateItems()
	{
		RecycleItems();
		Dictionary<int, long> needHandInItemsDict = MyData.GetNeedHandInItemsDict();
		IItemIconManager itemIconManager = ItemIconManager;
		int num = -1;
		foreach (KeyValuePair<int, long> item in needHandInItemsDict)
		{
			if (num <= 0)
			{
				if (DelegateServices.TryItemSourceMap(item.Key, out int result))
                {
                    num = result;
					ShowMapContent(num);
				}
			}
			ItemIcon icon = itemIconManager.GetIcon(item.Key, ItemsSlot);
			icon.SetClickPopupInfoDialog();
			SetGoalCount(item.Key, item.Value);
			DelegateServices.SetRequireCountInfo(icon, item.Value);
            icon.SetCenterHintContent(show: true);
			mIconCache.Add(icon);
		}
	}

	protected void PopulateMonster()
	{
		int mainMonster = DelegateServices.MainMonster(MyData);
		if (mainMonster >= 0)
		{
			int firstMapClassIdByMonsterId = DelegateServices.FirstMapForMonster(mainMonster);
			if (firstMapClassIdByMonsterId > 0)
			{
				ShowMapContent(firstMapClassIdByMonsterId);
			}
			string monsterIcon = DelegateServices.MonsterIconPath(mainMonster);
			MonsterIcon.sprite = LoadSprite(monsterIcon);
			var (num, num2) = Services.Progress(MyData);
			SetGoalCount(num, num2);
			EnoughGo.SetActive(num >= num2);
		}
	}

	private void SetGoalCount(int itemClassId, long requiredCount)
	{
		long itemAmount = Services.Player.GetItemAmount(itemClassId);
		SetGoalCount(itemAmount, requiredCount);
		EnoughGo.SetActive(itemAmount >= requiredCount);
	}

	private void SetGoalCount(long ownedCount, long requiredCount)
	{
		GoalProgress.Init(ownedCount, requiredCount, WorldItemProgress.ProgressType.Require);
	}

	private void RefreshItemIconStatus(Dictionary<int, long> items)
	{
		foreach (ItemIcon item in mIconCache)
		{
			ItemInfo myInfo = item.myInfo;
			if (items.TryGetValue(myInfo.ClassId, out var value))
			{
				long itemAmount = Services.Player.GetItemAmount(myInfo.ClassId);
				item.SetAttachment(ItemIconAttachmentType.GotTip, itemAmount >= value);
                DelegateServices.SetRequireCountInfo(item, value);
				SetGoalCount(itemAmount, value);
			}
		}
	}

	protected override void OnDetailBtnClickImpl()
	{
		int publishNpcId = mTaskInfo.PublishNpcId;
		if (DelegateServices.NpcInfo(publishNpcId) == null)
		{
			UnityEngine.Debug.LogError(string.Concat(new object[] { "NpcInfoParser配置未找到该Npc id = ", publishNpcId }));
		}
		else
		{
			DelegateServices.OpenDelegateTaskDetail(MyData);
		}
	}

	protected override void OnSubmiBtnClickImpl()
	{
		MyData.Submit(Services.Player, 1L);
	}

	public void Hide()
	{
		((Component)this).gameObject.SetActive(false);
		mShowAnimation.Stop();
	}

	public void Show()
	{
		((Component)this).gameObject.SetActive(true);
		mShowAnimation.Play();
	}
}
}
