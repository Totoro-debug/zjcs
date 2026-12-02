namespace Zjcs.Official.World.NativeMap12Labels
{
    public class MapUIBase : UIBase
    {
        protected override void Start()
        {
            base.Start();
            ObserveMapInitialization(() => Services.IsMapInitialized, InitSub,
                handler => Services.Initialized += handler,
                handler => { if (Services != null) Services.Initialized -= handler; });
        }

        protected virtual void InitSub() { }
    }
}
