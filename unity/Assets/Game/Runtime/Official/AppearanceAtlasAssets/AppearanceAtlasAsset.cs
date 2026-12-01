using System.Collections.Generic;
using Spine;
using Spine.Unity;
using UnityEngine;

namespace Zjcs.Official.AppearanceAtlasAssets
{

public class AppearanceAtlasAsset : AtlasAssetBase
{
	[SerializeField]
	private BoundResourceAssetProxy<SpineAtlasAsset> mSourceAtlasAsset = new BoundResourceAssetProxy<SpineAtlasAsset>();

	private SpineAtlasAsset mSource;

	private SpineAtlasAsset Source
	{
		get
		{
			if ((Object)(object)mSource == (Object)null)
			{
				mSource = mSourceAtlasAsset.Load();
			}
			return mSource;
		}
	}

	public override Material PrimaryMaterial => ((AtlasAssetBase)Source).PrimaryMaterial;

	public override IEnumerable<Material> Materials => ((AtlasAssetBase)Source).Materials;

	public override int MaterialCount => ((AtlasAssetBase)Source).MaterialCount;

	public override bool IsLoaded => ((AtlasAssetBase)Source).IsLoaded;

	public override void Clear()
	{
		if ((Object)(object)mSource != (Object)null)
		{
			((AtlasAssetBase)mSource).Clear();
		}
	}

	public override Atlas GetAtlas(bool onlyMetaData = false)
	{
		return ((AtlasAssetBase)Source).GetAtlas(onlyMetaData);
	}

    // The local resource host supplies the original proxy's scene service.
    public string SourceGuid => mSourceAtlasAsset.Guid;
    public void BindResourceLoader(Zjcs.Official.HomeHudUI.IHomeHudResourceLoader loader)
        => mSourceAtlasAsset.Loader = loader;
}

}
