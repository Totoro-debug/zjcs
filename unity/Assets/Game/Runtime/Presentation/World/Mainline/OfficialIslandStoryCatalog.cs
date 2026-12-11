using System;
using System.IO;
using System.Linq;
using UnityEngine;

namespace Zjcs.Presentation.World
{
    // Selected-source story records enter the same dispatcher as formal maps.
    // Historical auxiliary catalogs keep their separately pinned provenance.
    public static class OfficialIslandStoryCatalog
    {
        public static void ApplyCurrentStories(Map10RuntimeStoryData target)
        {
            if (target == null || target.mapClassId != 10 || target.stories == null || target.dialogRoles == null)
                throw new ArgumentException("An initialized island story catalog is required.", nameof(target));
            var asset = Resources.Load<TextAsset>("Map10/current-stories");
            if (!asset) throw new InvalidDataException("Selected-source island stories are missing.");
            var current = JsonUtility.FromJson<Map10RuntimeStoryData>(asset.text);
            if (current == null || string.IsNullOrEmpty(current.manifest) || current.mapClassId != 10
                || current.stories == null || current.stories.Length == 0 || current.dialogRoles == null
                || current.stories.Any(story => story == null || string.IsNullOrEmpty(story.key)
                    || string.IsNullOrEmpty(story.graphJson) || story.nodes == null || story.nodes.Length == 0
                    || story.dialogueGroups == null)
                || current.stories.Select(story => story.key).Distinct().Count() != current.stories.Length
                || current.dialogRoles.Any(role => role == null || role.RoleId <= 0)
                || current.dialogRoles.Select(role => role.RoleId).Distinct().Count() != current.dialogRoles.Length)
                throw new InvalidDataException("Selected-source island story records are invalid.");
            foreach (var story in current.stories)
            {
                int index = Array.FindIndex(target.stories, previous => previous.key == story.key);
                if (index < 0) throw new InvalidDataException("Island story has no integrated dispatcher entry: " + story.key);
                target.stories[index] = story;
            }
            foreach (var role in current.dialogRoles)
            {
                int index = Array.FindIndex(target.dialogRoles, previous => previous.RoleId == role.RoleId);
                if (index < 0) target.dialogRoles = target.dialogRoles.Concat(new[] { role }).ToArray();
                else target.dialogRoles[index] = role;
            }
        }
    }
}
