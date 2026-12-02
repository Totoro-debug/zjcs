namespace Zjcs.Official.World.NativeMap13Labels
{
    public class MapUIBase : UIBase
    {
        protected object mMap;

        protected override void Start()
        {
            base.Start();
            ObserveMapInitialization(() => Services.Map != null, () =>
                {
                    mMap = Services.Map;
                    InitSub();
                },
                handler => Services.Initialized += handler,
                handler => { if (Services != null) Services.Initialized -= handler; });
        }

        protected virtual void InitSub() { }
    }
}
