using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;
using Zjcs.Official.BattleSpeedUI;

namespace Zjcs.Offline.BattleSpeedUI
{
    // Selected fields consumed by the original speed UI. No version-dependent loading.
    public sealed class OfflineBattleSpeedCatalog : IBattleSpeedSettings, IBattleSpeedStages,
        IBattleSpeedModes, IBattleSpeedLanguage
    {
        [Serializable] public sealed class Data
        {
            public SpeedSettings Battle;
            public float RealTeamGameSpeed;
            public Limit FunctionLimit;
            public Stage[] Stages;
            public Mode[] Modes;
            public Text[] Texts;
        }
        [Serializable] public sealed class SpeedSettings : IBattleSpeedBattleSettings
        {
            public List<float> Speeds;
            public List<string> SpeedUIs;
            public List<SpeedMode> PlayModeSpeeds;
            public int RecordPlaybackSpeedDefaultIndex;
            List<float> IBattleSpeedBattleSettings.Speeds => Speeds;
            List<string> IBattleSpeedBattleSettings.SpeedUIs => SpeedUIs;
            int IBattleSpeedBattleSettings.RecordPlaybackSpeedDefaultIndex => RecordPlaybackSpeedDefaultIndex;
            List<BattleSpeedMode> IBattleSpeedBattleSettings.PlayModeSpeeds => modes;
            [NonSerialized] internal List<BattleSpeedMode> modes;
        }
        [Serializable] public sealed class SpeedMode { public int Type; public List<SpeedEntry> Speeds; }
        [Serializable] public sealed class SpeedEntry { public int SpeedIndex; public List<int> Conditions; }
        [Serializable] public sealed class Limit { public int Type, Key0, Key1; public LevelCondition Condition; }
        [Serializable] public sealed class LevelCondition { public string _type, Op; public int Level; }
        [Serializable] public sealed class Stage : IBattleSpeedStageInfo
        {
            public int Id, Type;
            public bool JoinInMiddle;
            StageType IBattleSpeedStageInfo.Type => (StageType)Type;
            bool IBattleSpeedStageInfo.JoinInMiddle => JoinInMiddle;
        }
        [Serializable] public sealed class Mode { public int GamePlayMode; public int[] StageTypes; }
        [Serializable] public sealed class Text { public string Key, Value; }
        readonly Data data;
        readonly Dictionary<long, Stage> stages=new Dictionary<long, Stage>();
        readonly Dictionary<StageType, GamePlayModeType> modes=new Dictionary<StageType, GamePlayModeType>();
        readonly Dictionary<string, string> texts=new Dictionary<string, string>(StringComparer.Ordinal);
        public IBattleSpeedBattleSettings Battle => data.Battle;
        public float RealTeamGameSpeed => data.RealTeamGameSpeed;
        public int StageCount => stages.Count;
        public int StageModeCount => modes.Count;

        public static OfflineBattleSpeedCatalog LoadDefault()
        {
            var asset=Resources.Load<TextAsset>("Combat/Speed/current-context");
            if(asset==null)throw new InvalidOperationException("The original speed context is missing.");
            return new OfflineBattleSpeedCatalog(JsonUtility.FromJson<Data>(asset.text));
        }
        public OfflineBattleSpeedCatalog(Data value)
        {
            data=value??throw new ArgumentNullException(nameof(value));
            if(data.Battle?.Speeds==null || data.Battle.SpeedUIs==null || data.Battle.PlayModeSpeeds==null
                || data.Stages==null || data.Modes==null || data.Texts==null
                || data.FunctionLimit?.Condition==null || data.FunctionLimit.Type!=3
                || data.FunctionLimit.Key0!=0 || data.FunctionLimit.Key1!=0
                || data.FunctionLimit.Condition._type!="LevelCondition")
                throw new InvalidOperationException("The original speed context fields are incomplete.");
            data.Battle.modes=new List<BattleSpeedMode>();
            foreach(var mode in data.Battle.PlayModeSpeeds)
            {
                if(mode?.Speeds==null)throw new InvalidOperationException("An original speed mode is incomplete.");
                var entries=new List<BattleSpeedEntry>();
                foreach(var entry in mode.Speeds)
                {
                    if(entry?.Conditions==null)throw new InvalidOperationException("An original speed condition list is incomplete.");
                    entries.Add(new BattleSpeedEntry{SpeedIndex=entry.SpeedIndex,Conditions=entry.Conditions});
                }
                data.Battle.modes.Add(new BattleSpeedMode{Type=(GamePlayModeType)mode.Type,Speeds=entries});
            }
            foreach(var stage in data.Stages)stages.Add(stage.Id,stage);
            foreach(var mode in data.Modes)
                foreach(int stage in mode.StageTypes)modes.Add((StageType)stage,(GamePlayModeType)mode.GamePlayMode);
            foreach(var text in data.Texts)texts.Add(text.Key,ProcessText(text.Value));
            if(stages.Count==0)throw new InvalidOperationException("The original speed stage lookup is empty.");
        }
        public bool TryGet(long id,out IBattleSpeedStageInfo info)
        {
            bool found=stages.TryGetValue(id,out var stage);info=stage;return found;
        }
        public bool IsTeamChallengeStage(StageType type)
        {
            if(type!=StageType.TeamChallenge2V2)return type==StageType.TeamChallenge4V4;
            return true;
        }
        public bool IsDomainTeamChallengeStage(StageType type)
        {
            if(type!=StageType.DomainTeamChallenge2V2)return type==StageType.DomainTeamChallenge4V4;
            return true;
        }
        public GamePlayModeType GetGamePlayModeByStageType(StageType type)
        {
            if(modes.TryGetValue(type,out var mode))return mode;
            return GamePlayModeType.None;
        }
        public bool IsAccelerateLimited(int baseLevel)
        {
            var condition=data.FunctionLimit.Condition;
            // LevelCondition.IsMet -> Formula.Compare<int>; preserve unknown-op fallback.
            bool met;
            switch(condition.Op)
            {
                case ">":met=baseLevel.CompareTo(condition.Level)>0;break;
                case "<":met=baseLevel.CompareTo(condition.Level)<0;break;
                case "=":met=baseLevel.Equals(condition.Level);break;
                case "<=":met=baseLevel.CompareTo(condition.Level)<=0;break;
                case "!=":met=!baseLevel.Equals(condition.Level);break;
                default:met=baseLevel.CompareTo(condition.Level)>=0;break;
            }
            return !met;
        }
        public string GetText(string key)
        {
            if(string.IsNullOrEmpty(key))return string.Empty;
            return texts.TryGetValue(key,out string value)?value:key;
        }
        public string GetTextFormated(string key,params object[] args)
            => string.Format(CultureInfo.CurrentCulture,GetText(key),args);
        public BattleSpeedTextArguments GetBattleAccelerateLimitText()
            => new BattleSpeedTextArguments{Key="function_limit_level",Args=new object[]{data.FunctionLimit.Condition.Level}};
        static string ProcessText(string text)
        {
            if(text.Length>0 && text[0]=='#')text=text.Remove(0,1);
            return text.Replace("\\n","\n").Replace("\"\"","\"");
        }
    }
}
