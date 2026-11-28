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
using UnityEngine;

[Serializable]
public class StateAnimatorConfig : IStateConfig
{
	[SerializeField]
	private StateAnimatorData mStateAnimatorData;

	public void SetState(StateConfigValue state)
	{
		if (mStateAnimatorData == null)
		{
			return;
		}
		foreach (StateAnimatorData.ParameterKV parameter in mStateAnimatorData.Parameters)
		{
			if ((int)parameter.State != (int)state)
			{
				continue;
			}
			AnimatorControllerParameterType parameterType = parameter.Parameter.ParameterType;
			switch ((int)parameterType - 1)
			{
			case 0:
				mStateAnimatorData.Animator.SetFloat(parameter.Parameter.ParameterName, parameter.Parameter.FloatValue);
				continue;
			case 2:
				mStateAnimatorData.Animator.SetInteger(parameter.Parameter.ParameterName, parameter.Parameter.IntValue);
				continue;
			case 3:
				mStateAnimatorData.Animator.SetBool(parameter.Parameter.ParameterName, parameter.Parameter.BoolValue);
				continue;
			case 1:
				continue;
			}
			if ((int)parameterType != 9)
			{
				continue;
			}
			AnimatorControllerParameter[] parameters = mStateAnimatorData.Animator.parameters;
			foreach (AnimatorControllerParameter val in parameters)
			{
				if ((int)val.type == 9)
				{
					mStateAnimatorData.Animator.ResetTrigger(val.name);
				}
			}
			mStateAnimatorData.Animator.SetTrigger(parameter.Parameter.ParameterName);
		}
		if (((Behaviour)mStateAnimatorData.Animator).isActiveAndEnabled)
		{
			mStateAnimatorData.Animator.Update(0f);
		}
	}

	public void Clear()
	{
	}
}

}
