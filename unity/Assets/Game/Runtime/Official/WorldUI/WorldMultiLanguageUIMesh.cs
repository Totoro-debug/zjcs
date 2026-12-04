namespace Zjcs.Official.WorldUI
{
using Object = UnityEngine.Object;
using LanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;
using UnityEngine;

[RequireComponent(typeof(MeshRenderer))]
public class WorldMultiLanguageUIMesh : WorldMultiLanguageUI
{
	[SerializeField]
	private string mKey;

	[SerializeField]
	private MeshRenderer mMeshRender;

	private IWorldLanguageSpriteHandle mAssetHandle;

	public MeshRenderer MeshRender
	{
		get
		{
			if ((Object)(object)mMeshRender == (Object)null)
			{
				mMeshRender = ((Component)this).GetComponent<MeshRenderer>();
			}
			return mMeshRender;
		}
	}

	private IWorldLanguageGraphicResources mResourceLoader => ResourceLoader;

	private static string GetImagePath(LanguageType languageType, string key)
	{
		return $"Language/{languageType}/{key}";
	}

	public override void Refresh(LanguageType languageType)
	{
		mAssetHandle?.Release(tryUnloadAsset: true);
		mAssetHandle = mResourceLoader.LoadSprite(GetImagePath(languageType, mKey));
		if ((Object)(object)mAssetHandle.Result != (Object)null)
		{
			if ((Object)(object)MeshRender != (Object)null)
			{
				((Renderer)MeshRender).materials[0].mainTexture = (Texture)(object)mAssetHandle.Result.texture;
			}
		}
		else
		{
			mAssetHandle.Release(false);
			mAssetHandle = null;
		}
	}

	protected override void OnDestroy()
	{
		mAssetHandle?.Dispose();
		base.OnDestroy();
	}
}

}
