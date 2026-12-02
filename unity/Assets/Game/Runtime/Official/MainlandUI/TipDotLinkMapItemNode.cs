using System;
using System.Collections.Generic;
using Zjcs.Official.HomeTipDots;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.MainlandUI
{
    [Serializable] public sealed class TipDotLinkMapItemNode : TipDotDynamicLinkNodeBase
    {
        public List<int> MapIds;
        public IMainlandMapTipServices Services { get; set; }
        public override void Init() { base.Init(); InitLinkNode(); }
        public override void InitLinkNode()
        {
            if (!Services.PlayerAvailable) return;
            var nodes = new List<TipDotNodeKey>();
            foreach (int id in MapIds)
                nodes.Add(new TipDotNodeKey(LinkNodeKey.GraphName, LinkNodeKey.NodeName, new MapNodeInstanceInfo(id)));
            ((IDynamicTipDotNodeManager)NodeManager).ConnectNodes(NodeKey, nodes);
        }
        public override TipDotNodeBase Clone()
        {
            var node = new TipDotLinkMapItemNode { MapIds = MapIds == null ? null : new List<int>(MapIds) };
            node.mNodeSelector = mNodeSelector?.Clone(); return node;
        }
        public override void Fill(TipDotNodeBase source)
        {
            if (!(source is TipDotLinkMapItemNode node)) throw new ArgumentException("Wrong original map tip link node type", nameof(source));
            MapIds = node.MapIds == null ? null : new List<int>(node.MapIds);
            mNodeSelector = node.mNodeSelector?.Clone();
        }
    }
}
