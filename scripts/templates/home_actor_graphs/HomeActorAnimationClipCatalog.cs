public sealed class HomeActorAnimationClipCatalog
{
    private readonly Newtonsoft.Json.Linq.JObject clips;
    private readonly Dictionary<string,AnimationClip> loaded=new Dictionary<string,AnimationClip>(StringComparer.Ordinal);
    public HomeActorAnimationClipCatalog(string json)
    {
        clips=(Newtonsoft.Json.Linq.JObject)Newtonsoft.Json.Linq.JObject.Parse(json)["clips"];
    }
    public static HomeActorAnimationClipCatalog Load()
    {
        var asset=Resources.Load<TextAsset>("Home/ActorGraphs/animation-clips");
        if(!asset) throw new InvalidOperationException("Current original actor animation bindings are unavailable");
        return new HomeActorAnimationClipCatalog(asset.text);
    }
    public AnimationClip Resolve(string identity,Newtonsoft.Json.Linq.JObject descriptor)
    {
        var binding=clips[identity] ?? throw new KeyNotFoundException("Original actor animation object is not bound: "+identity);
        if((string)descriptor["kind"]!="AnimationClip" || (string)descriptor["name"]!=(string)binding["name"])
            throw new InvalidOperationException("Original graph animation descriptor differs: "+identity);
        if(loaded.TryGetValue(identity,out var clip)) return clip;
        clip=Resources.Load<AnimationClip>((string)binding["resource"]);
        if(!clip || clip.name!=(string)binding["name"] || clip.isLooping!=(bool)binding["loop"]
            || Mathf.Abs(clip.length-(float)binding["duration"])>.00001f || clip.frameRate!=(float)binding["sample_rate"])
            throw new InvalidOperationException("Original actor animation payload differs: "+identity);
        loaded.Add(identity,clip);return clip;
    }
}
