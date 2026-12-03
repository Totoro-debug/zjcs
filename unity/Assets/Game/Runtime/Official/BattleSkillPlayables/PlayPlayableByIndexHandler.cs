using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.EntityActions;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableManager;

namespace Zjcs.Official.BattleSkillPlayables
{
    public struct PlayPlayableByIndexData
    {
        public EcEntityIdentifier Source, Target;
        public int Index;
    }

    // Current original handler. The existing entity lookup replaces the
    // application's fight-root container; playback/release order is retained.
    [Serializable]
    public sealed class PlayPlayableByIndexHandler : FightViewHandlerBase<PlayPlayableByIndexData>
    {
        [SerializeField] private List<GameObject> mPlayables = new List<GameObject>();
        [SerializeField] private bool mStopOnRelease = true;
        private IMyActionEntityLookup mEntities;
        private IMyPlayableManager mMyPlayableManager;
        private MyPlayable mCurrentPlaying;

        protected override void OnInit(IFightViewHandlerHost host)
        {
            mEntities = host.ServiceProvider?.GetService(typeof(IMyActionEntityLookup)) as IMyActionEntityLookup;
            mMyPlayableManager = host.ServiceProvider?.GetService(typeof(IMyPlayableManager)) as IMyPlayableManager;
        }
        protected override void OnRelease()
        {
            mEntities = null;
            mMyPlayableManager = null;
            if (mStopOnRelease && mCurrentPlaying) mCurrentPlaying.Stop();
            mCurrentPlaying = null;
        }
        protected override void HandleData(PlayPlayableByIndexData data)
        {
            if (mEntities == null) return;
            MyEntity source = mEntities.GetEntity(data.Source), target = mEntities.GetEntity(data.Target);
            if (!source || !target)
            { Debug.LogError("[PlayPlayableByIndexHandler] SourceEntity or TargetEntity is invalid"); return; }
            if (data.Index < 0 || data.Index >= mPlayables.Count)
            { Debug.LogError("[PlayPlayableByIndexHandler] Index is invalid " + data.Index + "/" + mPlayables.Count); return; }
            if (mCurrentPlaying) { mCurrentPlaying.Stop(); mCurrentPlaying = null; }
            GameObject prefab = mPlayables[data.Index];
            if (!prefab) Debug.LogError("[PlayPlayableByIndexHandler] Playable is invalid " + data.Index);
            else mCurrentPlaying = mMyPlayableManager?.Play(prefab, source.gameObject, target.gameObject);
        }
        public override void TryGetPlayables(ref HashSet<GameObject> playables)
        {
            if (playables == null || mPlayables == null) return;
            foreach (GameObject prefab in mPlayables) if (prefab) playables.Add(prefab);
        }
    }
}
