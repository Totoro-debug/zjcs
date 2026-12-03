using System;
using System.Collections.Generic;
using Zjcs.Official.HomeFurniture;

namespace Zjcs.Offline.HomeUI
{
    // A shared condition owner for native furniture graphs. The caller supplies
    // the original predicate; notifications follow committed player changes.
    public sealed class OfflineHomeFunctionUnlockTips : IFunctionUnlockTipServices, IDisposable
    {
        private sealed class Registration : IFunctionUnlockTipRegistration
        {
            internal OfflineHomeFunctionUnlockTips Owner;
            internal int Type, Key0, Key1;
            internal Action Changed;
            internal bool Last;
            public bool IsMet() => Owner != null && Owner.predicate(Type, Key0, Key1);
            public void Dispose()
            {
                var owner = Owner; Owner = null;
                owner?.registrations.Remove(this);
                Changed = null;
            }
        }

        private readonly Func<int, int, int, bool> predicate;
        private readonly List<Registration> registrations = new List<Registration>();
        private bool disposed;
        public OfflineHomeFunctionUnlockTips(Func<int, int, int, bool> predicate)
            => this.predicate = predicate ?? throw new ArgumentNullException(nameof(predicate));

        public IFunctionUnlockTipRegistration Subscribe(int type, int key0, int key1, Action changed)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeFunctionUnlockTips));
            var registration = new Registration { Owner = this, Type = type, Key0 = key0, Key1 = key1,
                Changed = changed ?? throw new ArgumentNullException(nameof(changed)) };
            registration.Last = registration.IsMet();
            registrations.Add(registration);
            return registration;
        }

        public void Synchronize()
        {
            foreach (var registration in registrations.ToArray())
            {
                if (registration.Owner == null) continue;
                bool met = registration.IsMet();
                if (met == registration.Last) continue;
                registration.Last = met;
                registration.Changed?.Invoke();
            }
        }

        public void Dispose()
        {
            disposed = true;
            foreach (var registration in registrations.ToArray()) registration.Dispose();
        }
    }
}
