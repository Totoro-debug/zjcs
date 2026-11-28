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
using System.Collections.Generic;
using UnityEngine;

public class FightMainPanelSpeedUI : GameUIBase, ISyncRotateAnimationProvider, IBattleSpeedBound
{
	public IBattleSpeedServices SpeedServices { protected get; set; }
	public enum EUpdateSpeedType
	{
		None,
		Net,
		UpdateLogic
	}

	public FightMainPanelItem Item;

	public MultiLanguageText mySpeedText;

	public Transform SyncRotateObject;

	private bool mIsLock;

	private bool mIsMember;

	private bool mIsRealTeam;

	private bool mIsJoinInMiddle;

	private bool mIsTeamChallenge;

	private bool mIsInGameMatch;

	private bool mIsBattleRoyale;

	private bool mIsFreeBattle;

	private IBattleSpeedFightComponent mFightComponent;

	private bool mIsPlayback;

	private EUpdateSpeedType mUpdateSpeedType = EUpdateSpeedType.Net;

	private Dictionary<EUpdateSpeedType, Action<float>> mUpdateTypeToAction;

	private List<float> mValidSpeeds;

	private List<string> mValidSpeedTexts;

	public IBattleSpeedGamePlayManager mGamePlayManager { private get; set; }

	public void SetUpdateSpeedType(EUpdateSpeedType updateSpeedType)
	{
		if (updateSpeedType != EUpdateSpeedType.None)
		{
			mUpdateSpeedType = updateSpeedType;
		}
	}

	private void Awake()
	{
		mUpdateTypeToAction = new Dictionary<EUpdateSpeedType, Action<float>>
		{
			{
				EUpdateSpeedType.Net,
				UpdateSpeedByNet
			},
			{
				EUpdateSpeedType.UpdateLogic,
				UpdateLogicSpeed
			}
		};
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mFightComponent = ((IBattleSpeedFightComponent)myGame.Component);
		mIsPlayback = SpeedServices.Players.GameData.IsGamePlayback;
		InitValidGameSpeeds();
		if (mIsPlayback)
		{
			SetUpdateSpeedType(EUpdateSpeedType.UpdateLogic);
			mFightComponent.Speed = mValidSpeeds[SpeedServices.Settings.Battle.RecordPlaybackSpeedDefaultIndex];
		}
		Item.SetClickedAction(OnSwitchBtnClicked);
		mFightComponent.OnSpeedUpdate += new Action(OnGameSpeedUpdate);
		mGamePlayManager.OnPlayGameFinished += OnPlayGameFinished;
		SpeedServices.Players.OnTeamUpdate.AddListener(OnTeamUpdate);
		RefreshLock();
		OnGameSpeedUpdate();
	}

	protected override void OnDisableAndInited()
	{
		if (mFightComponent != null)
		{
			mFightComponent.OnSpeedUpdate -= new Action(OnGameSpeedUpdate);
		}
		if (SpeedServices.Players != null)
		{
			SpeedServices.Players.OnTeamUpdate.RemoveListener(OnTeamUpdate);
		}
		mGamePlayManager.OnPlayGameFinished -= OnPlayGameFinished;
		ResetTimeScale();
		base.OnDisableAndInited();
	}

	private void OnGameSpeedUpdate()
	{
		RefreshSpeed();
	}

	private void OnPlayGameFinished()
	{
		ResetTimeScale();
	}

	private void OnTeamUpdate()
	{
		RefreshLock();
	}

	private void OnSwitchBtnClicked()
	{
		if (mIsPlayback)
		{
			float speed = mFightComponent.Speed;
			List<float> speeds = mValidSpeeds;
			SwitchSpeed(speeds, speed);
		}
		else if (!mIsTeamChallenge)
		{
			if (mIsLock)
			{
				BattleSpeedTextArguments limitTextWrap = SpeedServices.Language.GetBattleAccelerateLimitText();
				SpeedServices.Messages.SystemMsg(SpeedServices.Language.GetTextFormated(limitTextWrap.Key, limitTextWrap.Args));
			}
			else if (mIsInGameMatch)
			{
				SpeedServices.Messages.SystemMsg(SpeedServices.Language.GetText("ui_game_speed_change_tip_in_match_text"));
			}
			else if (mIsRealTeam)
			{
				SpeedServices.Messages.SystemMsg(SpeedServices.Language.GetText("ui_game_speed_ui_tip_text"));
			}
			else if (mIsMember)
			{
				SpeedServices.Messages.ShowErrText(6105, null, false);
			}
			else if (mIsJoinInMiddle)
			{
				SpeedServices.Messages.SystemMsg(SpeedServices.Language.GetText("ui_game_speed_tip_join_cause_text"));
			}
			else if (mIsBattleRoyale)
			{
				SpeedServices.Messages.SystemMsg(SpeedServices.Language.GetText("ui_game_speed_tip_join_cause_text"));
			}
			else if (mIsFreeBattle)
			{
				SpeedServices.Messages.SystemMsg(SpeedServices.Language.GetText("ui_game_speed_tip_join_cause_text"));
			}
			else
			{
				float speed2 = mFightComponent.Speed;
				SwitchSpeed(mValidSpeeds, speed2);
			}
		}
	}

