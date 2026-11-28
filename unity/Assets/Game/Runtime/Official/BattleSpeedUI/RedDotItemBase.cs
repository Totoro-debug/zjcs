namespace Zjcs.Official.BattleSpeedUI
{
using Object=UnityEngine.Object;
using GameUIBase=Zjcs.Official.BattleHudUI.GameUIBase;
using FightPanelModuleBase=Zjcs.Official.BattleHudUI.FightPanelModuleBase;
using IFightMainPanelCommonContext=Zjcs.Official.BattleHudUI.IFightMainPanelCommonContext;
using FightMainPanelExtBehaviour=Zjcs.Official.BattleHudUI.FightMainPanelExtBehaviour;
using EVisibilityOwner=Zjcs.Official.BattleHudUI.EVisibilityOwner;
using ISyncRotateAnimationProvider=Zjcs.Official.BattleHudUI.ISyncRotateAnimationProvider;
using MyFight=Zjcs.Official.BattleHudUI.BattleHudFight;
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CountRedDotImage=Zjcs.Official.WorldUI.WorldCountRedDotImage;
using IStateConfig=Zjcs.Official.World.NativeLabelUI.IStateConfig;
using StateConfigValue=Zjcs.Official.World.NativeLabelUI.StateConfigValue;
using System;
using UnityEngine;

public class RedDotItemBase : PlayerUIBase
{
	public GameObject myRedDotObj;

	private bool mIsDirty;

	public IBattleSpeedTipDotSystem TipDotSystem { private get; set; }

	public bool IsShow
	{
		get
		{
			if (!IsActive)
			{
				return false;
			}
			if (!IsMeet.HasValue)
			{
				return false;
			}
			return IsMeet.Value;
		}
	}

	public bool IsActive { get; set; } = true;

	public bool? IsMeet { get; protected set; }

	public event Action<bool> OnRedDotChanged;

	private void Awake()
	{
	}

	public virtual bool ShowRedDot()
	{
		return false;
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		IBattleSpeedTipDotSystem tipDotSystem = TipDotSystem;
		tipDotSystem.OnTipDotShowChanged = (Action)Delegate.Combine(tipDotSystem.OnTipDotShowChanged, new Action(RefreshTipDotShowState));
		SetDirty();
	}

	protected override void OnDisableAndInited()
	{
		IsMeet = null;
		IBattleSpeedTipDotSystem tipDotSystem = TipDotSystem;
		tipDotSystem.OnTipDotShowChanged = (Action)Delegate.Remove(tipDotSystem.OnTipDotShowChanged, new Action(RefreshTipDotShowState));
		base.OnDisableAndInited();
	}

	public virtual void Refresh()
	{
		bool flag = ShowRedDot();
		bool flag2 = flag && IsActive;
		SetRedDotActive(flag2);
		if (!IsMeet.HasValue || flag != IsMeet)
		{
			IsMeet = flag;
			OnRedDotChanged?.Invoke(flag2);
		}
	}

	public void SetDirty()
	{
		mIsDirty = true;
	}

	protected virtual void Update()
	{
		if (mIsDirty && IsEnableAndInited())
		{
			mIsDirty = false;
			Refresh();
		}
	}

	public void SetRedDotGameObject(GameObject go)
	{
		myRedDotObj = go;
		SetRedDotActive(IsShow);
	}

	public void ClearRedDotGameObject()
	{
		SetRedDotActive(isActive: false);
		myRedDotObj = null;
	}

	private void RefreshTipDotShowState()
	{
		Refresh();
	}

	public void SetRedDotActive(bool isActive)
	{
		if (!((Object)(object)myRedDotObj == (Object)null))
		{
			myRedDotObj.SetActive(TipDotSystem.IsShowTipDot & isActive);
		}
	}
}

}
