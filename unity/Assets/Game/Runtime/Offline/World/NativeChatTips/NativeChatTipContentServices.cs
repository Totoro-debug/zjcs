using System;
using UnityEngine;
using Zjcs.Official.ChatTips;
using Zjcs.Official.ChatEmoji;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativeChatTips
{
    public sealed class NativeChatTipContentServices:IChatContentServices
    {
        readonly NativeMap14SharedAssemblies shared;
        readonly Func<string,string> text;
        readonly Func<IChatHyperLinkData,int,bool,string> display;
        readonly Func<IChatSystemDetailData,IChatSystemDetailStrategy> detail;
        readonly Func<ChatHyperLinkType,ChatHyperLinkClickHandler> handler;
        public IChatEmojiServices Emoji { get; }
        public Color ChatMentionColor { get; }
        public NativeChatTipContentServices(NativeMap14SharedAssemblies shared,IChatEmojiServices emoji,Color mention,
            Func<string,string> text,Func<IChatHyperLinkData,int,bool,string> display,
            Func<IChatSystemDetailData,IChatSystemDetailStrategy> detail,Func<ChatHyperLinkType,ChatHyperLinkClickHandler> handler)
        {
            this.shared=shared??throw new ArgumentNullException(nameof(shared));Emoji=emoji??throw new ArgumentNullException(nameof(emoji));ChatMentionColor=mention;
            this.text=text??throw new ArgumentNullException(nameof(text));this.display=display??throw new ArgumentNullException(nameof(display));
            this.detail=detail??throw new ArgumentNullException(nameof(detail));this.handler=handler??throw new ArgumentNullException(nameof(handler));
        }
        public string Text(string key)=>text(key);
        public IChatSystemRule Rule(int id)
        {
            var parsers=shared.Shared.GetType("Parsers",true).GetField("Instance").GetValue(null);
            var parser=parsers.GetType().GetProperty("ChatSystemMsgRuleInfoParser").GetValue(parsers)??throw new InvalidOperationException("Load the original system-message rules before enabling tips.");
            var original=parser.GetType().GetMethod("Get",new[]{typeof(int)}).Invoke(parser,new object[]{id});return original==null?null:new RuleData(original);
        }
        public string HyperLinkText(IChatHyperLinkData data,int index,bool detail)=>display(data,index,detail);
        public IChatSystemDetailStrategy CreateSystemDetail(IChatSystemDetailData data)=>detail(data);
        public ChatHyperLinkClickHandler CreateHyperLinkHandler(ChatHyperLinkType type)=>handler(type);
        // No real-player chat transport or replacement is installed. The local
        // system bubble takes the original direct ChangeSkill rule branch.
        public static NativeChatTipContentServices ForLocalSystemMessages(NativeMap14SharedAssemblies shared,IChatEmojiServices emoji,Color mention,Func<string,string> text)
            =>new NativeChatTipContentServices(shared,emoji,mention,text,
                (data,index,detail)=>throw new NotSupportedException("Real-player chat links are excluded by the offline policy."),
                data=>throw new NotSupportedException("Real-player chat detail formatting is excluded by the offline policy."),
                type=>throw new NotSupportedException("Real-player chat interaction is excluded by the offline policy."));
        sealed class RuleData:IChatSystemRule
        {
            readonly object original;public RuleData(object original){this.original=original;}
            public ChatSystemMsgRuleType RuleType=>(ChatSystemMsgRuleType)Convert.ToInt32(NativeMap14SharedPrefabs.Get(original,"RuleType"));
        }
    }
}
