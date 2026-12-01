namespace Zjcs.Offline.Progression
{
    public sealed partial class OfflineCharacterProgressionService
    {
        public long[] NewEquipmentItemIndices() => session.NewEquipmentItemIndices();
        public void RemoveNewEquipmentItem(long index) => session.RemoveNewEquipmentItem(index);
    }
}
