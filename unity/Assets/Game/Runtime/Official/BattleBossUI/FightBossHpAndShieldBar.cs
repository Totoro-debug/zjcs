namespace Zjcs.Official.BattleBossUI
{
using Object=UnityEngine.Object;
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using System;
using UnityEngine;
using UnityEngine.UI;

public class FightBossHpAndShieldBar : UIBase
{
	public enum EBarType
	{
		HpHp,
		HpShieldHp,
		ShieldHp,
		ShieldHpShield,
		ShieldShield
	}

	public Image TopImg;

	public Image CenterImg;

	public Image BottomImg;

	public MultiLanguageText CurrentCountText;

	public Sprite[] HpSprites;

	public Sprite ShieldSprite;

	public Color[] ShieldColors;

	public Sprite EmptyBarSprite;

	[Range(0f, 1f)]
	public float MoveSpeed;

	private IBossHealthSource mBoss;

	private int mHpSpriteLen;

	private int mShieldColorLen;

	private int mMaxCount;

	private double mHpBarPer;

	private double mBarPer;

	private double mBarPerOffset;

	private long mHp;

	private long mShield;

	private double mDisplayHp;

	private double mDisplayTotal;

	private double mOneBarValue;

	private int mRemainCount;

	private double mCurrentPer;

	private bool mUpdating;

	private BattleHpAndShieldHandle mHandler;

	private EBarType mCurrentType;


	public void Init(IBossHealthSource boss)
	{
		if (boss != null)
		{
			InitWrapper(() =>
			{
				mBoss = boss;
			});
		}
	}

	public void SetHp(long hpChange)
	{
		if (hpChange != 0L && IsEnableAndInited())
		{
			mHp += hpChange;
			mUpdating = true;
		}
	}

	public void SetShield(long shieldChange)
	{
		if (shieldChange != 0L && IsEnableAndInited())
		{
			mShield += shieldChange;
			mUpdating = true;
		}
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mHandler = new BattleHpAndShieldHandle(mBoss);
		mHpSpriteLen = HpSprites.Length;
		mShieldColorLen = ShieldColors.Length;
		mMaxCount = GetMaxCount();
		mHp = mHandler.GetCurrentHp();
		mShield = mHandler.GetCurrentShield();
		RefreshValueData();
		mUpdating = false;
		mHandler.OnHpOrShieldChange += MHandler_OnHpOrShieldChange;
		UpdateBarImmediately();
		mHandler.OnEnable();
	}

	protected override void OnDisableAndInited()
	{
		mHandler.OnDisable();
		mHandler.OnHpOrShieldChange -= MHandler_OnHpOrShieldChange;
		mHandler = null;
		mHpSpriteLen = 0;
		mShieldColorLen = 0;
		mMaxCount = 0;
		mHpBarPer = 0.0;
		mBarPer = 0.0;
		mBarPerOffset = 0.0;
		mHp = 0L;
		mShield = 0L;
		mDisplayHp = 0.0;
		mDisplayTotal = 0.0;
		mOneBarValue = 0.0;
		mRemainCount = 0;
		mCurrentPer = 0.0;
		mUpdating = false;
		mCurrentType = EBarType.HpHp;
		base.OnDisableAndInited();
	}

	private void Update()
	{
		if (mUpdating)
		{
			UpdateBar();
		}
	}

	private void MHandler_OnHpOrShieldChange(long maxHp, long hp, long maxShield, long shield)
	{
		SetHp(mHandler.GetCurrentHp() - mHp);
		SetShield(mHandler.GetCurrentShield() - mShield);
	}

	private void RefreshValueData()
	{
		mDisplayHp = mHp;
		mDisplayTotal = mHp + mShield;
		RecomputeFromDisplay();
	}

	private void RecomputeFromDisplay()
	{
		double num = mHandler.GetMaxHp();
		if (mDisplayTotal > num)
		{
			num = mDisplayTotal;
		}
		mOneBarValue = num / (double)mMaxCount;
		mRemainCount = (int)Math.Ceiling(mDisplayTotal / mOneBarValue);
		mRemainCount = Math.Min(mMaxCount, mRemainCount);
		if (mRemainCount < 1)
		{
			mRemainCount = 1;
		}
		mHpBarPer = mDisplayHp / mOneBarValue;
		mBarPer = mDisplayTotal / mOneBarValue;
		mBarPerOffset = Math.Abs(mBarPer - mHpBarPer);
		mCurrentPer = mBarPer % 1.0;
		if (mCurrentPer == 0.0 && mBarPer > 0.0)
		{
			mCurrentPer = 1.0;
		}
	}

	private int GetMaxCount()
	{
		return mBoss.MaxHpPlies;
	}

	private void UpdateBar()
	{
		double num = mHp;
		double num2 = mHp + mShield;
		mDisplayHp += (num - mDisplayHp) * (double)MoveSpeed;
		mDisplayTotal += (num2 - mDisplayTotal) * (double)MoveSpeed;
		int num3;
		if (Math.Abs(mDisplayTotal - num2) < 1.0)
		{
			num3 = ((Math.Abs(mDisplayHp - num) < 1.0) ? 1 : 0);
			if (num3 != 0)
			{
				mDisplayHp = num;
				mDisplayTotal = num2;
			}
		}
		else
		{
			num3 = 0;
		}
		EBarType eBarType = mCurrentType;
		int num4 = mRemainCount;
		RecomputeFromDisplay();
		UpdateCurrentBarType(mCurrentPer);
		RefreshFillAmount(mCurrentType);
		if (eBarType != mCurrentType || num4 != mRemainCount)
		{
			RefreshCount(mCurrentType);
		}
		if (num3 != 0)
		{
			mUpdating = false;
		}
	}

	private void UpdateCurrentBarType(double sliderValue)
	{
		if (DoubleUtils.IsZero(mBarPerOffset))
		{
			mCurrentType = EBarType.HpHp;
			return;
		}
		double num = mBarPerOffset - sliderValue;
		if (num <= -1.0)
		{
			mCurrentType = EBarType.HpHp;
		}
		else if (-1.0 < num && num < 0.0)
		{
			mCurrentType = EBarType.HpShieldHp;
		}
		else if (num == 0.0)
		{
			mCurrentType = EBarType.ShieldHp;
		}
		else if (0.0 < num && num < 1.0)
		{
			mCurrentType = EBarType.ShieldHpShield;
		}
		else if (num >= 1.0)
		{
			mCurrentType = EBarType.ShieldShield;
		}
		else
		{
			mCurrentType = EBarType.HpHp;
		}
	}

	private void UpdateBarImmediately()
	{
		UpdateCurrentBarType(mCurrentPer);
		RefreshCount(mCurrentType);
		RefreshFillAmount(mCurrentType);
		mUpdating = false;
	}

	private void RefreshFillAmount(EBarType barType)
	{
		switch (barType)
		{
		case EBarType.HpHp:
		case EBarType.ShieldHp:
		case EBarType.ShieldShield:
			TopImg.fillAmount = (float)mCurrentPer;
			CenterImg.fillAmount = (float)mCurrentPer;
			break;
		case EBarType.HpShieldHp:
			TopImg.fillAmount = (float)(mCurrentPer - mBarPerOffset);
			CenterImg.fillAmount = (float)mCurrentPer;
			break;
		case EBarType.ShieldHpShield:
			TopImg.fillAmount = (float)mCurrentPer;
			CenterImg.fillAmount = (float)(mCurrentPer - mBarPerOffset + 1.0);
			break;
		}
	}

	private void RefreshCount(EBarType barType)
	{
		int num = Math.Abs(mMaxCount - mRemainCount);
		bool flag = mRemainCount <= 1;
		switch (barType)
		{
		case EBarType.HpHp:
			SetHpSprite(TopImg, num % mHpSpriteLen, isEmptySprite: false);
			((Component)CenterImg).gameObject.SetActive(false);
			SetHpSprite(BottomImg, (num + 1) % mHpSpriteLen, flag);
			break;
		case EBarType.HpShieldHp:
			SetHpSprite(TopImg, num % mHpSpriteLen, isEmptySprite: false);
			((Component)CenterImg).gameObject.SetActive(true);
			SetShieldColor(CenterImg, num % mShieldColorLen);
			SetHpSprite(BottomImg, (num + 1) % mHpSpriteLen, flag);
			break;
		case EBarType.ShieldHp:
			SetShieldColor(TopImg, num % mShieldColorLen);
			((Component)CenterImg).gameObject.SetActive(false);
			SetHpSprite(BottomImg, (num + 1) % mHpSpriteLen, flag);
			break;
		case EBarType.ShieldHpShield:
			SetShieldColor(TopImg, num % mShieldColorLen);
			((Component)CenterImg).gameObject.SetActive(true);
			SetHpSprite(CenterImg, num % mHpSpriteLen, isEmptySprite: false);
			SetShieldColor(BottomImg, (num + 1) % mShieldColorLen);
			break;
		case EBarType.ShieldShield:
			SetShieldColor(TopImg, num % mShieldColorLen);
			((Component)CenterImg).gameObject.SetActive(false);
			SetShieldColor(BottomImg, (num + 1) % mShieldColorLen);
			break;
		}
		((Component)CurrentCountText).gameObject.SetActive(!flag);
		if (!flag)
		{
			CurrentCountText.Format(mRemainCount);
		}
	}

	private void SetHpSprite(Image image, int index, bool isEmptySprite)
	{
		((Graphic)image).color = Color.white;
		if (isEmptySprite)
		{
			image.sprite = EmptyBarSprite;
		}
		else
		{
			image.sprite = HpSprites[index];
		}
	}

	private void SetShieldColor(Image image, int index)
	{
		((Graphic)image).color = ShieldColors[index];
		image.sprite = ShieldSprite;
	}
}

}
