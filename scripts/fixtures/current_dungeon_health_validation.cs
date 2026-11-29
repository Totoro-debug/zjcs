    sealed class HealthSource : Zjcs.Official.ProfessionUI.IWorldCharacterHp
    {
        public long LastMaxHp { get; set; }
        public long Hp { get; set; }
        Action maxUpdated,hpUpdated;
        public int MaxListeners,HpListeners;
        public event Action MaxHpUpdated { add { maxUpdated+=value;MaxListeners++; } remove { maxUpdated-=value;MaxListeners--; } }
        public event Action HpUpdated { add { hpUpdated+=value;HpListeners++; } remove { hpUpdated-=value;HpListeners--; } }
        public void Change(long maximum,long hp) { LastMaxHp=maximum;Hp=hp;maxUpdated?.Invoke();hpUpdated?.Invoke(); }
    }
    static void CheckHealthLifecycle()
    {
        var original=Resources.Load<GameObject>("Dungeons/UI/DailyDungeonBigMapDialog").GetComponentsInChildren<Zjcs.Official.ProfessionUI.WorldGameCharacterHpUI>(true)[0];
        var parent=new GameObject("Inactive native health staging");parent.SetActive(false);
        var field=typeof(Zjcs.Official.ProfessionUI.WorldGameCharacterHpUI).GetField("mSlider",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic);
        var originalSlider=(Slider)field.GetValue(original);
        var instance=Object.Instantiate(originalSlider.gameObject,parent.transform,false);
        var slider=instance.GetComponent<Slider>();Require(slider,"native health slider hierarchy");
        var health=instance.AddComponent<Zjcs.Official.ProfessionUI.WorldGameCharacterHpUI>();field.SetValue(health,slider);
        var source=new HealthSource { LastMaxHp=1000,Hp=350 };
        health.Init(source);Require(source.MaxListeners==0&&source.HpListeners==0,"inactive health subscriptions");
        instance.SetActive(true);parent.SetActive(true);
        Require(source.MaxListeners==1&&source.HpListeners==1&&slider.maxValue==1000&&slider.value==350,"initial health order and subscriptions");
        source.Change(1600,1200);Require(slider.maxValue==1600&&slider.value==1200,"native max/current HP events");
        instance.SetActive(false);Require(source.MaxListeners==0&&source.HpListeners==0,"health unsubscribe on disable");
        source.Change(900,850);instance.SetActive(true);
        Require(source.MaxListeners==1&&source.HpListeners==1&&slider.maxValue==900&&slider.value==850,"health refresh after re-enable");
        instance.SetActive(false);Require(source.MaxListeners==0&&source.HpListeners==0,"no retained health subscriptions");
        Object.Destroy(parent);
    }
