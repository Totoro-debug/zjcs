using System;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.HomeCurrencyWindowsUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Presentation.Home
{
    // Native DailyDungeonBuyCountDialog references; the existing local host owns
    // purchase limits, the price schedule and the inventory transaction.
    public sealed class OfficialDungeonPurchaseView : MonoBehaviour
    {
        public SetCountSlider mSetCountSlider;
        public PlayerCostMoneyContent mCostMoneyContent;
        public Button mBuyBtn;
        public WorldMultiLanguageText mTipText, mLimitText;
        public TMP_FontAsset LanguageFont;
        private UnityAction purchase;
        private Windows windows;

        public void Bind(IHomeCurrencyWindowServices currency, ITopBarManager topBar, Func<string, string> localize, Action buy, Action close)
        {
            if (currency == null) throw new ArgumentNullException(nameof(currency));
            if (buy == null || close == null) throw new ArgumentNullException(nameof(buy));
            foreach (var text in GetComponentsInChildren<TMP_Text>(true)) text.font = LanguageFont;
            foreach (var text in GetComponentsInChildren<WorldMultiLanguageText>(true))
            {
                text.FontProvider = () => LanguageFont;
                text.Localizer = key => key.StartsWith("{") ? key : localize(key);
            }
            mCostMoneyContent.Services = currency;
            foreach (var handler in GetComponentsInChildren<TopBarHandler>(true)) handler.Bind(topBar);
            mSetCountSlider.GlobalColors = new Colors(currency);
            if (purchase != null) mBuyBtn.onClick.RemoveListener(purchase);
            purchase = () => buy();
            mBuyBtn.onClick.AddListener(purchase);
            windows?.Dispose(); windows = new Windows(close);
            foreach (var button in GetComponentsInChildren<CloseWindowBtn>(true)) button.Init(windows);
        }

        private void OnDestroy()
        {
            if (mBuyBtn != null && purchase != null) mBuyBtn.onClick.RemoveListener(purchase);
            windows?.Dispose();
        }

        private sealed class Colors : IHomeCountColors
        {
            private readonly IHomeCurrencyWindowServices currency;
            public Colors(IHomeCurrencyWindowServices value) => currency = value;
            public Color LightRed => currency.LightRed;
            public string WrapColor(string text, Color color) => "<color=#" + ColorUtility.ToHtmlStringRGBA(color) + ">" + text + "</color>";
        }

        private sealed class Windows : IProfessionWindowService, IDisposable
        {
            private readonly Action close;
            private readonly Dictionary<Action, IDisposable> observers = new Dictionary<Action, IDisposable>();
            public Windows(Action value) => close = value;
            public void CloseLast() => close();
            public void Close(GameObject window) => close();
            public void ObserveDestroyed(WorldPopupWindow window, Action callback)
            {
                StopObservingDestroyed(window, callback);
                observers.Add(callback, window.OnWindowDestory.Subscribe(callback));
            }
            public void StopObservingDestroyed(WorldPopupWindow window, Action callback)
            {
                if (observers.TryGetValue(callback, out var value)) { value.Dispose(); observers.Remove(callback); }
            }
            public void Dispose() { foreach (var value in observers.Values) value.Dispose(); observers.Clear(); }
        }
    }
}
