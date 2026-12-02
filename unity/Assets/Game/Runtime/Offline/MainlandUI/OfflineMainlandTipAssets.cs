using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.MainlandUI
{
    public sealed class OfflineMainlandTipAssets : ScriptableObject
    {
        public string Manifest;
        public TipDotNodeGraph[] Graphs;
        public static OfflineMainlandTipAssets LoadDefault()
        {
            var catalog = Resources.Load<OfflineMainlandTipAssets>("Mainland/TipDots");
            if (!catalog || catalog.Manifest != "911_156995" || catalog.Graphs == null || catalog.Graphs.Length == 0
                || Array.Exists(catalog.Graphs, graph => !graph))
                throw new InvalidOperationException("Original mainland tip graphs are unavailable.");
            return catalog;
        }
    }
}
