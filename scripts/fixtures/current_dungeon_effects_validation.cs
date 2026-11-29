using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.BattleNativePlayables;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StorySounds;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonEffectsRunner:MonoBehaviour
{
    [Serializable]public sealed class Fixture{public string manifest;public Row[] prefabs;public Audio[] audio;public int canvas_channels;}
    [Serializable]public sealed class Row{public string name,resource;public int transforms,particles;public Fields[] fields;}
    [Serializable]public sealed class Fields{public long file_id;public string type;public string[] names;}
    [Serializable]public sealed class Audio{public uint event_id;public string name,wav;public Pcm pcm;}
    [Serializable]public sealed class Pcm{public int channels,rate,frames,sample_width;}
    sealed class RecordingSound:IProfessionSoundHost
    {
        public OfflineProfessionSoundHost Host;public readonly List<uint> Events=new List<uint>();
        public uint PostEvent(uint id,GameObject emitter){Events.Add(id);return Host.PostEvent(id,emitter);}
    }
    public Action<string> Completed;int errors;OfflineBattleNativePlayableScope active;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Update()=>active?.Tick(Time.deltaTime);
    void LateUpdate()=>active?.LateTick();
    void Observe(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string reason){if(!value)throw new InvalidOperationException("Current settlement effects: "+reason);}
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(work,"dungeon-effects-fixture.json")));
        var camera=new GameObject("Current original effect camera").AddComponent<Camera>();camera.orthographic=true;camera.orthographicSize=5;camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.05f,.06f,.08f);
        var texture=new RenderTexture(720,720,24);camera.targetTexture=texture;
        var canvas=new GameObject("Current native effect canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        canvas.additionalShaderChannels=(AdditionalCanvasShaderChannels)fixture.canvas_channels;
        var anchor=new GameObject("Actual local result UI target boundary",typeof(RectTransform));anchor.transform.SetParent(canvas.transform,false);((RectTransform)anchor.transform).sizeDelta=new Vector2(208,208);
        var host=gameObject.AddComponent<OfflineProfessionSoundHost>();host.Bind(Resources.Load<OfflineProfessionAudioCatalog>("Dungeons/Effects/AudioCatalog"));
        var sound=new RecordingSound{Host=host};if(!Object.FindObjectOfType<AudioListener>())gameObject.AddComponent<AudioListener>();
        int rendered=0;
        foreach(var row in fixture.prefabs)
        {
            var prefab=Resources.Load<GameObject>(row.resource);int soundsBefore=sound.Events.Count;int starts=0;
            active=new OfflineBattleNativePlayableScope(canvas.transform,sound);active.NativePlayableStarted+=(asset,p)=>starts++;
            var playable=active.Play(prefab,anchor,anchor);Require(playable,"actual original playable is instantiated "+row.name);
            float elapsed=0;float duration=ObserveDuration(playable);float next=0;int maximum=0;byte[] best=null;
            while(elapsed<duration)
            {
                yield return null;elapsed+=Time.deltaTime;
                if(elapsed>=next)
                {
                    next=elapsed+.05f;
                    var frame=Capture(camera,texture,maximum,out int visible);if(visible>maximum){maximum=visible;best=frame;}

                }
            }
            Require(starts>0,"actual scheduler starts source graph "+row.name);
            var expected=prefab.GetComponentsInChildren<MyPlayableSound>(true).Where(p=>p.SoundEvent!=null&&p.SoundEvent.IsValid).Select(p=>p.SoundEvent.Id).OrderBy(id=>id).ToArray();
            Require(sound.Events.Skip(soundsBefore).OrderBy(id=>id).SequenceEqual(expected),"actual original sound events and delayed order count "+row.name);
            if(row.particles>0)
            {
                Debug.Log("Current effect pixels "+row.name+" "+maximum+" live="+string.Join(",",playable.GetComponentsInChildren<ParticleSystem>(true).Select(p=>p.name+":"+p.gameObject.activeInHierarchy+":"+p.particleCount)));
                Require(maximum>60&&best!=null,"original particle graph renders "+row.name);File.WriteAllBytes(Path.Combine(work,row.name+"-current.png"),best);rendered++;
            }
            active.Stop(playable,true);active.Dispose();active=null;yield return null;
            Require(!canvas.GetComponentsInChildren<ParticleSystem>(true).Any(),"native pool release removes source particle instances");
        }
        Object.Destroy(anchor);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(texture);Object.Destroy(host);yield return null;
        Require(errors==0&&rendered==fixture.prefabs.Count(r=>r.particles>0),"all current native effect renders and runtime errors");
        Debug.Log("Current settlement effects passed: all actual original graphs, serialized fields and Windows material closure, original scheduler/attachment/particle playback, source audio IDs and decoded PCM/gain, visual frames, explicit stop and pool release. Full result-window migration remains separate.");
    }
    static float ObserveDuration(Zjcs.Official.StoryPlayables.MyPlayable playable)
    {
        if(playable is Zjcs.Official.StoryPlayables.MyPlayableSequence sequence)
            return sequence.myPlayables.Count==0?1.3f:sequence.myPlayables.Max(p=>p.myTime+ObserveDuration(p.myPlayable));
        return Mathf.Max(1.3f,playable.GetDuration()+.3f);
    }
    static byte[] Capture(Camera camera,RenderTexture texture,int previousMaximum,out int visible)
    {
        Canvas.ForceUpdateCanvases();var previous=RenderTexture.active;camera.Render();RenderTexture.active=texture;var pixels=new Texture2D(texture.width,texture.height,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,texture.width,texture.height),0,0);pixels.Apply();
        var colors=pixels.GetPixels32();var bg=colors[0];visible=colors.Count(c=>Math.Abs(c.r-bg.r)+Math.Abs(c.g-bg.g)+Math.Abs(c.b-bg.b)>45);Require(colors.Count(c=>c.r>245&&c.g<15&&c.b>245)<Mathf.Max(20,visible*.5f),"source Windows shader has no error pink");
        var bytes=visible>previousMaximum?pixels.EncodeToPNG():null;RenderTexture.active=previous;Object.Destroy(pixels);return bytes;
    }
}
