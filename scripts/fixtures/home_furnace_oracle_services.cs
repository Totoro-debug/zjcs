using System;
using System.Collections.Generic;
using Zjcs.Official.HomeFurnaceUI;
using Zjcs.Official.ProfessionUI;
public sealed class FurnaceHostProbe : IHomeFurnaceViewServices
{
    public static readonly FurnaceFunctionType[] Limits = { FurnaceFunctionType.Cooking, FurnaceFunctionType.ItemMerge, FurnaceFunctionType.GemMerge, FurnaceFunctionType.EquipDecompose };
    public bool Available = true, ParserGemLimited, HasGem;
    public int Mask;
    public readonly List<string> Trace = new List<string>();
    public bool PlayerAvailable => Available;
    public bool ManagerAvailable => true;
    public SafeAction PlayerUpdated { get; } = new SafeAction();
    public bool IsFunctionLimited(FurnaceFunctionType type) { Trace.Add("parser:" + (int)type); return ParserGemLimited; }
    public bool IsPlayerFunctionLimited(FurnaceFunctionType type) {
        Trace.Add("player:" + (int)type);
        int index = Array.IndexOf(Limits, type);
        if (index < 0) throw new InvalidOperationException("Original function ID differs.");
        return (Mask & (1 << index)) != 0;
    }
    public IEnumerable<IProfessionItemData> FindGemItems() {
        Trace.Add("gems"); return HasGem ? new IProfessionItemData[] { new Gem() } : Array.Empty<IProfessionItemData>();
    }
    private sealed class Gem : IProfessionItemData {
        public int Id => 1; public long Count => 1; public IProfessionItemInfo Info => throw new InvalidOperationException("Host must not inspect gem metadata.");
        public Quality GetQuality() => throw new InvalidOperationException("Host must not inspect gem quality.");
        public bool CanExpire() => throw new InvalidOperationException("Host must not inspect gem expiry.");
    }
}

