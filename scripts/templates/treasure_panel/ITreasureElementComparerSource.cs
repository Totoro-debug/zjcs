namespace Zjcs.Official.TreasurePanelData
{
    public interface ITreasureElementComparerSource
    {
        int GetTreasureIdByPieceId(int pieceId);
        int GetFirstLevelProp(int treasureId);
    }
}