	private void SwitchSpeed(List<float> speeds, float nowSpeed)
	{
		int num = speeds.IndexOf(nowSpeed);
		num++;
		num %= speeds.Count;
		float obj = speeds[num];
		mUpdateTypeToAction[mUpdateSpeedType](obj);
	}

	private void RefreshSpeed()
	{
		float speed = mFightComponent.Speed;
		mySpeedText.SetKey("{0}", "x" + GetSpeedUIText(speed));
		bool flag = speed <= 1f;
		Item.StateSwitcher.SetState(!flag);
	}

	private void RefreshLock()
	{
		IBattleSpeedPlayerGame gameData = SpeedServices.Players.GameData;
		if (gameData.IsGamePlayback)
		{
			Item.SetLocked(locked: false);
			return;
		}
		mIsLock = SpeedServices.MainPlayer != null && SpeedServices.MainPlayer.IsBattleAccelerateLimited();
		mIsRealTeam = SpeedServices.MainTeam != null;
		IBattleSpeedStageInfo stageInfo = mFightComponent.StageInfo;
		mIsJoinInMiddle = stageInfo.JoinInMiddle;
		mIsTeamChallenge = SpeedServices.Stages.IsTeamChallengeStage(stageInfo.Type) || SpeedServices.Stages.IsDomainTeamChallengeStage(stageInfo.Type);
		IBattleSpeedRoleCharacter gameCharacter = gameData.GameCharacter;
		if (gameCharacter != null)
		{
			mIsMember = gameCharacter.Character.IsMember;
		}
		mIsInGameMatch = mFightComponent.FightCreateMode == FightCreateModeType.Match;
		mIsBattleRoyale = stageInfo.Type == StageType.BattleRoyale;
		mIsFreeBattle = stageInfo.Type == StageType.FreeBattle;
		Item.SetLocked(mIsLock || mIsMember || mIsRealTeam || mIsJoinInMiddle || mIsTeamChallenge || mIsInGameMatch || mIsBattleRoyale || mIsFreeBattle);
	}

	private void ResetTimeScale()
	{
		mGamePlayManager.ResetTimeScale();
	}

	private void UpdateSpeedByNet(float speed)
	{
		if (speed > SpeedServices.MaxSpeed)
		{
			SpeedServices.Messages.WarnSpeedOutOfRange(speed, SpeedServices.MaxSpeed);
		}
		else
		{
			StageType stageType = StageType.None;
			if (SpeedServices.Stages.TryGet(((IBattleSpeedFightComponent)myGame.Component).StageId, out var info))
			{
				stageType = info.Type;
			}
			SpeedServices.Requests.ChangeSpeed(new BattleSpeedChangeRequest
			{
				StageType = stageType,
				Speed = speed
			}).OnSuccess += (object obj) =>
			{
				((IBattleSpeedFightComponent)myGame.Component).Speed = speed;
			};
		}
	}

	private void UpdateLogicSpeed(float speed)
	{
		((IBattleSpeedFightComponent)myGame.Component).Speed = speed;
	}

	public Transform GetSyncObject()
	{
		return SyncRotateObject;
	}

	public void InitValidGameSpeeds()
	{
		IBattleSpeedBattleSettings battle = SpeedServices.Settings.Battle;
		GamePlayModeType gamePlayModeType = GamePlayModeType.None;
		IBattleSpeedStageInfo info;
		if (mIsPlayback)
		{
			gamePlayModeType = GamePlayModeType.RecordPlayback;
		}
		else if (SpeedServices.Stages.TryGet(((IBattleSpeedFightComponent)myGame.Component).StageId, out info))
		{
			gamePlayModeType = SpeedServices.Modes.GetGamePlayModeByStageType(info.Type);
		}
		mValidSpeeds = battle.GetValidSpeedConfig(SpeedServices.MainPlayer, gamePlayModeType);
		mValidSpeedTexts = new List<string>(mValidSpeeds.Count);
		foreach (float mValidSpeed in mValidSpeeds)
		{
			int num = battle.Speeds.IndexOf(mValidSpeed);
			if (num >= 0 && num < battle.SpeedUIs.Count)
			{
				mValidSpeedTexts.Add(battle.SpeedUIs[num]);
			}
			else
			{
				mValidSpeedTexts.Add($"{(int)Math.Round(mValidSpeed, MidpointRounding.AwayFromZero)}");
			}
		}
	}

	public string GetSpeedUIText(float speed)
	{
		_ = SpeedServices.Settings.Battle;
		int num = mValidSpeeds.IndexOf(speed);
		if (num >= 0 && num < mValidSpeedTexts.Count)
		{
			return mValidSpeedTexts[num];
		}
		return $"{(int)Math.Round(speed, MidpointRounding.AwayFromZero)}";
	}
}

}
