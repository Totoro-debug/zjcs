// Migrated current application source; see map-gathering-native-source-manifest.json.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.StoryPlayables;

namespace Zjcs.Official.EntityWorldInput
{
    public abstract class ApplyEffectByKey : ApplyOnInit
    {
        public bool IsSource;
        public Transform EffectTransform;
        public Transform EffectPoolTransform;
        public string EffectPathFormat = "UI/Map/ExploreEffect/{0}Appear";
        private string currentEffectKey;
        private GameObject mEffect;
        private readonly Dictionary<string, GameObject> mEffectDic = new Dictionary<string, GameObject>();
        protected abstract string GetEffectKey(GameObject playable);
        protected override void InitImpl(MyPlayable playable, MyPlayableApplyAttribute applyAttr) { }
        protected override void PlayImpl(MyPlayable playable, MyPlayableApplyAttribute applyAttr)
        {
            mEffect = LoadEffect(GetEffectKey(IsSource ? playable.mySource : playable.myTarget));
            if (mEffect)
            {
                mEffect.transform.localPosition = Vector3.zero;
                mEffect.SetActive(true);
                playable.OnStop += PlayableOnStop;
            }
        }
        private void PlayableOnStop(MyPlayable value)
        {
            if (mEffect) mEffect.SetActive(false);
            myPlayable.OnStop -= PlayableOnStop;
        }
        private GameObject LoadEffect(string name)
        {
            if (!string.IsNullOrEmpty(currentEffectKey) && currentEffectKey.Equals(name)) return mEffect;
            currentEffectKey = name;
            if (!mEffectDic.TryGetValue(currentEffectKey, out var value))
            {
                string path = string.Format(EffectPathFormat, currentEffectKey);
                var prefab = Resources.Load<GameObject>("World/MapModules/GatheringModels/" + path.Replace("/", "__"));
                if (!prefab) throw new InvalidOperationException("Original gathering effect is missing: " + path);
                // The verified collection effects contain native particle and
                // renderer components only; no scene dependency injection is required.
                if (prefab.GetComponentsInChildren<MonoBehaviour>(true).Length != 0)
                    throw new InvalidOperationException("Bind the gathering effect's new component dependencies before loading it.");
                value = UnityEngine.Object.Instantiate(prefab, EffectTransform, false);
                mEffectDic[currentEffectKey] = value;
            }
            if (mEffect) mEffect.transform.SetParent(EffectPoolTransform);
            value.transform.SetParent(EffectTransform);
            return value;
        }
    }
}
