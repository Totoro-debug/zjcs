using System;
using System.Collections;
using System.Collections.Generic;

namespace Zjcs.Offline.Story
{
    public enum StoryEquipmentWearMask { Slot, Item, Wear }

    public interface IStoryEquipmentWearList
    {
        object FirstItemRect { get; }
        void SetScrollDragEnabled(bool enabled);
    }

    public interface IStoryEquipmentWearComparison
    {
        object WearButtonRect { get; }
    }

    public interface IStoryEquipmentWearContext
    {
        bool DetailWindowAvailable { get; }
        bool IsEquipped(int position);
        bool HasWearableItems(int position);
        object SlotRect(int position);
        IDisposable ObserveListOpened(Action<IStoryEquipmentWearList> opened);
        IDisposable ObserveComparisonOpened(Action<IStoryEquipmentWearComparison> opened);
        IDisposable ObserveComparisonClosed(Action closed);
        bool IsComparisonOpen { get; }
        void OpenMask(object target, StoryEquipmentWearMask mask);
        void CloseMask();
    }

    // MapWearEquipNode.DoWearEquip from the selected client. Scene adapters
    // supply real windows, eligible items and the three authored mask settings.
    public static class StoryEquipmentWearGuide
    {
        public static IEnumerator Run(IStoryEquipmentWearContext context,
            IEnumerable<int> positions, bool onlyEmptyPositions)
        {
            if (context == null) throw new ArgumentNullException(nameof(context));
            if (positions == null) throw new ArgumentNullException(nameof(positions));
            if (!context.DetailWindowAvailable)
                throw new InvalidOperationException("The original player detail window is not bound.");
            IStoryEquipmentWearList lastList = null;
            try
            {
                foreach (int position in positions)
                {
                    if (onlyEmptyPositions && context.IsEquipped(position)) continue;
                    if (!context.HasWearableItems(position)) continue;

                    IStoryEquipmentWearList list = null;
                    // Subscribe before the mask makes the slot clickable.
                    using (context.ObserveListOpened(value => list = value))
                    {
                        context.OpenMask(context.SlotRect(position), StoryEquipmentWearMask.Slot);
                        while (list == null) yield return null;
                    }
                    context.CloseMask();
                    lastList = list;
                    list.SetScrollDragEnabled(false);
                    while (list.FirstItemRect == null) yield return null;

                    IStoryEquipmentWearComparison comparison = null;
                    using (context.ObserveComparisonOpened(value => comparison = value))
                    {
                        context.OpenMask(list.FirstItemRect, StoryEquipmentWearMask.Item);
                        while (comparison == null) yield return null;
                    }
                    context.CloseMask();
                    context.OpenMask(comparison.WearButtonRect, StoryEquipmentWearMask.Wear);
                    if (context.IsComparisonOpen)
                    {
                        bool closed = false;
                        using (context.ObserveComparisonClosed(() => closed = true))
                            while (!closed) yield return null;
                        context.CloseMask();
                    }
                }
            }
            finally
            {
                lastList?.SetScrollDragEnabled(true);
                context.CloseMask();
            }
        }
    }
}
