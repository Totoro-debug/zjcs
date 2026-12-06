using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.HomeCountControlsUI;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;

public class CountRedDotImage : CountRedDotBase
{
	private const int mSingleDigitSize = 26;

	private const int mTenDigitSize = 22;

	public override void SetCount(long count)
	{
		if (count <= 10)
		{
			mCountLanguage.FontSize = 26f;
		}
		else
		{
			mCountLanguage.FontSize = 22f;
		}
		mCountLanguage.SetKey("{0}", (count > 99 ? string.Format(mCountLanguage.Localizer("ui_common_count_plus"), 99L) : count.ToString()));
	}
}

}
