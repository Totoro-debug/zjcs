using System;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Validation.HomeCommon
{
    // Observe the real callbacks and AudioSource. Never replace playback with a mock.
    public static class HomeValidationAudio
    {
        public static int Click(Button button, Action click, Func<AudioSource> source, Action<bool, string> require)
        {
            var sounds = button.GetComponents<WorldButtonSound>()
                .Where(sound => sound.isActiveAndEnabled && sound.ClickEvent).ToArray();
            var previous = sounds.Select(sound => sound.Post).ToArray();
            var posted = new int[sounds.Length];
            var events = button.GetComponents<UIClickSound>()
                .Where(sound => sound.isActiveAndEnabled && sound.AkEvent != null && sound.AkEvent.IsValid)
                .Select(sound => sound.AkEvent).ToArray();
            var playing = events.Select(sound => sound.PlayingId).ToArray();
            try {
                for (int index = 0; index < sounds.Length; index++) {
                    int current = index;
                    require(previous[current] != null, "Original button sound has a playback host");
                    sounds[current].Post = (clip, emitter) => {
                        require(clip == sounds[current].ClickEvent && emitter == sounds[current].gameObject,
                            "Native sound callback retains its bound clip and emitter");
                        posted[current]++; previous[current](clip, emitter);
                    };
                }
                click();
            }
            finally {
                for (int index = 0; index < sounds.Length; index++)
                    if (sounds[index]) sounds[index].Post = previous[index];
            }
            for (int index = 0; index < sounds.Length; index++)
                require(posted[index] == 1, "One native click posts its bound sound exactly once");
            for (int index = 0; index < events.Length; index++)
                require(events[index].PlayingId != 0 && events[index].PlayingId != playing[index],
                    "Native Wwise event receives a fresh playing ID from the actual host");
            int count = sounds.Length + events.Length;
            if (count > 0) {
                var audio = source();
                require(audio && audio.isPlaying, "Actual UI AudioSource enters playback during the muted validation");
            }
            return count;
        }
    }
}
