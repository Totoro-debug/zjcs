using System;
using UnityEngine;
using Zjcs.Presentation.Combat;

namespace Zjcs.Presentation.Opening
{
    public sealed class OpeningRecordBattleClock : MonoBehaviour
    {
        public OfficialBattleRecordedEntityPlayback Playback;
        public float Speed = 1;
        public Exception Error { get; private set; }
        private void Update()
        {
            if (Error != null) return;
            try { Playback?.Tick(Time.deltaTime * Speed); }
            catch (Exception error) { Error = error; Debug.LogException(error); }
        }
        private void OnDestroy() => Playback?.Dispose();
    }
}
