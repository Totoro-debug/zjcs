using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.Progression;
using Zjcs.Official.EquipmentUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryNodes;

namespace Zjcs.Offline.EquipmentUI
{
    public interface IEquipmentListPresentation
    {
        void Close(GameObject window);
        void OpenCompare(IWindowOperator owner, int position, IEquipmentListItem item, Action opened);
        ItemIcon ReuseIcon(ItemIcon previous, IEquipmentListItem item, Transform slot);
        void RecycleIcon(ItemIcon icon);
    }

    public interface IEquipmentNewItemMarks
    {
        void Register(CharacterPanelEquipListPanelItem item);
        void Unregister(CharacterPanelEquipListPanelItem item);
        void Remove(ulong index);
        void Refresh(CharacterPanelEquipListPanelItem item);
        bool IsCabinetWithdrawal(ulong index);
        void Flush();
    }

    // Local transport for Player.GetCanWearEquipItems and the original list's
    // player/new-item/window services. The formal character module owns it.
    public sealed class OfflineEquipmentListServices : IEquipmentListServices
    {
        private readonly OfflineCharacterProgressionService progression;
        private readonly Func<OfflineEquipmentInstance, IEquipmentListItem> wrap;
        private readonly Func<IEquipmentListItem, long> equipmentScore;
        private readonly IEquipmentListPresentation presentation;
        private readonly IEquipmentNewItemMarks newItems;
        private readonly Dictionary<ulong, long> cachedScores = new Dictionary<ulong, long>();

        public IStoryNodeRegisterMgr StoryNodes { get; }
        public event Action<int, ulong, ulong> OnEquipUpdate;

        public OfflineEquipmentListServices(OfflineCharacterProgressionService progression,
            Func<OfflineEquipmentInstance, IEquipmentListItem> wrap, Func<IEquipmentListItem, long> equipmentScore,
            IEquipmentListPresentation presentation, IEquipmentNewItemMarks newItems, IStoryNodeRegisterMgr storyNodes)
        {
            this.progression = progression ?? throw new ArgumentNullException(nameof(progression));
            this.wrap = wrap ?? throw new ArgumentNullException(nameof(wrap));
            this.equipmentScore = equipmentScore ?? throw new ArgumentNullException(nameof(equipmentScore));
            this.presentation = presentation ?? throw new ArgumentNullException(nameof(presentation));
            this.newItems = newItems ?? throw new ArgumentNullException(nameof(newItems));
            StoryNodes = storyNodes ?? throw new ArgumentNullException(nameof(storyNodes));
        }

        public void GetCanWearEquipItems(int position, List<IEquipmentListItem> items)
        {
            if (items == null) return;
            items.Clear();
            // A new EquipItemComparer is constructed by each original refresh.
            cachedScores.Clear();
            var player = progression.Player;
            var catalog = progression.EquipmentCatalog;
            foreach (var instance in player.Equipment.Instances)
            {
                if (catalog.PositionForItem(instance.ItemId) == position
                    && catalog.CanWear(instance.ItemId, player.Wardrobe.Profession)
                    && !player.Equipment.Equipped.Any(slot => slot.InstanceId == instance.InstanceId))
                    items.Add(wrap(instance));
            }
        }

        public int CompareOnEquipListPanel(IEquipmentListItem left, IEquipmentListItem right)
        {
            // EquipItemComparer.EquipListPanelPriorityList: score, quality,
            // class id, all descending. Preserve ItemComparerBase's difference
            // and sign conversion, including ties (no invented index ordering).
            int result = Sign(unchecked(Score(right) - Score(left)));
            if (result != 0) return result;
            result = Sign((long)right.GetQuality() - (long)left.GetQuality());
            return result != 0 ? result : Sign((long)right.Id - left.Id);
        }

        private long Score(IEquipmentListItem item)
        {
            if (!cachedScores.TryGetValue(item.ItemIndex, out long score))
                cachedScores.Add(item.ItemIndex, score = equipmentScore(item));
            return score;
        }
        private static int Sign(long value) => value == 0 ? 0 : value < 0 ? -1 : 1;

        // Called after the shared durable equipment transaction succeeds.
        public void NotifyEquipUpdate(int position, ulong previousIndex, ulong currentIndex)
        {
            cachedScores.Clear();
            OnEquipUpdate?.Invoke(position, previousIndex, currentIndex);
        }
        public void Close(GameObject window) => presentation.Close(window);
        public void OpenCompare(IWindowOperator owner, int position, IEquipmentListItem item, Action opened)
            => presentation.OpenCompare(owner, position, item, opened);
        public ItemIcon ReuseIcon(ItemIcon previous, IEquipmentListItem item, Transform slot)
            => presentation.ReuseIcon(previous, item, slot);
        public void RecycleIcon(ItemIcon icon) => presentation.RecycleIcon(icon);
        public void RegisterNewMark(CharacterPanelEquipListPanelItem item) => newItems.Register(item);
        public void UnregisterNewMark(CharacterPanelEquipListPanelItem item) => newItems.Unregister(item);
        public void RemoveNewItem(ulong index) => newItems.Remove(index);
        public bool IsEquipCabinetTakeOut(ulong index) => newItems.IsCabinetWithdrawal(index);
        public void TriggerNewMarkUpdate(CharacterPanelEquipListPanelItem item) => newItems.Refresh(item);
    }
}
