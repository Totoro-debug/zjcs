using Zjcs.Official.HomeHudUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class EquipPanelHaveBetterRedDotItem : EquipRedDotItemBase
    {
        public bool ConsiderProfession;
        public IEquipmentRedDotServices Services { get; set; }

        protected override void OnEnableAndInited()
        {
            base.OnEnableAndInited();
            Services.Player.OnEquipUpdate += MainPlayer_OnEquipUpdate;
            Services.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
            Services.OnLevelUpdate += MainPlayer_OnLevelUpdate;
            Services.OnProfessionChange += MainPlayer_OnProfessionChange;
        }
        protected override void OnDisableAndInited()
        {
            if (Services.Player != null)
            {
                Services.Player.OnEquipUpdate -= MainPlayer_OnEquipUpdate;
                Services.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
                Services.OnLevelUpdate -= MainPlayer_OnLevelUpdate;
                Services.OnProfessionChange -= MainPlayer_OnProfessionChange;
            }
            base.OnDisableAndInited();
        }
        private void MainPlayer_OnProfessionChange(int from, int to)
        { if (ConsiderProfession) SetDirty(); }
        private void MainPlayer_OnLevelUpdate(int level) => SetDirty();
        private void MainPlayer_OnItemCountUpdate(IEquipmentIconItem item, long previous, object source)
        { if (Services.IsEquipmentType(((IEquipmentIconInfo)item.Info).ItemType)) SetDirty(); }
        private void MainPlayer_OnEquipUpdate(int position, ulong from, ulong to)
        { if (EquipPosList.Contains((EquipPos)position)) SetDirty(); }

        public override bool ShowRedDot()
        {
            foreach (EquipPos pos in EquipPosList)
            {
                int position = (int)pos;
                long score = 0;
                if (Services.Player.TryGetEquip(position, out var worn))
                {
                    score = Services.EquipScore(worn);
                    if (Services.CanEquip(Services.Profession, ((IEquipmentIconInfo)worn.Info).ItemType, position) != 0)
                        score = 0;
                }
                foreach (var item in Services.FindItemsByPositionTypes(position))
                    if (Services.CanEquip(Services.Profession, ((IEquipmentIconInfo)item.Info).ItemType, position) == 0
                        && Services.EquipScore(item) > score) return true;
            }
            return false;
        }
    }
}
