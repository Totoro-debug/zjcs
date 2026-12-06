// Selected original native pickup item; see its source receipt.
using System;
using System.Collections.Generic;
using System.Threading;
using UnityEngine;
using UnityEngine.Rendering;
using Cysharp.Threading.Tasks;
using Spine;
using Spine.Unity;
using Zjcs.Official.HomeActorSchedule;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeUI;
using Object=UnityEngine.Object;
using Random=UnityEngine.Random;
namespace Zjcs.Official.HomeRandomRewardItems
{
public class HomeRandomReward : MonoBehaviour
{
    public IHomeRandomRewardServices Services { get; set; }
	public List<HomeRandomRewardSlot> Slots;

	public Zjcs.Official.ProfessionUI.MonoDictionary<int, List<GameObject>> ItemPrefabDict;

	private readonly Dictionary<int, HomeRandomRewardItem> mItemsDic = new Dictionary<int, HomeRandomRewardItem>();

	private List<HomeRandomRewardSlotData> mSlotDataCacheList = new List<HomeRandomRewardSlotData>();

	private Action<int> mGetRandomReward;

	private readonly List<IDisposable> mDisposableBag = new List<IDisposable>();

	private void Awake()
	{
		mDisposableBag.Add(Services.SubscribeRewardGenerated(MyEventManager_OnHomeRandomReward));
		mDisposableBag.Add(Services.SubscribePostHomeChange(OnHomeChange));
		mDisposableBag.Add(Services.SubscribeEntityDataAdded(OnEntityDataAdd));
		mGetRandomReward = GetRandomReward;
		Init();
	}

	private void OnDestroy()
	{
		foreach (var subscription in mDisposableBag) subscription?.Dispose();
        mDisposableBag.Clear();
	}

	private void MyEventManager_OnHomeRandomReward(int slot)
	{
		TryInstantiateItem(slot, immediately: false);
	}

	private void OnHomeChange()
	{
		int num = default;
		HomeRandomRewardItem homeRandomRewardItem = default;
		foreach (KeyValuePair<int, HomeRandomRewardItem> item in mItemsDic)
		{
			num = item.Key; homeRandomRewardItem = item.Value;
			Object.Destroy((Object)(object)((Component)homeRandomRewardItem).gameObject);
		}
		mItemsDic.Clear();
		Init();
	}

	private void OnEntityDataAdd(HomeEntityData data)
	{
		if (data is HomeRandomRewardSlotData posBySlotData)
		{
			SetPosBySlotData(posBySlotData);
		}
	}

	private void Init()
	{
		int i = 0;
		for (int count = Slots.Count; i < count; i++)
		{
			Slots[i].Index = i;
			TryInstantiateItem(i, immediately: true);
		}
		Services.GetSlotData(mSlotDataCacheList);
		foreach (HomeRandomRewardSlotData mSlotDataCache in mSlotDataCacheList)
		{
			SetPosBySlotData(mSlotDataCache);
		}
	}

	private void TryInstantiateItem(int slotIndex, bool immediately)
	{
		if (!Services.TryGetRewardItem(slotIndex, out var value))
		{
			return;
		}
		if (!ItemPrefabDict.TryGetValue(value, out var value2))
		{
			Debug.LogError("不存在ItemId：" + (value) + "，对应的预制体");
			return;
		}
		HomeRandomRewardSlot homeRandomRewardSlot = Slots[slotIndex];
		Transform transform = homeRandomRewardSlot.Transform;
		int index = ((homeRandomRewardSlot.PrefabIndex >= 0) ? homeRandomRewardSlot.PrefabIndex : HomeScheduleRandom.Range(0, value2.Count, Services.RandomRange));
		GameObject val = value2[index];
		if (mItemsDic.TryGetValue(slotIndex, out var value3))
		{
			Object.Destroy((Object)(object)((Component)value3).gameObject);
			mItemsDic.Remove(slotIndex);
		}
		HomeRandomRewardItem component = Services.Instantiate(val, transform, false).GetComponent<HomeRandomRewardItem>();
		mItemsDic[slotIndex] = component;
		component.Init(homeRandomRewardSlot, Services.InMyHome ? mGetRandomReward : null, immediately);
	}

	private void GetRandomReward(int slotIndex)
	{
		List<int> slots = new List<int> { slotIndex };
		foreach (int item in slots)
		{
			if (mItemsDic.TryGetValue(item, out var value))
			{
				value.SetGetAwardStatus(isGetAward: true);
			}
		}
		Services.Claim(slots, (int errCode) =>
		{
			bool flag = errCode == 0 || errCode == 1158;
			foreach (int item2 in slots)
			{
				if (mItemsDic.TryGetValue(item2, out var value2))
				{
					if (flag)
					{
						value2.Disappear();
						mItemsDic.Remove(item2);
					}
					else
					{
						value2.SetGetAwardStatus(isGetAward: false);
					}
				}
			}
		});
	}

	private void SetPosBySlotData(HomeRandomRewardSlotData slotData)
	{
		int num = default;
		Transform val = default;
		foreach (KeyValuePair<int, Transform> item in slotData.SlotTransformDict)
		{
			num = item.Key; val = item.Value;
			int num2 = num;
			Transform val2 = val;
			if (num2 < Slots.Count)
			{
				Slots[num2].Transform.position = val2.position;
			}
		}
	}
}
}
