using System;
using System.Collections.Generic;
using Zjcs.Offline.Story;

static class StoryNearestEntityValidation
{
    sealed class Entity
    {
        public string Name; public int? Distance; public int Type, Region;
        public Entity(string name, int? distance, int type = 101, int region = 0)
        { Name = name; Distance = distance; Type = type; Region = region; }
    }
    static void Require(bool value, string message) { if (!value) throw new Exception(message); }
    public static void Check()
    {
        var first = new Entity("first", 3); var tied = new Entity("tied", 3);
        var wrong = new Entity("wrong type", 1, 503); var wrongRegion = new Entity("wrong region", 1, 101, 1);
        var noGrid = new Entity("no grid", null);
        var checkedNames = new List<string>();
        Entity Find(params Entity[] entries) => StoryNearestEntityQuery.Find(entries, e => e.Distance,
            e => { checkedNames.Add(e.Name); return e.Type == 101 && e.Region == 0; });
        Require(Find(wrong, wrongRegion, noGrid, first, tied) == first, "Filter stage type and region, retain first distance tie");
        Require(!checkedNames.Contains("tied") && !checkedNames.Contains("no grid"), "No component queries on tied or missing-grid candidates");
        Require(Find(tied, first) == tied, "Ties use container order, not identity or position sorting");
        var closer = new Entity("closer", 2);
        Require(Find(first, closer, tied) == closer, "Closer matching candidate replaces the previous candidate");
        Require(Find() == null && Find(wrong, wrongRegion, noGrid) == null, "No matching display yields no entity");
        var roundedFirst = new Entity("float first", 16777217);
        var roundedSecond = new Entity("float second", 16777216);
        Require(Find(roundedFirst, roundedSecond) == roundedFirst, "Preserve original float accumulator comparisons");
        Console.WriteLine("Story nearest entity: stage/region filtering, missing grid, first-tie order, closer replacement and float comparison passed.");
    }
}
