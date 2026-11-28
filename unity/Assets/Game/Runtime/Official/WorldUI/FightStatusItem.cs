namespace Zjcs.Official.WorldUI
{
using MultiLanguageText = WorldMultiLanguageText;
using UnityEngine;

public class FightStatusItem : FightStatusItemBase
{
	[SerializeField]
	private SpriteRenderer mBgSprite;

	[SerializeField]
	private SpriteRenderer mIconSprite;

	[SerializeField]
	private MultiLanguageText mStackCountText;

	public override void Show(Sprite iconSprite, Sprite bgSprite, int count)
	{
		mIconSprite.sprite = iconSprite;
		mBgSprite.sprite = bgSprite;
		UpdateCount(count);
	}

	public override void Show(string icon, string iconBg, int count)
	{
		if (!string.IsNullOrEmpty(icon))
		{
			mIconSprite.sprite = WorldStatusDisposable.AddTo(ResourceLoader.LoadSprite(icon), ref mDisposableBag).Result;
		}
		else
		{
			mIconSprite.sprite = null;
		}
		if (!string.IsNullOrEmpty(iconBg))
		{
			mBgSprite.sprite = WorldStatusDisposable.AddTo(ResourceLoader.LoadSprite(iconBg), ref mDisposableBag).Result;
		}
		else
		{
			mBgSprite.sprite = null;
		}
		UpdateCount(count);
	}

	public override void UpdateCount(int count)
	{
		string countText = FightStatusItemBase.GetCountText(count);
		bool flag = !string.IsNullOrEmpty(countText);
		((Component)mStackCountText).gameObject.SetActive(flag);
		if (flag)
		{
			mStackCountText.Format(countText);
		}
	}
}

}
