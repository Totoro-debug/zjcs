using System;
using UnityEngine;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Official.World.NativeMap12Labels
{
    public class ShowRemainTimeInfo : UIBase
    {
        [SerializeField] public MultiLanguageText mRemainTimeText;
        private RegionCountdown countdown;
        private string customKey;
        private int format;
        private RegionCountdown Countdown => countdown ??= new RegionCountdown(this,
            () => Services.Now, end => Services.CalcRemainSecond(end), RefreshText,
            visible => mRemainTimeText.gameObject.SetActive(visible));

        public void Init(DateTime endTime, float refreshInterval = 1f, string customKey = null,
            int timeSpanFormat = 0, Action callBack = null)
        {
            InitWrapper(() =>
            {
                this.customKey = customKey;
                format = timeSpanFormat;
                Countdown.Initialize(endTime, refreshInterval, callBack);
            });
        }

        public void StartTimer() => Countdown.StartTimer();
        public void Stop(bool inactiveText = true) => Countdown.Stop(inactiveText);
        public void SetCustomText(string textKey, params object[] args) =>
            Countdown.SetCustomText(() => mRemainTimeText.SetKey(textKey, args));

        private void RefreshText(TimeSpan value)
        {
            object argument = Services.FormatTimeSpan(value, format);
            if (customKey != null) mRemainTimeText.SetKey(customKey, argument);
            else mRemainTimeText.Format(argument);
        }

        protected override void OnEnableAndInited()
        {
            base.OnEnableAndInited();
            var player = Services.Player;
            Countdown.Enable(handler => player.OnDebugTimeOffset += handler,
                handler => player.OnDebugTimeOffset -= handler);
        }

        protected override void OnDisableAndInited()
        {
            base.OnDisableAndInited();
            Countdown.Disable();
        }

    }
}
