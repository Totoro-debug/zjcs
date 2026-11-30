namespace Zjcs.Official.ItemDetailUI
{
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using Object=UnityEngine.Object;
using SkillInfo=Zjcs.Official.ItemDetailUI.SkillDetailWidgetInfo;
using SkillItemRangeData=Zjcs.Official.ItemDetailUI.SkillDetailRangeData;
using Pos2d=Zjcs.Official.World.NativeTerrain.Common.Pos2d;
using Zjcs.Official.ProfessionUI;
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class SkillDetailDialogRangeUI : UIBase
{
    public ISkillDetailWidgetBindings WidgetBindings {get;set;}
    private ISkillDetailWidgetBindings Bindings => WidgetBindings ?? throw new System.InvalidOperationException("Bind current shared skill-detail widget services before initialization.");

	[Serializable]
	private struct RangeUIInfo
	{
		public ESkillItemRangeType RangeType;

		public Color BgColor;

		public Color Color;
	}

	[SerializeField]
	private LoopScrollGridLayoutGroup mGridLayoutGroup;

	[SerializeField]
	[Tooltip("格子预制体")]
	private SkillDetailDialogRangeUIItem mRangeUIItem;

	[SerializeField]
	[Tooltip("间隔占单个点的比例")]
	[Range(0.1f, 1f)]
	private float mSpacingScale = 0.2f;

	[SerializeField]
	[Tooltip("不同类型格子对应颜色")]
	private List<RangeUIInfo> mRangeUIInfos;

	private SkillItemRangeData mSkillItemRangeData;

	private Dictionary<Pos2d, ESkillItemRangeType> mPosToRangeTypeInfo = new Dictionary<Pos2d, ESkillItemRangeType>();

	private List<SkillDetailDialogRangeUIItem> mItems;

	private GameObjectPool<SkillDetailDialogRangeUIItem> mItemPool;

	private Dictionary<ESkillItemRangeType, RangeUIInfo> mRangeTypeToInfo;

	private Coroutine mCoroutine;

	public void Init(int skillItemId)
	{
		SkillInfo skillInfo = Bindings.Skill(skillItemId);
		if (skillInfo != null)
		{
			Init(skillInfo);
		}
	}

	public void Init(SkillInfo skillItemInfo)
	{
		Bindings.TryGetRangeData(skillItemInfo.ClassId, out var rangeInfo);
		Init(rangeInfo);
	}

	public void Init(SkillItemRangeData skillItemRangeInfo)
	{
		InitWrapper(() =>
		{
			mSkillItemRangeData = skillItemRangeInfo;
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		InitDataOnEnable();
		if (mCoroutine != null)
		{
			((MonoBehaviour)this).StopCoroutine(mCoroutine);
			mCoroutine = null;
		}
		mCoroutine = ((MonoBehaviour)this).StartCoroutine(RefreshView());
	}

	protected override void OnDisableAndInited()
	{
		if (mCoroutine != null)
		{
			((MonoBehaviour)this).StopCoroutine(mCoroutine);
			mCoroutine = null;
		}
		ReturnAllItem();
		mPosToRangeTypeInfo.Clear();
		base.OnDisableAndInited();
	}

	private void InitDataOnEnable()
	{
		if (mItems == null)
		{
			mItems = new List<SkillDetailDialogRangeUIItem>();
		}
		if (mItemPool == null)
		{
			mItemPool = new GameObjectPool<SkillDetailDialogRangeUIItem>(((Component)mGridLayoutGroup).transform, ((Component)mGridLayoutGroup).transform, mRangeUIItem);
		}
		if (mRangeTypeToInfo == null)
		{
			int count = mRangeUIInfos.Count;
			mRangeTypeToInfo = new Dictionary<ESkillItemRangeType, RangeUIInfo>(count);
			foreach (RangeUIInfo mRangeUIInfo in mRangeUIInfos)
			{
				mRangeTypeToInfo.Add(mRangeUIInfo.RangeType, mRangeUIInfo);
			}
		}
		mPosToRangeTypeInfo.Clear();
		Pos2d[] rangeArray = mSkillItemRangeData.RangeArray;
		int[] typeArray = mSkillItemRangeData.TypeArray;
		int i = 0;
		for (int num = rangeArray.Length; i < num; i++)
		{
			mPosToRangeTypeInfo.Add(rangeArray[i], (ESkillItemRangeType)typeArray[i]);
		}
	}

	private void ReturnAllItem()
	{
		if (mItemPool != null)
		{
			mItemPool.ReturnMany(mItems);
			mItems.Clear();
		}
	}

	private IEnumerator RefreshView()
	{
		yield return null;
		Rect rect = ((Component)mGridLayoutGroup).GetComponent<RectTransform>().rect;
		float width = rect.width;
		int showDiameterSize = mSkillItemRangeData.ShowDiameterSize;
		((GridLayoutGroup)mGridLayoutGroup).constraintCount = showDiameterSize;
		float num = (float)showDiameterSize + (float)(showDiameterSize - 1) * mSpacingScale;
		float num2 = width / num;
		((GridLayoutGroup)mGridLayoutGroup).cellSize = new Vector2(num2, num2);
		float num3 = num2 * mSpacingScale;
		((GridLayoutGroup)mGridLayoutGroup).spacing = new Vector2(num3, num3);
		AddItems(showDiameterSize, mSkillItemRangeData.ShowRangeCenterOffset);
	}

	private void AddItems(int showDiameterSize, Pos2d showCenterOffset)
	{
		int num = showDiameterSize / 2;
		int num2 = num - showDiameterSize + showCenterOffset.Y;
		for (int num3 = num + showCenterOffset.Y; num3 > num2; num3--)
		{
			int num4 = -num + showCenterOffset.X;
			int num5 = showDiameterSize - num + showCenterOffset.X;
			for (int i = num4; i < num5; i++)
			{
				AddItemByPos(i, num3);
			}
		}
	}

	private void AddItemByPos(int x, int y)
	{
		//IL_0019: Unknown result type (might be due to invalid IL or missing references)
		//IL_001f: Unknown result type (might be due to invalid IL or missing references)
		SkillDetailDialogRangeUIItem skillDetailDialogRangeUIItem = mItemPool.Borrow();
		RangeUIInfo itemColorInfo = GetItemColorInfo(x, y);
		skillDetailDialogRangeUIItem.Init(itemColorInfo.BgColor, itemColorInfo.Color);
		mItems.Add(skillDetailDialogRangeUIItem);
	}

	private RangeUIInfo GetItemColorInfo(int x, int y)
	{
		ESkillItemRangeType rangeType = GetRangeType(x, y);
		return mRangeTypeToInfo[rangeType];
	}

	private ESkillItemRangeType GetRangeType(int x, int y)
	{
		mPosToRangeTypeInfo.TryGetValue(new Pos2d(x, y), out var value);
		return value;
	}
}

}
