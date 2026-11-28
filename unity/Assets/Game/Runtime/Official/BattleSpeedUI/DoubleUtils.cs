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
using System;


public static class DoubleUtils
{
	private const double kPercentEpsilon = 1E-06;

	public static double NormalizePercent(double value)
	{
		return Math.Round(value, 6, MidpointRounding.AwayFromZero);
	}

	public static bool PercentEqual(double a, double b)
	{
		if (a != b)
		{
			return Math.Abs(a - b) <= 1E-06;
		}
		return true;
	}

	public static bool PercentGreaterThan(double a, double b)
	{
		if (a > b)
		{
			return !PercentEqual(a, b);
		}
		return false;
	}

	public static bool PercentGreaterThanOrEqual(double a, double b)
	{
		if (!(a > b))
		{
			return PercentEqual(a, b);
		}
		return true;
	}

	public static bool PercentLessThan(double a, double b)
	{
		if (a < b)
		{
			return !PercentEqual(a, b);
		}
		return false;
	}

	public static bool PercentLessThanOrEqual(double a, double b)
	{
		if (!(a < b))
		{
			return PercentEqual(a, b);
		}
		return true;
	}

	public static bool IsEqual(double a, double b)
	{
		if (a != b)
		{
			return Math.Abs(a - b) < double.Epsilon;
		}
		return true;
	}

	public static bool GreaterThan(double a, double b)
	{
		if (a > b)
		{
			return !IsEqual(a, b);
		}
		return false;
	}

	public static bool GreaterThanOrEqual(double a, double b)
	{
		if (!(a > b))
		{
			return IsEqual(a, b);
		}
		return true;
	}

	public static bool IsZero(double a)
	{
		return Math.Abs(a) < double.Epsilon;
	}

	public static bool LessThan(double a, double b)
	{
		if (a < b)
		{
			return !IsEqual(a, b);
		}
		return false;
	}

	public static bool LessThanOrEqual(double a, double b)
	{
		if (!(a < b))
		{
			return IsEqual(a, b);
		}
		return true;
	}
}

}
