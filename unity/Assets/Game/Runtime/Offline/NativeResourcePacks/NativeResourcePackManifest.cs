using System;

namespace Zjcs.Offline.NativeResourcePacks
{
    [Serializable]
    public sealed class NativeResourcePackManifest
    {
        public int format;
        public string unityVersion;
        public string sourceCommit;
        public NativeResourceBundle[] bundles;
        public NativeResourceEntry[] resources;
    }

    [Serializable]
    public sealed class NativeResourceBundle
    {
        public string name, file, sha256;
        public long bytes;
        public string[] dependencies;
    }

    [Serializable]
    public sealed class NativeResourceEntry
    {
        public string resource, bundle, asset, sourceGuid;
    }

    [Serializable]
    public sealed class NativeResourcePackRequirement
    {
        public string indexSha256;
    }
}
