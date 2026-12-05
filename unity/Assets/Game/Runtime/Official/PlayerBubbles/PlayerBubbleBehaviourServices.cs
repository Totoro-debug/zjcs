using System;
using UnityEngine;
namespace Zjcs.Official.PlayerBubbles
{
    // Projections of the original shared status and retained local resource operations.
    public interface IPlayerBubbleBehaviourData
    {
        PlayerBehaviourStatus Status { get; }
    }
    public interface IPlayerBubbleEatCookingData:IPlayerBubbleBehaviourData
    {
        int UseItemId { get; }
    }
    public interface IPlayerBubblePrefabHandle:IDisposable { GameObject Result { get; } }
    public interface IPlayerBubbleSpriteHandle:IDisposable { Sprite Result { get; } }
    public interface IPlayerBubblePrefabLoader
    {
        IPlayerBubblePrefabHandle LoadPrefab(string path);
    }
    public interface IPlayerBubbleCookingResources
    {
        string ItemIcon(int itemId);
        IPlayerBubbleSpriteHandle LoadSprite(string path);
    }
}
