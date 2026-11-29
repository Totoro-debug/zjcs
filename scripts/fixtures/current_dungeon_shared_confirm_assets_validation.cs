using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.PartnersUI;

public static class CurrentDungeonSharedConfirmAssetsValidation
{
    [Serializable]sealed class Fixture{public Row[] prefabs;public Sound[] audio;}
    [Serializable]sealed class Row{public string name;public int transforms;}
    [Serializable]sealed class Sound{public string name,pcm_sha256;public int frames,channels,rate;}
    public static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-shared-confirm-fixture.json")));
        var root=Resources.Load<GameObject>("UI/ConfirmDialog");
        var catalog=OfficialPartnerConfirmAssetCatalog.LoadDefault();
        if(catalog.Prefab!=root||!catalog.Texts.text.Contains("911_156995"))throw new InvalidOperationException("The existing confirmation catalog must resolve the current generic prefab and language");
        var language=new OfflinePartnerLocalizationService(catalog.Texts);
        if(language.GetText("confirmation",Zjcs.Official.World.NativeLabelUI.Framework.LanguageType.zh_CN)=="confirmation")throw new InvalidOperationException("The existing confirmation localizer must read the current catalog");
        if(!root||root.GetComponentsInChildren<Transform>(true).Length!=fixture.prefabs[0].transforms)throw new InvalidOperationException("Complete shared confirmation hierarchy differs");
        foreach(var node in root.GetComponentsInChildren<Transform>(true))
            if(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)!=0)throw new InvalidOperationException("Missing shared confirmation controller: "+node.name);
        var view=root.GetComponent<WorldConfirmDialog>();
        if(!view||!view.TitleText||!view.ContentText||!view.HintText||!view.HintGo||!view.ConfirmBtn||!view.CancelBtn||!view.ConfirmText||!view.CancelText||!view.PopupWindow||!view.LockMaskWithTime||!view.HyperLinkClickListener||!view.CancelBtnLayoutElement)
            throw new InvalidOperationException("Original confirmation serialized fields are unbound");
        if(view.CancelBtnCustomWidth!=262||!view.PopupWindow.mShowClip||!view.PopupWindow.mHideClip||!view.PopupWindow.CloseByClickMask)
            throw new InvalidOperationException("Original confirmation defaults differ");
        foreach(var sound in root.GetComponentsInChildren<WorldButtonSound>(true))
            if(!sound.ClickEvent)throw new InvalidOperationException("Original confirmation click PCM is unbound");
        foreach(var sound in root.GetComponentsInChildren<WorldPopupWindowSound>(true))
            if(sound.ShowSound||!sound.HideSound)throw new InvalidOperationException("Preserve the original empty show event and bound hide PCM");
        var clips=root.GetComponentsInChildren<WorldButtonSound>(true).Select(s=>s.ClickEvent)
            .Concat(root.GetComponentsInChildren<WorldPopupWindowSound>(true).SelectMany(s=>new[]{s.ShowSound,s.HideSound})).Where(c=>c).Distinct().ToArray();
        if(clips.Length!=fixture.audio.Length)throw new InvalidOperationException("Original confirmation sound event closure differs");
        foreach(var expected in fixture.audio)
        {
            var clip=clips.Single(c=>c.name==expected.name);
            if(clip.samples!=expected.frames||clip.channels!=expected.channels||clip.frequency!=expected.rate)throw new InvalidOperationException("Imported confirmation PCM format differs");
            var samples=new float[clip.samples*clip.channels];if(!clip.GetData(samples,0))throw new InvalidOperationException("Imported confirmation PCM is unreadable");
            var pcm=new byte[samples.Length*2];for(int i=0;i<samples.Length;i++){short value=(short)Mathf.Clamp(Mathf.RoundToInt(samples[i]*32768f),-32768,32767);pcm[i*2]=(byte)value;pcm[i*2+1]=(byte)(value>>8);}
            using(var sha=SHA256.Create())if(BitConverter.ToString(sha.ComputeHash(pcm)).Replace("-","").ToLowerInvariant()!=expected.pcm_sha256)
            {
                File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),expected.name+"-imported.pcm"),pcm);
                throw new InvalidOperationException("Imported confirmation samples differ from the current decoded source: "+expected.name);
            }
        }
    }
}
