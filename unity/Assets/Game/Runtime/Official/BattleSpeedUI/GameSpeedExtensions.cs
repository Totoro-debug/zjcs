namespace Zjcs.Official.BattleSpeedUI
{
using Object=UnityEngine.Object;
using GameUIBase=Zjcs.Official.BattleHudUI.GameUIBase;
using FightPanelModuleBase=Zjcs.Official.BattleHudUI.FightPanelModuleBase;
using IFightMainPanelCommonContext=Zjcs.Official.BattleHudUI.IFightMainPanelCommonContext;
using FightMainPanelExtBehaviour=Zjcs.Official.BattleHudUI.FightMainPanelExtBehaviour;
using EVisibilityOwner=Zjcs.Official.BattleHudUI.EVisibilityOwner;
using ISyncRotateAnimationProvider=Zjcs.Official.BattleHudUI.ISyncRotateAnimationProvider;
using MyFight=Zjcs.Official.BattleHudUI.BattleHudFight;
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CountRedDotImage=Zjcs.Official.WorldUI.WorldCountRedDotImage;
using IStateConfig=Zjcs.Official.World.NativeLabelUI.IStateConfig;
using StateConfigValue=Zjcs.Official.World.NativeLabelUI.StateConfigValue;
using System.Collections.Generic;


public static class BattleSpeedExtensions
{
	public static List<float> GetValidSpeedConfig(this IBattleSpeedBattleSettings setting, IBattleSpeedPlayer player, GamePlayModeType gamePlayModeType)
	{
		if (TryGetBattleSpeedConfigByGamePlayModeType(setting, gamePlayModeType, out var speedConfig))
		{
			return GetValidSpeedConfigImpl(setting, player, speedConfig);
		}
		if (gamePlayModeType != GamePlayModeType.None && TryGetBattleSpeedConfigByGamePlayModeType(setting, GamePlayModeType.None, out speedConfig))
		{
			return GetValidSpeedConfigImpl(setting, player, speedConfig);
		}
		return new List<float>(setting.Speeds);
	}

	private static List<float> GetValidSpeedConfigImpl(IBattleSpeedBattleSettings setting, IBattleSpeedPlayer player, BattleSpeedMode speedConfig)
	{
		List<float> list = new List<float>(4);
		foreach (BattleSpeedEntry speed in speedConfig.Speeds)
		{
			if (!IsLockSpeed(player, speed.Conditions))
			{
				list.Add(setting.Speeds[speed.SpeedIndex]);
			}
		}
		return list;
	}

	public static bool HasGameSpeed(this IBattleSpeedBattleSettings setting, GamePlayModeType gamePlayModeType, IBattleSpeedPlayer player, float speed)
	{
		int num = setting.Speeds.IndexOf(speed);
		if (num == -1)
		{
			return false;
		}
		if (TryGetBattleSpeedConfigByGamePlayModeType(setting, gamePlayModeType, out var speedConfig))
		{
			return HasGameSpeedImpl(speedConfig, player, num);
		}
		if (gamePlayModeType != GamePlayModeType.None && TryGetBattleSpeedConfigByGamePlayModeType(setting, GamePlayModeType.None, out speedConfig))
		{
			return HasGameSpeedImpl(speedConfig, player, num);
		}
		return false;
	}

	private static bool HasGameSpeedImpl(BattleSpeedMode speedConfig, IBattleSpeedPlayer player, int index)
	{
		foreach (BattleSpeedEntry speed in speedConfig.Speeds)
		{
			if (index == speed.SpeedIndex && !IsLockSpeed(player, speed.Conditions))
			{
				return true;
			}
		}
		return false;
	}

	private static bool TryGetBattleSpeedConfigByGamePlayModeType(IBattleSpeedBattleSettings setting, GamePlayModeType gamePlayModeType, out BattleSpeedMode speedConfig)
	{
		speedConfig = null;
		foreach (BattleSpeedMode playModeSpeed in setting.PlayModeSpeeds)
		{
			if (playModeSpeed.Type == gamePlayModeType)
			{
				speedConfig = playModeSpeed;
				return true;
			}
		}
		return false;
	}

	private static bool IsLockSpeed(IBattleSpeedPlayer player, List<int> conditions)
	{
		IBattleSpeedConditions conditionInfoParser = player.Conditions;
		bool result = false;
		foreach (int condition in conditions)
		{
			if (!conditionInfoParser.GetCondition(condition).IsMet(player))
			{
				result = true;
				break;
			}
		}
		return result;
	}

	public static float GetRealTeamGameSpeed(this IBattleSpeedSettings setting, IBattleSpeedPlayer player, GamePlayModeType gamePlayModeType)
	{
		if (TryGetBattleSpeedConfigByGamePlayModeType(setting.Battle, gamePlayModeType, out var speedConfig) && TryGetRealTeamGameSpeedImpl(setting.Battle, player, speedConfig, out var speed))
		{
			return speed;
		}
		if (gamePlayModeType != GamePlayModeType.None && TryGetBattleSpeedConfigByGamePlayModeType(setting.Battle, GamePlayModeType.None, out speedConfig) && TryGetRealTeamGameSpeedImpl(setting.Battle, player, speedConfig, out speed))
		{
			return speed;
		}
		return setting.RealTeamGameSpeed;
	}

	private static bool TryGetRealTeamGameSpeedImpl(IBattleSpeedBattleSettings setting, IBattleSpeedPlayer player, BattleSpeedMode speedConfig, out float speed)
	{
		for (int num = speedConfig.Speeds.Count - 1; num >= 0; num--)
		{
			BattleSpeedEntry gamePlayModeSpeed = speedConfig.Speeds[num];
			if (!IsLockSpeed(player, gamePlayModeSpeed.Conditions))
			{
				speed = setting.Speeds[gamePlayModeSpeed.SpeedIndex];
				return true;
			}
		}
		speed = 1f;
		return false;
	}

	public static bool TryGetGameSpeedByIndex(this IBattleSpeedBattleSettings setting, GamePlayModeType gamePlayModeType, IBattleSpeedPlayer player, int index, out float speed)
	{
		speed = 1f;
		if (TryGetBattleSpeedConfigByGamePlayModeType(setting, gamePlayModeType, out var speedConfig) && setting.TryGetGameSpeedByIndexImpl(speedConfig, player, index, out speed))
		{
			return true;
		}
		if (gamePlayModeType != GamePlayModeType.None && TryGetBattleSpeedConfigByGamePlayModeType(setting, gamePlayModeType, out speedConfig) && setting.TryGetGameSpeedByIndexImpl(speedConfig, player, index, out speed))
		{
			return true;
		}
		return false;
	}

	private static bool TryGetGameSpeedByIndexImpl(this IBattleSpeedBattleSettings setting, BattleSpeedMode speedConfig, IBattleSpeedPlayer player, int index, out float speed)
	{
		foreach (BattleSpeedEntry speed2 in speedConfig.Speeds)
		{
			if (speed2.SpeedIndex == index && !IsLockSpeed(player, speed2.Conditions))
			{
				speed = setting.Speeds[index];
				return true;
			}
		}
		speed = 1f;
		return false;
	}
}

}
