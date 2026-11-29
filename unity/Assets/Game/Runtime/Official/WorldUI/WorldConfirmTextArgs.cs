namespace Zjcs.Official.WorldUI
{
    public sealed class WorldConfirmTextArgs
    {
        public readonly string Key;
        public readonly object[] Args;
        public WorldConfirmTextArgs(string key, params object[] args) { Key=key; Args=args; }
    }
}
