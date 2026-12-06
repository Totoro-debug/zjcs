using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;

namespace Zjcs.Offline.World.NativeMap14SharedEntities
{
    public sealed partial class MainlineSharedWorld
    {
        // Borrow the live character's mover. Its original builder supplies the
        // rotated body and effective movement mask; the ground owns occupancy.
        public int[][] FindCharacterPath(int startX, int startY, int targetX, int targetY,
            Func<int, int, bool> canEnd = null, int preferDistance = 0,
            bool preciseTarget = true, int overrideMoveMask = 0, int maxSteps = -1,
            int[][] firstSteps = null)
        {
            RequireNavigation();
            Type pos = Assemblies.CommonType("Pos2d");
            object Position(int x, int y) => Activator.CreateInstance(pos, x, y);
            object mover = CharacterComponent(ClientCharacter, "GridMoverComponent");
            object builder = mover.GetType().GetMethod("CreatePathBuilder", new[] { pos, pos, typeof(int) })
                .Invoke(mover, new[] { Position(startX, startY), Position(targetX, targetY), (object)overrideMoveMask });
            void With(string name, object value) => builder.GetType().GetMethod(name).Invoke(builder, new[] { value });
            With("WithPreferDist", preferDistance);
            With("WithPreciseTarget", preciseTarget);
            With("WithMaxStep", maxSteps);
            if (canEnd != null)
            {
                var callback = new NavigationEndCheck(canEnd);
                Type delegateType = builder.GetType().GetMethod("WithCheckEndDel").GetParameters()[0].ParameterType;
                MethodInfo check = typeof(NavigationEndCheck).GetMethod(nameof(NavigationEndCheck.Check)).MakeGenericMethod(pos);
                With("WithCheckEndDel", Delegate.CreateDelegate(delegateType, callback, check));
            }
            if (firstSteps != null)
            {
                var list = (IList)Activator.CreateInstance(typeof(List<>).MakeGenericType(pos));
                foreach (int[] point in firstSteps)
                {
                    if (point == null || point.Length != 2) throw new ArgumentException("Invalid first-step coordinate.", nameof(firstSteps));
                    list.Add(Position(point[0], point[1]));
                }
                With("WithFirstStepPosList", list);
            }
            object context = builder.GetType().GetMethod("Build").Invoke(builder, null);
            var result = (IEnumerable)mover.GetType().GetMethod("FindPath").Invoke(mover, new[] { context });
            if (result == null) return null;
            var path = new List<int[]>();
            foreach (object point in result)
                path.Add(new[] { (int)NativeMap14SharedPrefabs.Get(point, "X"), (int)NativeMap14SharedPrefabs.Get(point, "Y") });
            return path.ToArray();
        }

        public bool CanCharacterStand(int x, int y)
        {
            RequireNavigation();
            object mover = CharacterComponent(ClientCharacter, "GridMoverComponent");
            return (bool)mover.GetType().GetMethod("CanStand").Invoke(mover,
                new[] { Activator.CreateInstance(Assemblies.CommonType("Pos2d"), x, y), null });
        }

        public bool IsInStageInteractionRange(int placementId, int x, int y)
        {
            RequireNavigation();
            object stage = NavigationStage(placementId);
            return stage != null && (bool)stage.GetType().GetMethod("InInteractiveRange")
                .Invoke(stage, new[] { Activator.CreateInstance(Assemblies.CommonType("Pos2d"), x, y) });
        }

        public bool HasNavigationStage(int placementId)
        {
            RequireNavigation();
            return NavigationStage(placementId) != null;
        }

        private object NavigationStage(int placementId)
        {
            var entities = (IDictionary)NativeMap14SharedPrefabs.Get(Root.Container, "EntityDict");
            var lookup = LoEntityIds.GetType().GetMethod("TryGetEntIdByLoEntId");
            foreach (long owner in new[] { containerId, publicContainerId })
            {
                if (owner == 0) continue;
                object[] arguments = { owner, placementId, null };
                if ((bool)lookup.Invoke(LoEntityIds, arguments) && entities.Contains(arguments[2]))
                    return CharacterComponent(entities[arguments[2]], "WorldStageComponent");
            }
            return null;
        }

        private void RequireNavigation()
        {
            RequireActive();
            if (!IsReady || ClientCharacter == null)
                throw new InvalidOperationException("Start the owning original map character before navigating.");
        }

        private sealed class NavigationEndCheck
        {
            private readonly Func<int, int, bool> callback;
            public NavigationEndCheck(Func<int, int, bool> callback) => this.callback = callback;
            public bool Check<T>(T point) => callback((int)NativeMap14SharedPrefabs.Get(point, "X"),
                (int)NativeMap14SharedPrefabs.Get(point, "Y"));
        }
    }
}
