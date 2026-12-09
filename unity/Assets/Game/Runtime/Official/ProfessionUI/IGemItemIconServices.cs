namespace Zjcs.Official.ProfessionUI {
public interface IGemItemIconServices {
    IProfessionImageResourceLoader Resources { get; }
    int GetRank(IProfessionItemInfo info);
}
internal static class GemItemIconLanguage {
public static string GetInlaidIcon(EquipPos pos)
	{
		return $"UI/Common/Summary_Atlas/Img_Equiptype_{pos}";
	}
}
}
