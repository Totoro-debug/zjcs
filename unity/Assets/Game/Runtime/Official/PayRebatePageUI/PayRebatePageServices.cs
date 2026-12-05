using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.PayRebate;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.PayRebatePageUI
{
    public enum PayRebateAppearanceUpdateType { Wear, TakeOff }

    public interface IFirstPayPreviewServices
    {
        long PlayerId { get; }
        Sex Sex { get; }
        AppearanceData AppearanceData { get; }
        int GetProfessionsSerial(int profession);
        long GetTick();
        event Action<AppearanceData> AppearanceSkinChanged;
        event Action<SkinType, PayRebateAppearanceUpdateType, int> AppendAppearanceChanged;
    }

    // A successful durable local rebate, routed separately from other awards.
    public sealed class PayRebateAward
    {
        public IReadOnlyDictionary<int, long> Rewards { get; }
        public PayRebateAward(IReadOnlyDictionary<int, long> rewards)
        {
            if (rewards == null) throw new ArgumentNullException(nameof(rewards));
            var copy = new Dictionary<int, long>();
            foreach (var row in rewards) copy.Add(row.Key, row.Value);
            Rewards = new System.Collections.ObjectModel.ReadOnlyDictionary<int, long>(copy);
        }
    }

    public interface IPayRebatePageServices : IFirstPayPreviewServices
    {
        int Profession { get; }
        long CashRechargeValue { get; }
        ECurrencyType Currency { get; }
        IReadOnlyList<TopUpRebateSetting> Bands { get; }
        int CurrencyStarRatio { get; }
        int AppearanceItemId(Sex sex);
        bool HasAppearance(int itemId);
        Sprite AppearanceIcon(int itemId);
        void RefreshSavedData();
        void PopupVoucherRuleTable(IWindowOperator owner);
        void PopupFormula(IWindowOperator owner, long starValue);
        void PopupAppearanceItem(IWindowOperator owner, int itemId);
        event Action Unavailable;
        void Close(GameObject window);
    }

    public interface IPayRebateIntroductionServices : IPayRebatePageServices
    {
        IDisposable ReadAccountStatistics(Action<long, long> ready);
        void PopupPayDetail(IWindowOperator owner, long previous, long current, Vector3 targetPoint);
    }

    public interface IPayRebateTakeServices : IPayRebatePageServices
    {
        long ClaimedVoucherValue { get; }
        void PopupConfirmation(IWindowOperator owner);
        GameObject PopupAward(IWindowOperator owner, PayRebateAward award);
        IDisposable SubscribeAwards(Func<PayRebateAward, bool> handler);
        event Action<GameObject> WindowClosed;
    }
}
