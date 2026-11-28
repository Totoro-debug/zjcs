namespace Zjcs.Official.SystemMessages
{
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using IStateConfig=Zjcs.Official.World.NativeLabelUI.IStateConfig;
using StateConfigValue=Zjcs.Official.World.NativeLabelUI.StateConfigValue;
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public class StateAnimatorData
{
	[Serializable]
	public class ParameterData
	{
		public string ParameterName;

		public AnimatorControllerParameterType ParameterType;

		public int IntValue;

		public float FloatValue;

		public bool BoolValue;
	}

	[Serializable]
	public class ParameterKV
	{
		public StateConfigValue State;

		public ParameterData Parameter;
	}

	public Animator Animator;

	public List<ParameterKV> Parameters;
}

}
