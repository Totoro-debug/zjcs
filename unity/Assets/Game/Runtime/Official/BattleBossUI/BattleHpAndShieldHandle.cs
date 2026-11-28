namespace Zjcs.Official.BattleBossUI
{
using Object=UnityEngine.Object;
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using System;
using System.Collections.Generic;

public class BattleHpAndShieldHandle
{
	private IBossHealthSource mBattle;

	private long mMaxHp;

	private long mCurHp;

	private long mCurShield;

	private Dictionary<BossShieldEntity, long> mShieldEntityToValueDict;

	public event Action<long, long, long, long> OnHpOrShieldChange;

	public BattleHpAndShieldHandle(IBossHealthSource battle)
	{
		mBattle = battle;
		mCurHp = mBattle.Hp;
		mMaxHp = mBattle.LastMaxHp;
		mCurShield = 0L;
	}

	public void OnEnable()
	{
		if (mBattle != null)
		{
			mBattle.OnHpUpdate += new Action<IBossHealthSource, long>(OnHpUpdate);
			mBattle.OnMaxHpUpdate += new Action<IBossHealthSource, long>(OnHpUpdate);
			mBattle.OnShieldValueUpdate.AddListener(OnShieldValueUpdate);
			mShieldEntityToValueDict = new Dictionary<BossShieldEntity, long>();
			TryUpdateShieldOnEnable();
			RefreshShieldAndHp();
		}
	}

	public void OnDisable()
	{
		if (mBattle != null)
		{
			mBattle.OnHpUpdate -= new Action<IBossHealthSource, long>(OnHpUpdate);
			mBattle.OnMaxHpUpdate -= new Action<IBossHealthSource, long>(OnHpUpdate);
			mBattle.OnShieldValueUpdate.RemoveListener(OnShieldValueUpdate);
			mBattle = null;
		}
		if (mShieldEntityToValueDict == null)
		{
			return;
		}
		foreach (KeyValuePair<BossShieldEntity, long> item in mShieldEntityToValueDict)
		{
			item.Key.EndEvent -= Entity_OnEnd;
		}
		mShieldEntityToValueDict = null;
	}

	public long GetCurrentHp()
	{
		return mCurHp;
	}

	public long GetMaxHp()
	{
		return mMaxHp;
	}

	public long GetCurrentShield()
	{
		return mCurShield;
	}

	private void TryUpdateShieldOnEnable()
	{
		foreach (BossShieldStatus value in mBattle.StatusCompDict.Values)
		{
			BossPersistentShield component = value.GetComponent<BossPersistentShield>();
			if (component != null)
			{
				OnShieldValueUpdate(component, component.ShieldValue, component.LastRemainValue, component.LastRemainValue);
			}
		}
	}

	private void OnShieldValueUpdate(BossShieldBase shield, long maxValue, long remianValue, long preValue)
	{
		if (shield != null)
		{
			long num = UpdateShieldValue(shield, remianValue);
			mCurShield += num;
			RefreshShieldAndHp();
		}
	}

	private void OnHpUpdate(IBossHealthSource comp, long preHp)
	{
		mMaxHp = comp.LastMaxHp;
		mCurHp = comp.Hp;
		RefreshShieldAndHp();
	}

	private long UpdateShieldValue(BossShieldBase shield, long remainValue)
	{
		BossShieldEntity entity = shield.Entity;
		if (!mShieldEntityToValueDict.TryGetValue(entity, out var value))
		{
			mShieldEntityToValueDict.Add(entity, remainValue);
			entity.EndEvent += Entity_OnEnd;
			return remainValue;
		}
		if (remainValue == 0L)
		{
			RemoveShield(entity);
			return -value;
		}
		mShieldEntityToValueDict[entity] = remainValue;
		return remainValue - value;
	}

	private void RefreshShieldAndHp()
	{
		if (mCurShield > 0)
		{
			long num = mCurShield + mCurHp;
			if (num <= mMaxHp)
			{
				OnHpOrShieldChange?.Invoke(mMaxHp, mCurHp, mMaxHp, num);
			}
			else
			{
				OnHpOrShieldChange?.Invoke(num, mCurHp, num, num);
			}
		}
		else
		{
			OnHpOrShieldChange?.Invoke(mMaxHp, mCurHp, 0L, 0L);
		}
	}

	public void Entity_OnEnd(BossShieldEntity entity, object data)
	{
		if (mShieldEntityToValueDict.TryGetValue(entity, out var value))
		{
			RemoveShield(entity);
			mCurShield -= value;
			RefreshShieldAndHp();
		}
	}

	private void RemoveShield(BossShieldEntity entity)
	{
		mShieldEntityToValueDict.Remove(entity);
		entity.EndEvent -= Entity_OnEnd;
	}
}

}
