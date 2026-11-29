using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.StorySounds;
using Zjcs.Presentation.Home;

public static class CurrentDungeonEffectsAssetsValidation
{
    static void Require(bool value,string reason){if(!value)throw new InvalidOperationException("Current effects import: "+reason);}
    public static void Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");var fixture=JsonUtility.FromJson<CurrentDungeonEffectsRunner.Fixture>(File.ReadAllText(Path.Combine(work,"dungeon-effects-fixture.json")));
        var effects=DailyDungeonEffectsCatalog.Load();Require(effects.manifest==fixture.manifest,"current effects source version");
        var references=effects.grades.Select(r=>r.effect).Concat(effects.qualities.SelectMany(r=>new[]{r.open,r.loopEquip,r.loopPiece})).Concat(effects.resultQualityChanges.Select(r=>r.effect)).Concat(new[]{effects.openChest,effects.otherOpenChest,effects.defaultQualityChange}).Where(r=>!string.IsNullOrEmpty(r)).Distinct().OrderBy(r=>r);
        Require(references.SequenceEqual(fixture.prefabs.Select(r=>r.resource).OrderBy(r=>r)),"runtime catalog references complete current original graphs");
        var catalog=Resources.Load<OfflineProfessionAudioCatalog>(DailyDungeonEffectsCatalog.AudioResourcePath);Require(catalog&&catalog.Events.Length==fixture.audio.Length,"complete current audio catalog");
        foreach(var row in fixture.prefabs)
        {
            var root=Resources.Load<GameObject>(row.resource);Require(root&&root.GetComponentsInChildren<Transform>(true).Length==row.transforms,"full native hierarchy "+row.name);
            Require(root.GetComponentsInChildren<TrailRenderer>(true).Length==0,"shared trail pool cleanup remains inactive for this original graph");
            foreach(var node in root.GetComponentsInChildren<Transform>(true))Require(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)==0,"all source components are ported "+row.name);
            var path=AssetDatabase.GetAssetPath(root);var ids=root.GetComponentsInChildren<MonoBehaviour>(true).ToDictionary(m=>{AssetDatabase.TryGetGUIDAndLocalFileIdentifier(m,out string guid,out long id);return id;});
            foreach(var fields in row.fields)
            {
                Require(ids.ContainsKey(fields.file_id),"original native script identity "+fields.file_id);var serialized=new SerializedObject(ids[fields.file_id]);
                foreach(string field in fields.names)Require(serialized.FindProperty(field)!=null,"preserve current serialized field "+fields.type+"."+field);
            }
            foreach(var sound in root.GetComponentsInChildren<MyPlayableSound>(true))
                if(sound.SoundEvent!=null&&sound.SoundEvent.IsValid)Require(catalog.Events.Any(e=>e.EventId==sound.SoundEvent.Id),"exact original sound event resolves");
            foreach(string asset in AssetDatabase.GetDependencies(path,true))
                if(asset.EndsWith(".mat"))
                {var material=AssetDatabase.LoadAssetAtPath<Material>(asset);Require(material&&material.shader&&material.shader.isSupported,"current Windows shader "+asset);}
        }
        string repository=Environment.GetEnvironmentVariable("ZJCS_REPOSITORY_ROOT");
        foreach(var row in fixture.audio)
        {
            var entry=catalog.Events.Single(e=>e.EventId==row.event_id);var clip=entry.Clip;Require(clip&&clip.channels==row.pcm.channels&&clip.frequency==row.pcm.rate&&clip.samples==row.pcm.frames,"original audio shape "+row.name);
            clip.LoadAudioData();var samples=new float[clip.samples*clip.channels];Require(clip.GetData(samples,0),"imported PCM data "+row.name);
            byte[] data=ReadWave(Path.Combine(repository,row.wav));Require(data.Length==samples.Length*row.pcm.sample_width&&row.pcm.sample_width==2,"original decoded PCM length");
            float maximum=0;for(int i=0;i<samples.Length;i++){short value=(short)(data[i*2]|data[i*2+1]<<8);maximum=Mathf.Max(maximum,Mathf.Abs(samples[i]-value/32768f));}
            Require(maximum<=1f/32768+1e-6f&&samples.Any(v=>Mathf.Abs(v)>.001f),"original gain and imported nonzero PCM "+row.name);
        }
    }
    static byte[] ReadWave(string path)
    {
        using(var stream=File.OpenRead(path))using(var reader=new BinaryReader(stream))
        {
            Require(new string(reader.ReadChars(4))=="RIFF","original WAV header");reader.ReadUInt32();Require(new string(reader.ReadChars(4))=="WAVE","original WAV type");
            while(stream.Position<stream.Length)
            {string name=new string(reader.ReadChars(4));int size=reader.ReadInt32();if(name=="data")return reader.ReadBytes(size);stream.Seek(size+(size&1),SeekOrigin.Current);}
        }
        throw new InvalidOperationException("Original WAV has no PCM data");
    }
}
