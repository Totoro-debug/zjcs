using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ChatEmoji;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.ChatTips
{
    public interface IChatInfo
    {
        long Id { get; }
        long Sender { get; }
        int ChannelType { get; }
        ChatMsgType MsgType { get; }
        ChatContentType ContentType { get; }
        IChatContentData Content { get; }
        Dictionary<int,IChatHyperLinkData> HyperLinkInfos { get; }
        Dictionary<long,string> MentionedPlayers { get; }
    }
    public interface IChatContentData { }
    public interface IChatContentDataDialog:IChatContentData { string Dialog { get; } }
    public interface IChatContentDataEmoji:IChatContentData { int EmojiId { get; } }
    public interface IChatContentDataSendRedPacket:IChatContentData { }
    public interface IChatContentDataSystem:IChatContentData { IChatSystemDetailData Data { get; } }
    public interface IChatSystemDetailData { int SystemRuleId { get; } }
    public interface IChatHyperLinkData { ChatHyperLinkType Type { get; } }
    public interface IChatSystemRule { ChatSystemMsgRuleType RuleType { get; } }
    public interface IChatSystemDetailStrategy
    {
        void SetContent(IChatSystemDetailData data,Action<string> callback);
        void ClearCallback();
    }
    public interface IChatContentServices
    {
        IChatEmojiServices Emoji { get; }
        Color ChatMentionColor { get; }
        string Text(string key);
        IChatSystemRule Rule(int id);
        string HyperLinkText(IChatHyperLinkData data,int index,bool detail);
        IChatSystemDetailStrategy CreateSystemDetail(IChatSystemDetailData data);
        ChatHyperLinkClickHandler CreateHyperLinkHandler(ChatHyperLinkType type);
    }
    public interface IChatTipInstantiation
    {
        ChatMsgTip Instantiate(ChatMsgTip prefab,Transform parent);
    }
}
