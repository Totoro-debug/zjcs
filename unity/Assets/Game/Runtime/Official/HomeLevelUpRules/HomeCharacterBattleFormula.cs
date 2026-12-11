// Selected original current source implementation; explicit configuration and logging boundaries.
using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using Zjcs.Official.HomeIncomeRules;
using Zjcs.Official.HomeExperienceRules;
namespace Zjcs.Official.HomeLevelUpRules
{
public sealed class HomeCharacterBattleFormula
{
    private readonly HomeCharacterBattleTables Tables;
    public HomeCharacterBattleFormula(HomeCharacterBattleTables tables) { Tables = tables ?? throw new ArgumentNullException(nameof(tables)); }
	private readonly struct AddCharacterPropsVisitor : IPropVisitor
	{
		private readonly HomeCharacterBattleFormula mHandler;

		private readonly Dictionary<PropType, long> mProps;

		private readonly bool mBattlePropsOnly;

		public void Visit(PropType propType, long value)
		{
			mHandler.AddCharacterPropInPlace(mProps, propType, value, mBattlePropsOnly);
		}

		public AddCharacterPropsVisitor(HomeCharacterBattleFormula handler, Dictionary<PropType, long> props, bool battlePropsOnly)
		{
			mHandler = handler;
			mProps = props;
			mBattlePropsOnly = battlePropsOnly;
		}
}
	private readonly struct MergePropsVisitor : IPropVisitor
	{
		private readonly Dictionary<PropType, long> mProps;

		public void Visit(PropType propType, long value)
		{
			if (!mProps.TryGetValue(propType, out var value2))
			{
				mProps.Add(propType, value);
			}
			else
			{
				mProps[propType] = value2 + value;
			}
		}

		public MergePropsVisitor(Dictionary<PropType, long> props)
		{
			mProps = props;
		}
}
	public Dictionary<PropType, long> CalcCharacterBattlePropsWithoutProfession(int level, SubRank subRank)
	{
		Dictionary<PropType, long> dictionary = new Dictionary<PropType, long>();
		CalcCharacterBattlePropsWithoutProfession(level, subRank, dictionary, battlePropsOnly: false);
		return dictionary;
	}

	private void CalcCharacterBattlePropsWithoutProfession(int level, SubRank subRank, Dictionary<PropType, long> props, bool battlePropsOnly)
	{
		props.Clear();
		LevelPropParser levelPropParser = Tables.LevelPropParser;
		IReadOnlyDictionary<PropType, long> props2 = levelPropParser.GetProps(Tables.Settings.PlayerLevelBattlePropId, level);
		IReadOnlyDictionary<PropType, long> props3 = levelPropParser.GetProps(Tables.Settings.PlayerSubRankBattlePropId, (int)subRank);
		if (props2 != null)
		{
			MergeCharacterPropsInPlace(props, props2, battlePropsOnly);
			MergeCharacterPropsInPlace(props, props3, battlePropsOnly);
		}
		int playerFightRolePropGroupId = Tables.Settings.PlayerFightRolePropGroupId;
		RolePropGroupInfo rolePropGroupInfo = Tables.RolePropGroupInfoParser.Get(playerFightRolePropGroupId, subRank);
		if (rolePropGroupInfo != null)
		{
			Dictionary<PropType, long> dictionary = DictionaryPool<PropType, long>.Rent();
			rolePropGroupInfo.GetProps(level, dictionary);
			MergeCharacterPropsInPlace(props, dictionary, battlePropsOnly);
			DictionaryPool<PropType, long>.Return(dictionary);
		}
	}

	public Dictionary<PropType, long> CalcCharacterBattleProps(Profession pro, IDictionary<Profession, int> professionLevels, int level, SubRank jingJie)
	{
		Dictionary<PropType, long> dictionary = new Dictionary<PropType, long>();
		CalcCharacterBattleProps(pro, professionLevels, level, jingJie, dictionary, battlePropsOnly: false);
		return dictionary;
	}

	private void CalcCharacterBattleProps(Profession pro, IDictionary<Profession, int> professionLevels, int level, SubRank jingJie, Dictionary<PropType, long> props, bool battlePropsOnly)
	{
		CalcCharacterBattlePropsWithoutProfession(level, jingJie, props, battlePropsOnly);
		if (professionLevels != null)
		{
			AppendTotalProfessionLevelProps(professionLevels, props, battlePropsOnly);
		}
		AppendProfessionFeatureProps(pro, props, battlePropsOnly);
	}

