using System;
using System.Collections.Generic;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.HomeTaskHonorUI
{
    public sealed class HomeTaskHonorTitleInfo { public int ClassId, DurationHours; }
    public interface IHomeTaskHonorRowServices : IHomeTaskRowServices
    {
        event Action OnHonorTitleCompleteCountUpdate;
        bool IsProcessing(PlayerTask task);
        Dictionary<int, long> Reward(PlayerTask task);
        bool TryGetHonorTitle(int itemId, out HomeTaskHonorTitleInfo info);
        Quality HonorTitleQuality(int itemId);
        bool HasHonorTitleTip(int itemId);
        bool TryGetHonorTitleTip(int itemId, out IReadOnlyList<string> keys);
        bool TryGetHonorTitleCompleteCount(int itemId, out int count);
        bool HasExpiredHonorTitle(int itemId);
        void OpenHonorEntryDetail(string titleKey, string descriptionKey, bool controlXPosition);
        void OpenHonorTitleDetail(int itemId, long required);
        void OpenHonorTitleClaim(PlayerTask task);
    }
}
