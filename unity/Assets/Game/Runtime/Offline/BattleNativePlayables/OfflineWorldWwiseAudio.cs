using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using Zjcs.Official.BattleBgm;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.BattleNativePlayables
{
    // Scene transport for MapBgmHandler and TalkDialog.RefreshTalkVoice. The
    // shared original manager and native banks retain all playback rules/DSP.
    public sealed class OfflineWorldWwiseAudio : IDisposable
    {
        [Serializable] private sealed class Event { public string name; public uint id; }
        [Serializable] private sealed class Catalog
        {
            public string manifest, stopVoiceEvent;
            public int mapClassId;
            public BgmEventKeyConfig music;
            public string[] voices;
            public Event[] events;
        }
        private readonly OfflineBattleWwiseSoundHost host;
        private readonly Dictionary<string, uint> events = new Dictionary<string, uint>(StringComparer.Ordinal);
        private readonly HashSet<string> voices;
        private readonly string stopVoiceEvent;
        private readonly GameObject voiceObject;
        private PlayBgmHandle music;
        private bool disposed;
        public uint LastVoicePlayingId { get; private set; }

        public OfflineWorldWwiseAudio(Transform owner, int mapClassId)
        {
            if (!owner) throw new ArgumentNullException(nameof(owner));
            string resource = "Map" + mapClassId + "/Audio/native-sound";
            var asset = Resources.Load<TextAsset>(resource);
            var data = asset ? JsonUtility.FromJson<Catalog>(asset.text) : null;
            if (data == null || string.IsNullOrEmpty(data.manifest) || data.mapClassId != mapClassId
                || data.music == null || data.events == null || data.voices == null || data.stopVoiceEvent != "Voice_StopAll")
                throw new InvalidDataException("Original world sound bindings are invalid: " + resource);
            foreach (var entry in data.events)
            {
                if (entry == null || string.IsNullOrEmpty(entry.name) || entry.id == 0 || events.ContainsKey(entry.name))
                    throw new InvalidDataException("Original world sound event is invalid.");
                events.Add(entry.name, entry.id);
            }
            voices = new HashSet<string>(data.voices, StringComparer.Ordinal);
            stopVoiceEvent = data.stopVoiceEvent;
            host = (OfflineBattleWwiseSoundHost)OfflineBattleWwiseRuntime.WindowSoundHost();
            host.LoadAdditionalPackages(resource);
            voiceObject = new GameObject("Original Map" + mapClassId + " dialogue sound");
            voiceObject.transform.SetParent(owner, false);
            try
            {
                music = OfflineBattleWwiseRuntime.WindowMusicManager().Play(
                    owner.name + ":map-bgm:" + owner.GetInstanceID(), data.music);
            }
            catch { UnityEngine.Object.Destroy(voiceObject); throw; }
        }

        public void RefreshVoice(string key)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineWorldWwiseAudio));
            StopVoice();
            if (string.IsNullOrEmpty(key)) return;
            if (!voices.Contains(key)) throw new InvalidDataException("Original island dialogue voice is unbound: " + key);
            LastVoicePlayingId = host.PostEvent(events[key], voiceObject);
            if (LastVoicePlayingId == 0) throw new InvalidOperationException("Original island voice did not start: " + key);
        }

        public void StopVoice()
        {
            if (host.IsInitialized && voiceObject) host.PostEvent(events[stopVoiceEvent], voiceObject);
            LastVoicePlayingId = 0;
        }

        public void Dispose()
        {
            if (disposed) return;
            StopVoice();
            if (host.IsInitialized) music?.Dispose();
            music = null;
            if (voiceObject) UnityEngine.Object.Destroy(voiceObject);
            disposed = true;
        }
    }
}
