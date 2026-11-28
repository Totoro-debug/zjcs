using System;
using System.Collections.Generic;
namespace CurrentSpeedReference
{
    // Test inputs project only fields consumed by the unmodified official methods below.
    public enum GamePlayModeType {None=0}
    public sealed class BattleSettings
    {
        public List<float> Speeds=new List<float>();
        public List<string> SpeedUIs=new List<string>();
        public List<GamePlayModeBattleSpeed> PlayModeSpeeds=new List<GamePlayModeBattleSpeed>();
    }
    public sealed class GamePlayModeBattleSpeed
    {public GamePlayModeType Type;public List<GamePlayModeSpeed> Speeds=new List<GamePlayModeSpeed>();}
    public sealed class GamePlayModeSpeed {public int SpeedIndex;public List<int> Conditions=new List<int>();}
    public sealed class Player
    {
        public Func<int,bool> Condition;
        public readonly List<int> Calls=new List<int>();
        public bool Check(int id) {Calls.Add(id);return Condition(id);}
    }
    public sealed class ConditionInfoParser
    {public Condition GetCondition(int id)=>new Condition(id);}
    public sealed class Condition
    {
        readonly int id;
        public Condition(int id) {this.id=id;}
        public bool IsMet(Player player)=>player.Check(id);
    }
    public sealed class Parsers
    {
        public static readonly Parsers Instance=new Parsers();
        public readonly ConditionInfoParser ConditionInfoParser=new ConditionInfoParser();
    }
}
