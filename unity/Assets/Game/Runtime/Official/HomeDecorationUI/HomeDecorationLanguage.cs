using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeEntityCreation;
namespace Zjcs.Official.HomeDecorationUI
{
public static class HomeDecorationLanguage
{
	public static string GetFurnitureNameKey(EFurniture furniture)
	{
		return $"Efurniture.{furniture}";
	}

	public static string GetHomeThemeNameKey(HomeThemeType themeType)
	{
		return string.Format("{0}.{1}", "HomeThemeType", themeType);
	}

	public static string GetHomeEnvironmentNameKey(HomeEnvironmentType environmentType)
	{
		return string.Format("{0}.{1}", "HomeEnvironmentType", environmentType);
	}
}
}
