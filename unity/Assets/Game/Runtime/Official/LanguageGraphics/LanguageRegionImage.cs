namespace Zjcs.Official.LanguageGraphics
{
using Object = UnityEngine.Object;
using LanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.World.NativeMap13Labels;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.WorldUI;
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(Image))]
public class LanguageRegionImage : WorldMultiLanguageUI
{
	[SerializeField]
	private LanguageRegionImageConfig mConfig;

	private Image Image => ((Component)this).gameObject.GetComponent<Image>();

	public override void Refresh(LanguageType languageType)
	{
		//IL_000c: Unknown result type (might be due to invalid IL or missing references)
		Image.sprite = mConfig.GetSprite(languageType);
	}
}

}
