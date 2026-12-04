namespace Zjcs.Official.WorldUI
{
using Object = UnityEngine.Object;
using LanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;
using System;
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(Image))]
public class WorldMultiLanguageImage : WorldMultiLanguageUI
{
	[SerializeField]
	private string mKey;

	private Image mImage;

	private IWorldLanguageSpriteHandle mAssetHandle;

	public bool HasImage { get; private set; }

	public string Key => mKey;

	public Image Image
	{
		get
		{
			if ((Object)(object)mImage == (Object)null)
			{
				mImage = ((Component)this).GetComponent<Image>();
			}
			return mImage;
		}
	}

	private IWorldLanguageGraphicResources mResourceLoader => ResourceLoader;

	public event Action<bool> OnImageStateChanged;

	public void SetKey(string key)
	{
		if (!string.Equals(mKey, key, StringComparison.Ordinal))
		{
			mKey = key;
			if (mLanguageTypeService != null)
			{
				Refresh(mLanguageTypeService.CurrentLanguage);
			}
		}
	}

	public static bool ContainsPngExtension(string path)
	{
		if (string.IsNullOrEmpty(path))
		{
			return false;
		}
		return path.IndexOf(".png", StringComparison.OrdinalIgnoreCase) >= 0;
	}

	public override void Refresh(LanguageType languageType)
	{
		if (string.IsNullOrEmpty(mKey))
		{
			HideImage();
			return;
		}
        if (!ContainsPngExtension(mKey)) Debug.LogError("WorldMultiLanguageImage 多语言图片路径必须包含 .png 扩展名。gameObject:" + name + ", key:" + mKey);
        if (mResourceLoader == null || mLanguageTypeService == null)
            Debug.LogError("WorldMultiLanguageImage 依赖注入未就绪，无法加载图片。path:" + gameObject + ", key:" + mKey);
        else
        {
			mAssetHandle?.Release(tryUnloadAsset: true);
			mAssetHandle = WorldLanguageImagePathUtils.LoadSprite(mResourceLoader, languageType, mKey);
			Image.sprite = mAssetHandle.Result;
			HasImage = (Object)(object)Image.sprite != (Object)null;
			((Behaviour)Image).enabled = HasImage;
			FireOnImageStateChanged(HasImage);
		}
	}

	private void HideImage()
	{
		Image.sprite = null;
		((Behaviour)Image).enabled = false;
		HasImage = false;
		FireOnImageStateChanged(hasImage: false);
	}

	private void FireOnImageStateChanged(bool hasImage)
	{
		OnImageStateChanged?.Invoke(hasImage);
	}

	protected override void OnDestroy()
	{
		mAssetHandle?.Dispose();
		base.OnDestroy();
	}
}

}