	public Dictionary<PropType, long> CalcTotalProfessionLevelProps(IDictionary<Profession, int> dict)
	{
		Dictionary<PropType, long> dictionary = new Dictionary<PropType, long>();
		AppendTotalProfessionLevelProps(dict, dictionary, battlePropsOnly: false);
		return dictionary;
	}

	private void AppendTotalProfessionLevelProps(IDictionary<Profession, int> dict, Dictionary<PropType, long> props, bool battlePropsOnly)
	{
		ProfessionBaseInfoParser professionBaseInfoParser = Tables.ProfessionBaseInfoParser;
		LevelPropParser levelPropParser = Tables.LevelPropParser;
		AddCharacterPropsVisitor visitor = new AddCharacterPropsVisitor(this, props, battlePropsOnly);
		foreach (KeyValuePair<Profession, int> item in dict)
		{
			int levelPropId = professionBaseInfoParser.Get(item.Key).LevelPropId;
			levelPropParser.GetProps(levelPropId, item.Value).VisitProps(ref visitor);
		}
	}

	public Dictionary<PropType, long> CalcProfessionFeatureProps(Profession pro)
	{
		Dictionary<PropType, long> dictionary = new Dictionary<PropType, long>();
		AppendProfessionFeatureProps(pro, dictionary, battlePropsOnly: false);
		return dictionary;
	}

	private void AppendProfessionFeatureProps(Profession pro, Dictionary<PropType, long> props, bool battlePropsOnly)
	{
		if (pro == Profession.None)
		{
			return;
		}
		foreach (KeyValuePair<PropType, long> featureProp in Tables.ProfessionBaseInfoParser.Get(pro).FeatureProps)
		{
			AddCharacterPropInPlace(props, featureProp.Key, featureProp.Value, battlePropsOnly);
		}
	}

	private void MergeCharacterPropsInPlace(Dictionary<PropType, long> props, IReadOnlyDictionary<PropType, long> addProps, bool battlePropsOnly)
	{
		if (!battlePropsOnly)
		{
			MergePropsInPlace(props, addProps);
		}
		else if (addProps != null && addProps.Count != 0)
		{
			AddCharacterPropsVisitor visitor = new AddCharacterPropsVisitor(this, props, battlePropsOnly: true);
			addProps.VisitProps(ref visitor);
		}
	}

	private void AddCharacterPropInPlace(Dictionary<PropType, long> props, PropType propType, long value, bool battlePropsOnly)
	{
		if (!battlePropsOnly || Tables.PropCfgInfoParser.IsBattleProp(propType))
		{
			AddProp(props, propType, value);
		}
	}

	public long GetRawProp(Dictionary<PropType, long> props, PropType type)
	{
		if (props == null || !props.TryGetValue(type, out var value))
		{
			return 0L;
		}
		return value;
	}

	public Dictionary<PropType, long> AddProps(IReadOnlyDictionary<PropType, long> props, IReadOnlyDictionary<PropType, long> addProps)
	{
		Dictionary<PropType, long> dictionary = new Dictionary<PropType, long>();
		if (props == null)
		{
			return dictionary;
		}
		MergePropsInPlace(dictionary, props);
		if (addProps == null)
		{
			return dictionary;
		}
		foreach (KeyValuePair<PropType, long> addProp in addProps)
		{
			AddProp(dictionary, addProp.Key, addProp.Value);
		}
		return dictionary;
	}

	public void AddProp(Dictionary<PropType, long> props, PropType propType, long value)
	{
		props[propType] = GetRawProp(props, propType) + value;
	}

	public void MergePropsInPlace(Dictionary<PropType, long> dest, IReadOnlyDictionary<PropType, long> add)
	{
		if (dest == null)
		{

			HomeLevelUpDiagnostics.Error("BattleFormulaHandler original input error");
		}
		if (add != null && add.Count != 0)
		{
			MergePropsVisitor visitor = new MergePropsVisitor(dest);
			add.VisitProps(ref visitor);
		}
	}
}

}
