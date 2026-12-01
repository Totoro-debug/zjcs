using System;

namespace Zjcs.Offline.Progression
{
    // The transaction commits the seed's advanced state with its result.
    // Rejection avoids modulo bias for arbitrary bounds.
    public static class OfflineTransactionRandom
    {
        public static long Next(ref long state, long exclusiveMaximum)
        {
            if (state == 0) throw new ArgumentException("A persisted nonzero random seed is required.", nameof(state));
            if (exclusiveMaximum <= 0) throw new ArgumentOutOfRangeException(nameof(exclusiveMaximum));
            ulong bound = (ulong)exclusiveMaximum;
            ulong threshold = unchecked(0UL - bound) % bound;
            ulong value;
            do {
                ulong bits = unchecked((ulong)state);
                bits ^= bits >> 12;
                bits ^= bits << 25;
                bits ^= bits >> 27;
                state = unchecked((long)bits);
                value = unchecked(bits * 2685821657736338717UL);
            } while (value < threshold);
            return (long)(value % bound);
        }
    }
}
