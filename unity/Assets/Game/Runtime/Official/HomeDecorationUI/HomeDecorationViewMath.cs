using System;
namespace Zjcs.Official.HomeDecorationUI
{
internal static class HomeDecorationViewMath
{
	public static float Clamp(float val, float min, float max)
	{
		return Math.Max(min, Math.Min(max, val));
	}
}
}
