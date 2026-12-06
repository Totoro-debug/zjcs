namespace Zjcs.Presentation.World
{
    // Common.MapEntityWorldStageType from the selected official client.
    // Used by live modules and offline projections, without duplicating rewards.
    public static class MapModuleEntityKinds
    {
        public static bool IsStatue(int type) => type == 202 || type == 216 || type == 217 || type == 223;
        public static bool IsOre(int type) => type == 601 || type == 602 || type == 603;
        public static bool IsGatherable(int type) => type == 701 || type == 702;
        public static bool IsMechanism(int type, int entity) => type == 221 || type == 222
            || type == 204 && (entity >= 8620 && entity <= 8627 || entity >= 8633 && entity <= 8638);
        public static bool UsesStamina(int entity) => entity == 8011 || entity == 8021 || entity == 8026 || entity == 5011;
    }
}
