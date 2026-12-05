// Complete current original layout class; see current-chat-emoji receipt.
namespace Zjcs.Official.LanguageGraphics
{
using Object=UnityEngine.Object;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.World.NativeMap13Labels;
using UnityEngine;

public class CustomScaleByLanguageType : MonoBehaviour
{
	[SerializeField]
	private MonoDictionary<LanguageType, Vector2> mLanguageType2Scale;

	[SerializeField]
	private MonoDictionary<LanguageType, Vector2> mLanguageType2Size;

	[SerializeField]
	private MonoDictionary<LanguageType, Vector2> mLanguageType2AnchoredPos;

	[SerializeField]
	private Vector2 mDefaultScale;

	[SerializeField]
	private Vector2 mDefaultSize;

	[SerializeField]
	public bool mUseAnchoredPos;

	[SerializeField]
	private Vector2 mDefaultAnchoredPos = Vector2.zero;

	private RectTransform mRectTransform;

    protected ILanguageTypeService LanguageTypeService { get; set; }
    public void Configure(ILanguageTypeService language)
    {
        if(gameObject.activeInHierarchy)throw new System.InvalidOperationException("Bind original layout language before Awake.");
        LanguageTypeService=language??throw new System.ArgumentNullException(nameof(language));
    }

	private void Awake()
	{
		if ((Object)(object)mRectTransform == (Object)null)
		{
			mRectTransform = ((Component)this).GetComponent<RectTransform>();
		}
	}

	private void OnEnable()
	{
		LanguageTypeService.OnLanguageChanged += OnLanguageChanged;
		Refresh();
	}

	private void OnDisable()
	{
		LanguageTypeService.OnLanguageChanged -= OnLanguageChanged;
	}

	private void OnLanguageChanged(LanguageType languageType)
	{
		Refresh();
	}

	private void Refresh()
	{
		if (!mLanguageType2Scale.TryGetValue(LanguageTypeService.CurrentLanguage, out var value))
		{
			value = mDefaultScale;
		}
		if ((Object)(object)mRectTransform != (Object)null && mLanguageType2Size.TryGetValue(LanguageTypeService.CurrentLanguage, out var value2))
		{
			mRectTransform.sizeDelta = value2;
		}
		if (mUseAnchoredPos && (Object)(object)mRectTransform != (Object)null && mLanguageType2AnchoredPos != null)
		{
			if (mLanguageType2AnchoredPos.TryGetValue(LanguageTypeService.CurrentLanguage, out var value3))
			{
				Vector2 anchoredPosition = mRectTransform.anchoredPosition;
				anchoredPosition.x = value3.x;
				anchoredPosition.y = value3.y;
				mRectTransform.anchoredPosition = anchoredPosition;
			}
			else
			{
				mRectTransform.anchoredPosition = mDefaultAnchoredPos;
			}
		}
		((Component)this).transform.localScale = (Vector3)value;
	}

	public CustomScaleByLanguageType()
	{
	}
}
}
