namespace Zjcs.Official.WorldUI
{
using Object = UnityEngine.Object;
using LanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;
using UnityEngine;

public static class WorldLanguageImagePathUtils
{
	public const string kDefaultLanguageFolder = "default";

	private const string kRuntimeLocationRoot = "Language";

	private static readonly string[] kAssetRoots = new string[2] { "Assets/Image/Language", "Assets/Launch/Image/Language" };

	public static IWorldLanguageSpriteHandle LoadSprite(IWorldLanguageGraphicResources resourceLoader, LanguageType languageType, string key)
	{
		IWorldLanguageSpriteHandle assetOperationHandle = LoadFromFolder(resourceLoader, languageType.ToString(), key);
		if ((Object)(object)assetOperationHandle.Result != (Object)null)
		{
			return assetOperationHandle;
		}
		assetOperationHandle.Release(tryUnloadAsset: true);
		return LoadFromFolder(resourceLoader, "default", key);
	}

	private static IWorldLanguageSpriteHandle LoadFromFolder(IWorldLanguageGraphicResources resourceLoader, string folderName, string key)
	{
		IWorldLanguageSpriteHandle assetOperationHandle = resourceLoader.LoadSprite("Language/" + folderName + "/" + key);
		if ((Object)(object)assetOperationHandle.Result != (Object)null)
		{
			return assetOperationHandle;
		}
		for (int i = 0; i < kAssetRoots.Length; i++)
		{
			assetOperationHandle.Release(tryUnloadAsset: true);
			assetOperationHandle = resourceLoader.LoadSprite(kAssetRoots[i] + "/" + folderName + "/" + key);
			if ((Object)(object)assetOperationHandle.Result != (Object)null)
			{
				return assetOperationHandle;
			}
		}
		return assetOperationHandle;
	}
}

}
