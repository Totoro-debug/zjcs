using System;
using UnityEngine;
using Zjcs.Official.ChatTips;
using Zjcs.Official.WorldToUI;
using Object=UnityEngine.Object;

namespace Zjcs.Offline.World.NativeChatTips
{
    public sealed class NativeChatTipInstantiation:IChatTipInstantiation
    {
        readonly IChatContentServices content;
        readonly IWorldToUIManager followers;
        readonly Action<GameObject> inject;
        public NativeChatTipInstantiation(IChatContentServices content,IWorldToUIManager followers,Action<GameObject> inject)
        {this.content=content??throw new ArgumentNullException(nameof(content));this.followers=followers??throw new ArgumentNullException(nameof(followers));this.inject=inject??throw new ArgumentNullException(nameof(inject));}
        public void BindTree(GameObject root)
        {
            foreach(var tip in root.GetComponentsInChildren<ChatMsgTip>(true))tip.Configure(content,followers);
            foreach(var link in root.GetComponentsInChildren<ChatHyperLinkClickListener>(true))link.Configure(content);
            inject(root);
        }
        public ChatMsgTip Instantiate(ChatMsgTip prefab,Transform parent)
        {
            var staging=new GameObject("Original chat-tip service injection",typeof(RectTransform));staging.SetActive(false);staging.transform.SetParent(parent,false);
            ChatMsgTip instance=null;
            try
            {
                instance=Object.Instantiate(prefab,staging.transform,false);instance.gameObject.SetActive(false);BindTree(instance.gameObject);
                instance.transform.SetParent(parent,false);instance.gameObject.SetActive(true);return instance;
            }
            catch{if(instance)Object.Destroy(instance.gameObject);throw;}
            finally{Object.Destroy(staging);}
        }
    }
}
