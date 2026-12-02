using System;
using System.Linq;
using UnityEngine;
using Zjcs.Official.World.NativeEnvironment;
using Zjcs.Official.World.NativeMap12Labels;

namespace Zjcs.Presentation.World.NativeMap12
{
    internal sealed class Map12WorldEnvironment : MainlineWorldEnvironment
    {
        internal Map12LabelData Data { get; }

        public Map12WorldEnvironment(MapGroundRoot root, MapEnvData config, IMap12NativeWorldState state)
            : this(root, config, state, LoadData())
        {
        }

        private Map12WorldEnvironment(MapGroundRoot root, MapEnvData config, IMap12NativeWorldState state, Map12LabelData data)
            : base(root, config, state, 12, data.origin, data.width, data.height, data.regionGrid,
                data.maxProgress, data.regions.Select(region => region.Region).ToArray(), progressBeforeActivation: false)
        {
            Data = data;
        }

        private static Map12LabelData LoadData()
        {
            var source = Resources.Load<TextAsset>("Map12/Native/region-label-data");
            var data = source ? JsonUtility.FromJson<Map12LabelData>(source.text) : null;
            if (data?.manifest != "871_156598" || data.regions?.Length != 99)
                throw new InvalidOperationException("Unbound Map12 region configuration.");
            return data;
        }
    }
}
