namespace Zjcs.Official.NpcAdventureUI
{
using System;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using BooleanStateSwitcher = Zjcs.Official.WorldUI.WorldStateSwitcher<bool>;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using Disposable = Zjcs.Official.WorldUI.WorldStatusDisposable;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class NpcAdventureSelectNpcItem : UIBase
{
	[SerializeField]
	private SkillGrid mSkillGrid;

	[SerializeField]
	private Button mSelectBtn;

	[SerializeField]
	private Image mNpcImage;

	[SerializeField]
	private Image mNpcBgImage;

	[SerializeField]
	private Image mCollectionImage;

	[SerializeField]
	private Image mProfessionImage;

	[SerializeField]
	private MultiLanguageText mOrderText;

	[SerializeField]
	private MultiLanguageText mNpcNameText;

	[SerializeField]
	private BooleanStateSwitcher mSelectStateSwitcher;

	private int mIndex;

	private bool mIsSelected;

	private NpcInfo mNpcInfo;

	private PlayerBriefInfo mBriefInfo;

	private Func<int, (bool, int)> mSelectAction;

	private DisposableBag mDisposable;

    private INpcAdventureSelectionBindings mBindings;
    private INpcAdventureSelectionBindings Bindings => mBindings ?? throw new InvalidOperationException("Bind current NPC selection item services before initialization.");
    public void Bind(INpcAdventureSelectionBindings bindings)
    {
        mBindings = bindings ?? throw new ArgumentNullException(nameof(bindings));
        bindings.BindWidgets(gameObject);
        mSkillGrid.ItemIconManager = bindings.ItemIcons;
    }

	private void Awake()
	{
		//IL_0012: Unknown result type (might be due to invalid IL or missing references)
		//IL_001c: Expected Obj, but got Unknown
		((UnityEvent)mSelectBtn.onClick).AddListener((UnityAction)OnClickSelectBtn);
	}

	protected override void OnEnableAndInited()
	{
		//IL_000c: Unknown result type (might be due to invalid IL or missing references)
		base.OnEnableAndInited();
		mDisposable = default;
		InitContent();
	}

	protected override void OnDisableAndInited()
	{
		mDisposable.Dispose();
		base.OnDisableAndInited();
	}

	public void Init(int index, bool isSelected, PlayerBriefInfo info, Func<int, (bool, int)> selectAction)
	{
		InitWrapper(() =>
		{
			mBriefInfo = info;
			mIndex = index;
			mIsSelected = isSelected;
			mSelectAction = selectAction;
		});
	}

	private void InitContent()
	{
		int npcClassId = mBriefInfo.NpcClassId;
		mNpcInfo = Bindings.NpcInfo(npcClassId);
		mNpcImage.sprite = Disposable.AddTo<INpcSelectionSpriteLease>(Bindings.LoadSprite(mNpcInfo.FigureImage), ref mDisposable).Result;
		mNpcBgImage.sprite = Disposable.AddTo<INpcSelectionSpriteLease>(Bindings.LoadSprite(mNpcInfo.SmallBgImage), ref mDisposable).Result;
		OwnedSelectionNpc byNpcClassId = Bindings.OwnedNpc(npcClassId);
		((Component)mCollectionImage).gameObject.SetActive(false);
		if (byNpcClassId != null && Bindings.CanPinNpc)
		{
			((Component)mCollectionImage).gameObject.SetActive(byNpcClassId.IsCollected);
		}
		string assetGuid = Bindings.ProfessionIconGuid(mNpcInfo.TravelProfession);
		mProfessionImage.sprite = Disposable.AddTo<INpcSelectionSpriteLease>(Bindings.LoadSpriteByGuid(assetGuid), ref mDisposable).Result;
		mNpcNameText.SetKey(mNpcInfo.NameKey);
		mSelectStateSwitcher.SetState(mIsSelected);
		if (mIsSelected)
		{
			mOrderText.Format(mIndex + 1);
		}
		int defaultSkillPlanOfInfoPanel = Bindings.DefaultSkillPlanOfInfoPanel;
		int num = Bindings.SlotsCount(ItemType.ActiveSkill);
		for (int i = 0; i < num; i++)
		{
			mSkillGrid.RefreshSlot(ItemType.ActiveSkill, i, mBriefInfo.GetActiveSkillItem(i, defaultSkillPlanOfInfoPanel));
		}
		int num2 = Bindings.SlotsCount(ItemType.PassiveSkill);
		for (int j = 0; j < num2; j++)
		{
			mSkillGrid.RefreshSlot(ItemType.PassiveSkill, j, mBriefInfo.GetPassiveSkillItem(j, defaultSkillPlanOfInfoPanel));
		}
	}

	private void OnClickSelectBtn()
	{
		var (flag, num) = mSelectAction(mNpcInfo.Id);
		if (!flag)
		{
			Bindings.SystemMessage("ui_npc_adventure_npc_count_max_limit_tip");
			return;
		}
		mIndex = num;
		mIsSelected = num >= 0;
		mSelectStateSwitcher.SetState(mIsSelected);
		if (mIsSelected)
		{
			mOrderText.Format(mIndex + 1);
		}
	}

	public void RemoveIndex(int index)
	{
		if (mIsSelected && mIndex > index)
		{
			mIndex--;
			mOrderText.Format(mIndex + 1);
		}
	}
}

}
