namespace Zjcs.Official.LanguageGraphics
{
using Object = UnityEngine.Object;
using LanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.World.NativeMap13Labels;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.WorldUI;
using System;
using UnityEngine;
using UnityEngine.UI;

public class MultiLanguageImgControler : MonoBehaviour
{
	[Serializable]
	public struct SizeSetting
	{
		public float Width;

		public float Height;

		public bool Equals(SizeSetting other)
		{
			if (Mathf.Approximately(Width, other.Width))
			{
				return Mathf.Approximately(Height, other.Height);
			}
			return false;
		}
	}

	[SerializeField]
	private MonoDictionary<LanguageGroup, SizeSetting> mLanguageType2Size;

	private RectTransform mRectTransform;

	private SizeSetting? mDefaultSize;

	private LanguageGroupConfig LanguageGroupConfig { get; set; }

	protected ILanguageTypeService LanguageTypeService { get; set; }

    // Bind the existing native services before this component is enabled.
    public void Configure(ILanguageTypeService language, LanguageGroupConfig groups)
    {
        LanguageTypeService = language ?? throw new ArgumentNullException(nameof(language));
        LanguageGroupConfig = groups ? groups : throw new ArgumentNullException(nameof(groups));
    }

	private void Awake()
	{
		if ((Object)(object)mRectTransform == (Object)null)
		{
			mRectTransform = ((Component)this).GetComponent<RectTransform>();
		}
		if ((Object)(object)mRectTransform != (Object)null && !mDefaultSize.HasValue)
		{
			mDefaultSize = GetCurrentSize();
		}
	}

	private void OnEnable()
	{
		LanguageTypeService.OnLanguageChanged += OnLanguageChanged;
		Refresh();
	}

	private void OnDisable()
	{
		if (LanguageTypeService != null)
		{
			LanguageTypeService.OnLanguageChanged -= OnLanguageChanged;
		}
	}

	private void OnLanguageChanged(LanguageType languageType)
	{
		Refresh();
	}

	private SizeSetting GetCurrentSize()
	{
		//IL_0038: Unknown result type (might be due to invalid IL or missing references)
		//IL_003d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0048: Unknown result type (might be due to invalid IL or missing references)
		//IL_0055: Unknown result type (might be due to invalid IL or missing references)
		if ((Object)(object)mRectTransform == (Object)null)
		{
			mRectTransform = ((Component)this).GetComponent<RectTransform>();
			if ((Object)(object)mRectTransform == (Object)null)
			{
				return default;
			}
		}
		Vector2 sizeDelta = mRectTransform.sizeDelta;
		return new SizeSetting
		{
			Width = sizeDelta.x,
			Height = sizeDelta.y
		};
	}

	private void Refresh()
	{
		//IL_0046: Unknown result type (might be due to invalid IL or missing references)
		if (!((Object)(object)mRectTransform == (Object)null) && LanguageTypeService != null)
		{
			if (!mDefaultSize.HasValue)
			{
				mDefaultSize = GetCurrentSize();
			}
			LanguageGroup languageGroupByType = LanguageGroupConfig.GetLanguageGroupByType(LanguageTypeService.CurrentLanguage);
			SizeSetting sizeSetting2 = default;
			SizeSetting sizeSetting = ((mLanguageType2Size == null || !mLanguageType2Size.TryGetValue(languageGroupByType, out sizeSetting2)) ? mDefaultSize.Value : sizeSetting2);
			if (!GetCurrentSize().Equals(sizeSetting))
			{
				ApplySize(sizeSetting);
			}
		}
	}

	private void ApplySize(SizeSetting s)
	{
		//IL_0021: Unknown result type (might be due to invalid IL or missing references)
		if (!((Object)(object)mRectTransform == (Object)null))
		{
			mRectTransform.sizeDelta = new Vector2(s.Width, s.Height);
			LayoutElement component = ((Component)this).GetComponent<LayoutElement>();
			if ((Object)(object)component != (Object)null)
			{
				component.preferredWidth = s.Width;
				component.preferredHeight = s.Height;
			}
		}
	}
}

}
