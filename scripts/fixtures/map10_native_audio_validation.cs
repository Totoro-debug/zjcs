using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.BattleBgm;
using Zjcs.Offline.BattleNativePlayables;
using Zjcs.Presentation.World;

public static class Map10NativeAudioValidation
{
    const BindingFlags Flags = BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public;
    static int bankCount;
    static uint previousVoice;
    static uint mapMusicPlayingId;
    static bool checkedDelivery;
    static bool checkedVoices;
    static object Read(object target, string name) => target.GetType().GetField(name, Flags).GetValue(target);
    static void Call(object target, string name) => target.GetType().GetMethod(name, Flags).Invoke(target, null);
    static void Require(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    static uint[] Playing(GameObject emitter)
    {
        var ids = new uint[128]; uint count = (uint)ids.Length;
        Require(AkSoundEngine.GetPlayingIDsFromGameObject(AkSoundEngine.GetAkGameObjectID(emitter), ref count, ids)
            == AKRESULT.AK_Success, "Query actual native sound voices");
        return ids.Take((int)count).ToArray();
    }
    static string CurrentMusic()
    {
        var manager = OfflineBattleWwiseRuntime.WindowMusicManager();
        var collection = Read(manager, "mBgmCollection");
        var last = collection.GetType().GetMethod("GetLastBgmData", Flags).Invoke(collection, null);
        return last == null ? null : ((BgmEventKeyConfig)last.GetType().GetProperty("Config").GetValue(last)).PlayEventKey;
    }

    public static IEnumerator CheckEntry(OfficialMainlineMapRuntime runtime)
    {
        if (!checkedDelivery)
        {
            string destination = Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "native-audio-package-delivery", "Zjcs.exe");
            Zjcs.Editor.OfficialBattleWwisePackageBuild.Deliver(destination);
            var catalog = Newtonsoft.Json.Linq.JObject.Parse(Resources.Load<TextAsset>("Map10/Audio/native-sound").text);
            foreach (var package in catalog["packages"])
                Require(File.Exists(Path.Combine(Path.GetDirectoryName(destination), "Zjcs_Data", "StreamingAssets", "Combat", "Wwise", (string)package["file"])),
                    "The real build delivery includes every original island package");
            checkedDelivery = true;
            Debug.Log("MAP10_NATIVE_AUDIO_PACKAGE_DELIVERY_PASSED");
        }
        var audio = Read(runtime, "nativeWorldAudio") as OfflineWorldWwiseAudio;
        Require(audio != null && AkSoundEngine.IsInitialized(), "The real island entry binds the shared native Wwise engine");
        if (!checkedVoices)
        {
            var catalog = Newtonsoft.Json.Linq.JObject.Parse(Resources.Load<TextAsset>("Map10/Audio/native-sound").text);
            foreach (string key in catalog["voices"])
            {
                audio.RefreshVoice(key);
                yield return null; yield return null;
                Require(audio.LastVoicePlayingId != 0 && AkSoundEngine.GetEventIDFromPlayingID(audio.LastVoicePlayingId)
                    == AkSoundEngine.GetIDFromString(key), "Every original island voice starts in the actual Windows engine: " + key);
            }
            audio.StopVoice();
            checkedVoices = true;
            Debug.Log("MAP10_NATIVE_AUDIO_ALL_VOICES_PASSED");
        }
        var host = OfflineBattleWwiseRuntime.WindowSoundHost();
        Require(ReferenceEquals(host, Read(audio, "host")), "Map and battles share one native sound owner");
        int current = ((ICollection<string>)Read(host, "loadedBankNames")).Count;
        Require(bankCount == 0 || current == bankCount, "Reopening the island does not reload native banks");
        bankCount = current;
        var music = UnityEngine.Object.FindObjectOfType<BgmGameObject>();
        Require(music != null && CurrentMusic() == "Map_10_Play", "The original map owns the shared music stack");
        mapMusicPlayingId = Playing(music.gameObject).Single(id =>
            AkSoundEngine.GetEventIDFromPlayingID(id) == AkSoundEngine.GetIDFromString("Map_10_Play"));
        var lines = (Map10RuntimeDialogueLine[])Read(runtime, "dialogueLines");
        var line = lines[(int)Read(runtime, "dialogueLineIndex")];
        Require(line.DialogType == "Voice", "The original first dialogue supplies a voice event");
        Call(runtime, "ShowDialogueLine");
        float deadline = Time.realtimeSinceStartup + 10;
        while (audio.LastVoicePlayingId == 0 || AkSoundEngine.GetEventIDFromPlayingID(audio.LastVoicePlayingId)
            != AkSoundEngine.GetIDFromString(line.VoiceEventKey))
        {
            Require(Time.realtimeSinceStartup < deadline, "The actual dialogue callback posts its original native voice");
            yield return null;
        }
        previousVoice = audio.LastVoicePlayingId;
        var emitter = (GameObject)Read(audio, "voiceObject");
        Require(Playing(emitter).Contains(previousVoice), "The current voice belongs to the island's actual dialogue emitter");
        Call(runtime, "StopMapDialogueVoice");
        yield return null; yield return null;
        Require(AkSoundEngine.GetEventIDFromPlayingID(previousVoice) == 0,
            "The original Voice_StopAll actually stops the prior native voice");
        Call(runtime, "ShowDialogueLine");
        yield return null; yield return null;
        Require(audio.LastVoicePlayingId != 0 && audio.LastVoicePlayingId != previousVoice,
            "The same dialogue can restart after its original stop action");
        previousVoice = audio.LastVoicePlayingId;
        Debug.Log("MAP10_NATIVE_AUDIO_ENTRY_PASSED");
    }

    public static void CheckBattle()
    {
        Require(CurrentMusic() != null && CurrentMusic() != "Map_10_Play",
            "The real battle pushes its original music onto the same stack");
        Require(AkSoundEngine.GetEventIDFromPlayingID(mapMusicPlayingId) == AkSoundEngine.GetIDFromString("Map_10_Play"),
            "The original map voice remains alive while its native pause action runs");
        Debug.Log("MAP10_NATIVE_AUDIO_BATTLE_PAUSE_PASSED");
    }

    public static void CheckReturnedMusic()
    {
        Require(CurrentMusic() == "Map_10_Play" && AkSoundEngine.GetEventIDFromPlayingID(mapMusicPlayingId)
            == AkSoundEngine.GetIDFromString("Map_10_Play"),
            "Leaving the real battle resumes the same native map BGM without restarting it");
        Debug.Log("MAP10_NATIVE_AUDIO_BATTLE_RESUME_PASSED");
    }

    public static IEnumerator CheckClosed()
    {
        yield return new WaitForSecondsRealtime(.6f);
        Require(AkSoundEngine.GetEventIDFromPlayingID(previousVoice) == 0, "Leaving the map stops its dialogue voice");
        var music = UnityEngine.Object.FindObjectOfType<BgmGameObject>();
        Require(music != null && !Playing(music.gameObject).Any(id =>
            AkSoundEngine.GetEventIDFromPlayingID(id) == AkSoundEngine.GetIDFromString("Map_10_Play")),
            "Leaving the map removes its original BGM handle after the source stop fade");
        Debug.Log("MAP10_NATIVE_AUDIO_EXIT_PASSED");
    }
}
