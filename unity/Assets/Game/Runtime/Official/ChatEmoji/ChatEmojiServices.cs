using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.ChatEmoji
{
    // Views of the original shared configuration objects; language selection
    // remains in ChatEmojiInfo.GetSubResPath in the loaded shared assembly.
    public interface IChatEmojiInfo
    {
        int Id { get; }
        int Index { get; }
        int PackageId { get; }
        string ResourcePath { get; }
        string GetSubResPath(object language);
    }
    public interface IChatEmojiPackageInfo { string AssetName { get; } }
    public interface IChatEmojiServices
    {
        IChatEmojiInfo Emoji(int id);
        IChatEmojiPackageInfo Package(int id);
        object CurrentLanguage { get; }
        Color EmojiMaskColor { get; }
        IProfessionImageResourceLoader Resources { get; }
        IProfessionAssetOperation<GameObject> LoadPrefab(string path);
        T Instantiate<T>(GameObject prefab,Transform parent) where T:Component;
    }
}
