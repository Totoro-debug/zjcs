// Selected official appearance override; shared by scene and UI owners.
using System.Collections.Generic;
using System.Linq;

namespace Zjcs.Official.ProfessionUI
{

public class AppearanceRuntimeDataOverride : IAppearanceRuntimeDataOverride
{
	private List<int> mMaleOverrideList;
	private readonly SpineSkinInfoParser skinParser;

	private List<int> mFemaleOverrideList;

	public AppearanceRuntimeDataOverride(SpineSkinInfoParser skinParser, List<int> maleOverrideList, List<int> femaleOverrideList)
	{
		this.skinParser = skinParser;
		UpdateOverride(maleOverrideList, femaleOverrideList);
	}

	public AppearanceRuntimeDataOverride(SpineSkinInfoParser skinParser, IEnumerable<int> overrideList)
	{
		List<int> list = overrideList.ToList();
		this.skinParser = skinParser;
		UpdateOverride(list, list);
	}

	public void ApplyOverride(AppearanceRuntimeData runtimeData)
	{
		if (runtimeData == null)
		{
			return;
		}
		List<int> runtimeData2 = GetRuntimeData(runtimeData.Sex);
		if (runtimeData2 == null)
		{
			return;
		}
		SpineSkinInfoParser spineSkinInfoParser = skinParser;
		foreach (int item in runtimeData2)
		{
			SpineSkinInfo spineSkinInfo = spineSkinInfoParser.Get(item);
			runtimeData.SkinMap[spineSkinInfo.SkinType] = spineSkinInfo.SkinName;
		}
	}

	public void CollectOverrideSkins(Sex sex, Dictionary<SkinType, int> result)
	{
		List<int> runtimeData = GetRuntimeData(sex);
		if (runtimeData == null)
		{
			return;
		}
		SpineSkinInfoParser spineSkinInfoParser = skinParser;
		foreach (int item in runtimeData)
		{
			SpineSkinInfo spineSkinInfo = spineSkinInfoParser.Get(item);
			result[spineSkinInfo.SkinType] = item;
		}
	}

	public void UpdateOverride(List<int> maleOverrideList, List<int> femaleOverrideList)
	{
		mMaleOverrideList = maleOverrideList;
		mFemaleOverrideList = femaleOverrideList;
	}

	private List<int> GetRuntimeData(Sex sex)
	{
		if (sex != Sex.Male)
		{
			return mFemaleOverrideList;
		}
		return mMaleOverrideList;
	}

	public static AppearanceRuntimeDataOverride CreateAppearanceOverride(SpineSkinInfoParser skinParser, List<int> maleOverrideList, List<int> femaleOverrideList)
	{
		return new AppearanceRuntimeDataOverride(skinParser, maleOverrideList, femaleOverrideList);
	}
}

}
