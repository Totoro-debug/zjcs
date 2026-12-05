using System;
using System.Collections;
using System.Collections.Generic;
using Zjcs.Official.ChatTips;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativeChatTips
{
    public sealed class NativeChatInfo:IChatInfo
    {
        readonly NativeMap14SharedAssemblies shared;
        object lastContent,lastLinks;
        IChatContentData content;
        Dictionary<int,IChatHyperLinkData> links;
        readonly Dictionary<object,IChatHyperLinkData> linkValues=new Dictionary<object,IChatHyperLinkData>();
        public object Original { get; }
        public NativeChatInfo(NativeMap14SharedAssemblies shared,object original)
        {
            this.shared=shared??throw new ArgumentNullException(nameof(shared));
            if(original==null||!shared.CommonType("ChatInfo").IsInstanceOfType(original))throw new ArgumentException("Bind the original shared ChatInfo.",nameof(original));
            Original=original;
        }
        static object Get(object owner,string name)=>NativeMap14SharedPrefabs.Get(owner,name);
        public long Id=>(long)Get(Original,"Id");
        public long Sender=>(long)Get(Original,"Sender");
        public int ChannelType=>Convert.ToInt32(Get(Original,"ChannelType"));
        public ChatMsgType MsgType=>(ChatMsgType)Convert.ToInt32(Get(Original,"MsgType"));
        public ChatContentType ContentType=>(ChatContentType)Convert.ToInt32(Get(Original,"ContentType"));
        public IChatContentData Content
        {
            get
            {
                var value=Get(Original,"Content");if(ReferenceEquals(value,lastContent))return content;
                lastContent=value;
                if(value==null)return content=null;
                if(shared.CommonType("ChatContentDataDialog").IsInstanceOfType(value))return content=new DialogData(value);
                if(shared.CommonType("ChatContentDataEmoji").IsInstanceOfType(value))return content=new Emoji(value);
                if(shared.CommonType("ChatContentDataSystem").IsInstanceOfType(value))return content=new SystemData(value);
                if(shared.CommonType("ChatContentDataSendRedPacket").IsInstanceOfType(value))return content=new RedPacket(value);
                return content=new ContentData(value);
            }
        }
        public Dictionary<int,IChatHyperLinkData> HyperLinkInfos
        {
            get
            {
                var source=(IDictionary)Get(Original,"HyperLinkInfos");if(source==null)return null;
                if(!ReferenceEquals(lastLinks,source)){lastLinks=source;links=new Dictionary<int,IChatHyperLinkData>();linkValues.Clear();}
                links.Clear();foreach(DictionaryEntry entry in source)
                {
                    IChatHyperLinkData value=null;
                    if(entry.Value!=null&&!linkValues.TryGetValue(entry.Value,out value)){value=new HyperLink(entry.Value);linkValues.Add(entry.Value,value);}
                    links.Add((int)entry.Key,value);
                }
                return links;
            }
        }
        public Dictionary<long,string> MentionedPlayers=>(Dictionary<long,string>)Get(Original,"MentionedPlayers");
        public class ContentData:IChatContentData
        {
            public object Original { get; }
            public ContentData(object original){Original=original;}
        }
        sealed class DialogData:ContentData,IChatContentDataDialog
        { public DialogData(object original):base(original){}public string Dialog=>(string)Get(Original,"Dialog"); }
        sealed class Emoji:ContentData,IChatContentDataEmoji
        { public Emoji(object original):base(original){}public int EmojiId=>(int)Get(Original,"EmojiId"); }
        sealed class RedPacket:ContentData,IChatContentDataSendRedPacket
        { public RedPacket(object original):base(original){} }
        sealed class SystemData:ContentData,IChatContentDataSystem
        {
            object originalData;IChatSystemDetailData data;
            public SystemData(object original):base(original){}
            public IChatSystemDetailData Data
            {
                get {var value=Get(Original,"Data");if(!ReferenceEquals(value,originalData)){originalData=value;data=value==null?null:new SystemDetail(value);}return data;}
            }
        }
        public sealed class SystemDetail:IChatSystemDetailData
        {
            public object Original { get; }
            public SystemDetail(object original){Original=original;}
            public int SystemRuleId=>(int)Get(Original,"SystemRuleId");
        }
        public sealed class HyperLink:IChatHyperLinkData
        {
            public object Original { get; }
            public HyperLink(object original){Original=original;}
            public ChatHyperLinkType Type=>(ChatHyperLinkType)Convert.ToInt32(Get(Original,"Type"));
        }
    }
}
