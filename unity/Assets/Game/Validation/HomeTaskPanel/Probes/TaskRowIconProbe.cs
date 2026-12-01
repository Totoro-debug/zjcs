using Zjcs.Official.HomeTaskUI;
public sealed class TaskRowIconProbe : ItemIcon
{
    public int ClassId = 1;
    public override ItemInfo myInfo => new ItemInfo { ClassId = ClassId };
    public override ItemIcon SetClickPopupInfoDialog() { Popup = true; return this; }
    public override ItemIcon SetCenterHintContent(bool show) { Hint = show; return this; }
    public override void SetRequireCount(long value) { }
    public bool Got, Hint, Popup;
    public long Required;
    public override void SetAttachment(ItemIconAttachmentType type, bool show) { Got = show; }
    public override void ResetCountTextScale() { }
}
