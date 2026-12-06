using System;
using System.Globalization;
using Zjcs.Official.HomeFurniture;

namespace Zjcs.Presentation.Home
{
    // Shared level notice boundary for the native furniture and cart hosts.
    // ConditionNotice<T> supplies the original language keys and target value.
    internal sealed class HomeFurnitureConditionNotice : IHomeFurnitureConditionNotice
    {
        readonly Func<int?> level;
        readonly Func<string, string> text;

        internal HomeFurnitureConditionNotice(Func<int?> level, Func<string, string> text)
        {
            this.level = level ?? throw new ArgumentNullException(nameof(level));
            this.text = text ?? throw new ArgumentNullException(nameof(text));
        }

        public Action<string, object[]> OnNoticeTxtUpdate { get; set; }

        public void Refresh()
        {
            int? target = level();
            if (target.HasValue)
                OnNoticeTxtUpdate?.Invoke("home_notice_Level_ui", new object[] { target.Value });
            else
                OnNoticeTxtUpdate?.Invoke("满足条件后解锁", Array.Empty<object>());
        }

        public bool OnUpdate(float deltaTime) => false;

        public string MessageTip()
        {
            int? target = level();
            return target.HasValue
                ? string.Format(CultureInfo.CurrentCulture, text("home_notice_Level_tip"), target.Value)
                : "尚未满足解锁条件";
        }
    }
}
