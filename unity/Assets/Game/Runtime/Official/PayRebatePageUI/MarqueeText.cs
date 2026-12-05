// Selected original MarqueeText; original fields, width check and scrolling order.
using Zjcs.Official.WorldUI;
using TMPro;
using UnityEngine;

namespace Zjcs.Official.PayRebatePageUI
{
public class MarqueeText : MonoBehaviour
{
	[SerializeField]
	private float mScrollSpeed = 50f;

	[SerializeField]
	private float mVisibleWidth = 300f;

	[SerializeField]
	private float mGap = 50f;

	[SerializeField]
	private RectTransform mRectTransform;

	[SerializeField]
	private WorldMultiLanguageText mLanguageText;

	[SerializeField]
	private WorldMultiLanguageText mLanguageSecText;

	[SerializeField]
	private TextMeshProUGUI mText;

	[SerializeField]
	private TextMeshProUGUI mSecText;

	private float mTextWidth;

	private Vector2 mTextEndPos;

	private Vector2 mBeginPos;

	private void Awake()
	{
		mLanguageText.OnTextRefresh += Refresh;
		mLanguageSecText.SetKey(string.Empty);
	}

	private void Refresh()
	{
		Canvas.ForceUpdateCanvases();
		mTextWidth = ((TMP_Text)mText).preferredWidth;
		if (!(mTextWidth <= mVisibleWidth))
		{
			Vector2 val = (mTextEndPos = mRectTransform.anchoredPosition);
			mTextEndPos.x -= mTextWidth;
			mTextEndPos.x -= mGap;
			mBeginPos = val;
			((TMP_Text)mSecText).text = ((TMP_Text)mText).text;
		}
	}

	private void OnDestroy()
	{
		if (mLanguageText) mLanguageText.OnTextRefresh -= Refresh;
	}

	private void Update()
	{
		if (!(mTextWidth <= mVisibleWidth))
		{
			if (mRectTransform.anchoredPosition.x <= mTextEndPos.x)
			{
				mRectTransform.anchoredPosition = mBeginPos;
			}
			RectTransform val = mRectTransform;
			val.anchoredPosition += Vector2.left * mScrollSpeed * Time.deltaTime;
		}
	}
}
}
