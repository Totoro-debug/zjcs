using System;
using System.Collections;
using System.Collections.Generic;
using Zjcs.Official.WorldPlayerInput;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativeWorldPlayerInput
{
    // Borrow the owning original player and its current dictionary. Enumeration
    // keeps the original ordering, live values and underlying disposal lifetime.
    public sealed class NativeWorldPlayerInputPlayer : IMapPlayerInputPlayer
    {
        public object Original { get; }
        public NativeWorldPlayerInputPlayer(NativeMap14SharedAssemblies shared,object original)
        {
            if (shared==null) throw new ArgumentNullException(nameof(shared));
            if (original==null || !shared.CommonType("Player").IsInstanceOfType(original))
                throw new ArgumentException("An original shared player is required.",nameof(original));
            Original=original;
        }
        public long Id => (long)NativeMap14SharedPrefabs.Get(Original,"Id");
        public IEnumerable<KeyValuePair<long,IMapPlayerInputFight>> CurrentGames
        {
            get
            {
                foreach (DictionaryEntry entry in (IDictionary)NativeMap14SharedPrefabs.Get(Original,"CurrentGames"))
                    yield return new KeyValuePair<long,IMapPlayerInputFight>((long)entry.Key,new Fight(entry.Value));
            }
        }
        private sealed class Fight : IMapPlayerInputFight
        {
            private readonly object original;
            public Fight(object original) { this.original=original; }
            public long GameMapId => (long)NativeMap14SharedPrefabs.Get(original,"GameMapId");
        }
    }
}
