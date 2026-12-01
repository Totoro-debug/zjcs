using Zjcs.Official.HomeTaskUI;
public sealed class TaskRowIconProbe : ItemIcon
{
    public int ClassId = 1;
    public override ItemInfo myInfo => new ItemInfo { ClassId = ClassId };
    public override ItemIcon SetClickPopupInfoDialog() => this;
    public override ItemIcon SetCenterHintContent(bool show) => this;
    public override void SetRequireCount(long value) { }
    public override void SetAttachment(ItemIconAttachmentType type, bool show) { }
    public override void ResetCountTextScale() { }
}
