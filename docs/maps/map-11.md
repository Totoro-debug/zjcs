# 11 森之国

[地图索引](README.md) · [总索引](../README.md)

状态：未完成

共用地图迁移及活动保存规则见[世界地图](world-map.md)，开放范围见[离线政策](../common/offline-access.md)。

既有对话立绘与表情沿当前官方组件中的精灵代理更新，图片与立绘布局配套维护，见[当前立绘来源](../../assets/reference/official-map/current-map11-map12-dialogue-portraits-source-manifest.json)。新版右侧专用图仅沿已有表情的实际引用补齐，继续使用现有左右侧表情加载字段。

既有对白与背景音乐按[当前音频来源](../../assets/reference/official-map/current-existing-map-audio-source-manifest.json)绑定 `911_156995`；原始音频包内容一致时沿用既有转换文件、GUID 与加载路径，音频配置同步版本标识。

## 自定义实现

- 失落女神像在对应地区探索度达到 100% 后激活，每座首次激活统一增加床经验收益与小推车金币收益各 1%，不叠加原表其他资源奖励。普通女神激活不使用地区珍宝预览作奖励；遗失女神探寻另见[命运探寻](../travel-notes/world-exploration.md)。
- 女神传送使用[主线共用落点规则](world-map.md#主线地图公共模块)。
- 机关终端按关联锁状态解锁，重置恢复机关初始状态与踏板计数；锁 413 对缺失实体 423 的状态更新按用户确认跳过，其余结果继续，其他未知目标仍报错，不扩大例外。
- 一键解谜成功消耗一把破局之匙，重置免费；购买资源不足时可兑换，关闭兑换或商店后走原购买失败分支，返回机关选项。
- 剧情条件选择按原顺序取首个满足或相等项，均无匹配走默认出口。魔女激活数为跨地图去重总数，奖励按激活前计数处理。
- 英雄与魔女共用每日一次访问；状态保存至下一场任意战斗生效，战后清除，百分比减生命至少保留一点。女神探索激活不占访问额度。
- 组队改用原剧情 NPC，不虚构玩家；后续地图按用户指定范围逐步迁移。

## 区域详情

字段、完成口径及来源见[主线分章详情](mainline.md#字段口径)；本章单机差异见本页约定及[地图公共规则](world-map.md)。

### 区域 0：森之国一

- 区域 ID：`11:0`。
- 区域类型：Main（主线）。
- 区域名称：森之国一。
- 区域命运探寻奖励：英杰追风发带（61715）、迷梦水晶（62113）、星斑瓢虫（62514）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[0]；区域等级 10，SubRank=2；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 1：高地树林

- 区域 ID：`11:1`。
- 区域类型：Branch（支线）。
- 区域名称：高地树林。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[1]；区域等级 12，SubRank=2；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 2：森之国二

- 区域 ID：`11:2`。
- 区域类型：Main（主线）。
- 区域名称：森之国二。
- 区域命运探寻奖励：黄金王之斧（61514）、蛛网眼罩（62115）、焦栗（62902）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[2]；区域等级 12，SubRank=2；进入条件 `1205 {"MapClassId":11,"Region":0,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 3：石之遗迹一

- 区域 ID：`11:3`。
- 区域类型：Branch（支线）。
- 区域名称：石之遗迹一。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[3]；区域等级 12，SubRank=2；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 4：潮湿树林

- 区域 ID：`11:4`。
- 区域类型：Branch（支线）。
- 区域名称：潮湿树林。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[4]；区域等级 16，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 5：月影之森

- 区域 ID：`11:5`。
- 区域类型：Branch（支线）。
- 区域名称：月影之森。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[5]；区域等级 12，SubRank=2；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 6：森之国三

- 区域 ID：`11:6`。
- 区域类型：Main（主线）。
- 区域名称：森之国三。
- 区域命运探寻奖励：止水无波臂甲（61801）、幻象打火匣（62408）、辉石项链（62515）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[6]；区域等级 14，SubRank=2；进入条件 `4003 {"StoryKey":"SenSenThanks","Count":1,"Op":">=","_type":"StoryCountCondition"}`。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 7：密林营地

- 区域 ID：`11:7`。
- 区域类型：Branch（支线）。
- 区域名称：密林营地。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[7]；区域等级 14，SubRank=2；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 8：森之国四

- 区域 ID：`11:8`。
- 区域类型：Main（主线）。
- 区域名称：森之国四。
- 区域命运探寻奖励：幻想风色诗篇（61714）、蝎尾胸针（62114）、珍珠手串（62809）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[8]；区域等级 16，SubRank=2；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 9：风之谷

- 区域 ID：`11:9`。
- 区域类型：Branch（支线）。
- 区域名称：风之谷。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[9]；区域等级 17，SubRank=2；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 10：归木村

- 区域 ID：`11:10`。
- 区域类型：Main（主线）。
- 区域名称：归木村。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[10]；区域等级 19，SubRank=2；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 11：巨魔巢穴

- 区域 ID：`11:11`。
- 区域类型：Branch（支线）。
- 区域名称：巨魔巢穴。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[11]；区域等级 17，SubRank=2；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 12：森之国五

- 区域 ID：`11:12`。
- 区域类型：Main（主线）。
- 区域名称：森之国五。
- 区域命运探寻奖励：殊胜的皇后（61515）、风语者之笛（62203）、奇火石（62904）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[12,13]；区域等级 18，SubRank=2；进入条件 `4065 {"StoryKey":"OldManAlways2","Count":1,"Op":">=","_type":"StoryCountCondition"}`。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 13：石碑遗迹一

- 区域 ID：`11:13`。
- 区域类型：Branch（支线）。
- 区域名称：石碑遗迹一。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[14]；区域等级 18，SubRank=2；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 14：狂花海岸

- 区域 ID：`11:14`。
- 区域类型：Branch（支线）。
- 区域名称：狂花海岸。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[15]；区域等级 20，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 15：森之国六

- 区域 ID：`11:15`。
- 区域类型：Main（主线）。
- 区域名称：森之国六。
- 区域命运探寻奖励：炼金香雾瓶（61804）、泡泡竹筒（62312）、地精的假发（62606）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[16]；区域等级 20，SubRank=3；进入条件 `4066 {"StoryKey":"CureWorldTree","Count":1,"Op":">=","_type":"StoryCountCondition"}`。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 16：世界树

- 区域 ID：`11:16`。
- 区域类型：Branch（支线）。
- 区域名称：世界树。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[17]；区域等级 21，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 17：石窟半岛

- 区域 ID：`11:17`。
- 区域类型：Branch（支线）。
- 区域名称：石窟半岛。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[18]；区域等级 21，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 18：雕鸮营地

- 区域 ID：`11:18`。
- 区域类型：Branch（支线）。
- 区域名称：雕鸮营地。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[19]；区域等级 23，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 19：兔子宝库

- 区域 ID：`11:19`。
- 区域类型：Branch（支线）。
- 区域名称：兔子宝库。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[20]；区域等级 26，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 20：森之国七

- 区域 ID：`11:20`。
- 区域类型：Main（主线）。
- 区域名称：森之国七。
- 区域命运探寻奖励：灰烬之环（61907）、神秘圣甲虫（62005）、轻叶风车（62708）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[21]；区域等级 22，SubRank=3；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":20}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 21：石碑遗迹二

- 区域 ID：`11:21`。
- 区域类型：Branch（支线）。
- 区域名称：石碑遗迹二。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[22]；区域等级 22，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 22：大树回廊

- 区域 ID：`11:22`。
- 区域类型：Branch（支线）。
- 区域名称：大树回廊。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[23]；区域等级 22，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 23：大树营寨

- 区域 ID：`11:23`。
- 区域类型：Branch（支线）。
- 区域名称：大树营寨。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[24]；区域等级 26，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 24：豺狼山谷

- 区域 ID：`11:24`。
- 区域类型：Branch（支线）。
- 区域名称：豺狼山谷。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[25]；区域等级 29，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 25：森之国八

- 区域 ID：`11:25`。
- 区域类型：Main（主线）。
- 区域名称：森之国八。
- 区域命运探寻奖励：无虚发之矢（61713）、水丝蛛帕（62310）、地精的骨甲（62607）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[26]；区域等级 24，SubRank=3；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":20}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 26：气泡湖

- 区域 ID：`11:26`。
- 区域类型：Branch（支线）。
- 区域名称：气泡湖。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[27]；区域等级 26，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 27：森之国九

- 区域 ID：`11:27`。
- 区域类型：Main（主线）。
- 区域名称：森之国九。
- 区域命运探寻奖励：双鱼耳坠（61803）、风行者弹弓（62202）、且听风吟（62706）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[28]；区域等级 26，SubRank=3；进入条件 `1206 {"MapClassId":11,"Region":25,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 限制参数 `{"LimitLevel":22}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 28：湖边营寨

- 区域 ID：`11:28`。
- 区域类型：Branch（支线）。
- 区域名称：湖边营寨。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[29]；区域等级 26，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 29：森之国十

- 区域 ID：`11:29`。
- 区域类型：Main（主线）。
- 区域名称：森之国十。
- 区域命运探寻奖励：黑曜石之钥（61601）、焰舞者之炬（62405）、探险者透镜（62516）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[30]；区域等级 28，SubRank=3；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":24}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 30：石之遗迹二

- 区域 ID：`11:30`。
- 区域类型：Branch（支线）。
- 区域名称：石之遗迹二。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[31]；区域等级 28，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 31：守护者山谷

- 区域 ID：`11:31`。
- 区域类型：Branch（支线）。
- 区域名称：守护者山谷。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[32]；区域等级 30，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 32：森之国十一

- 区域 ID：`11:32`。
- 区域类型：Main（主线）。
- 区域名称：森之国十一。
- 区域命运探寻奖励：裁雷决电之戟（61516）、荆棘王冠（62116）、漂泊之瓶（62811）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[33,34]；区域等级 30，SubRank=3；进入条件 `1207 {"MapClassId":11,"Region":29,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 限制参数 `{"LimitLevel":26}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 33：峡谷营寨

- 区域 ID：`11:33`。
- 区域类型：Branch（支线）。
- 区域名称：峡谷营寨。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[35]；区域等级 29，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 34：潮湿海岸

- 区域 ID：`11:34`。
- 区域类型：Branch（支线）。
- 区域名称：潮湿海岸。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[36]；区域等级 30，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 35：树珀峡谷

- 区域 ID：`11:35`。
- 区域类型：Branch（支线）。
- 区域名称：树珀峡谷。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[37]；区域等级 31，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 36：峡谷深处

- 区域 ID：`11:36`。
- 区域类型：Branch（支线）。
- 区域名称：峡谷深处。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[38]；区域等级 36，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 37：豺狼大本营

- 区域 ID：`11:37`。
- 区域类型：Branch（支线）。
- 区域名称：豺狼大本营。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[39]；区域等级 31，SubRank=3；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 38：森之国十二

- 区域 ID：`11:38`。
- 区域类型：Main（主线）。
- 区域名称：森之国十二。
- 区域命运探寻奖励：时光长笛（61716）、猎人的遗容（62311）、惩戒之果（62705）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[40]；区域等级 30，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 39：石碑遗迹三

- 区域 ID：`11:39`。
- 区域类型：Branch（支线）。
- 区域名称：石碑遗迹三。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[41]；区域等级 30，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 40：飓风高崖

- 区域 ID：`11:40`。
- 区域类型：Branch（支线）。
- 区域名称：飓风高崖。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[42]；区域等级 30，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 41：风息悬崖

- 区域 ID：`11:41`。
- 区域类型：Branch（支线）。
- 区域名称：风息悬崖。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[43]；区域等级 33，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 42：森之国十三

- 区域 ID：`11:42`。
- 区域类型：Main（主线）。
- 区域名称：森之国十三。
- 区域命运探寻奖励：黄昏的茶杯（61802）、荧光蕈帽（62006）、火鸟羽毛笔（62903）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[44]；区域等级 32，SubRank=4；进入条件 `4445 {"StoryKey":"GriffonEndStory","Count":1,"Op":">=","_type":"StoryCountCondition"}`。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 43：暗之林

- 区域 ID：`11:43`。
- 区域类型：Branch（支线）。
- 区域名称：暗之林。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[45]；区域等级 32，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 44：森之国十四

- 区域 ID：`11:44`。
- 区域类型：Main（主线）。
- 区域名称：森之国十四。
- 区域命运探寻奖励：怒火燎原号角（61906）、斥候音哨（62204）、水纹石（62810）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[46,78]；区域等级 34，SubRank=4；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":30}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 45：雕鸮宝库

- 区域 ID：`11:45`。
- 区域类型：Branch（支线）。
- 区域名称：雕鸮宝库。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[47]；区域等级 40，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 46：花海密林

- 区域 ID：`11:46`。
- 区域类型：Branch（支线）。
- 区域名称：花海密林。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[48]；区域等级 35，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 47：密林宝库

- 区域 ID：`11:47`。
- 区域类型：Branch（支线）。
- 区域名称：密林宝库。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[49]；区域等级 36，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 48：心愿花海

- 区域 ID：`11:48`。
- 区域类型：Branch（支线）。
- 区域名称：心愿花海。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[50]；区域等级 37，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 49：风语群落

- 区域 ID：`11:49`。
- 区域类型：Branch（支线）。
- 区域名称：风语群落。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[51]；区域等级 39，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 50：森之国十五

- 区域 ID：`11:50`。
- 区域类型：Main（主线）。
- 区域名称：森之国十五。
- 区域命运探寻奖励：妖焰的舞链（61905）、虹晶蝶翼（62008）、地精的胡须（62608）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[52,53]；区域等级 36，SubRank=4；进入条件 `1208 {"MapClassId":11,"Region":44,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 限制参数 `{"LimitLevel":32}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 51：密林道口

- 区域 ID：`11:51`。
- 区域类型：Branch（支线）。
- 区域名称：密林道口。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[54]；区域等级 41，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 52：森之国十六

- 区域 ID：`11:52`。
- 区域类型：Main（主线）。
- 区域名称：森之国十六。
- 区域命运探寻奖励：恶作剧之骰（61602）、曙光绘卷（62007）、浆泥火印（62901）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[55]；区域等级 38，SubRank=4；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":34}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 53：海角巢穴

- 区域 ID：`11:53`。
- 区域类型：Branch（支线）。
- 区域名称：海角巢穴。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[56]；区域等级 40，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 54：森之国十七

- 区域 ID：`11:54`。
- 区域类型：Main（主线）。
- 区域名称：森之国十七。
- 区域命运探寻奖励：小恶魔石像（61604）、火纹蛇腰带（62406）、地精的长牙（62605）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[57]；区域等级 40，SubRank=4；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":36}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 55：潮湿悬崖

- 区域 ID：`11:55`。
- 区域类型：Branch（支线）。
- 区域名称：潮湿悬崖。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[58]；区域等级 40，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 56：远航之碑

- 区域 ID：`11:56`。
- 区域类型：Main（主线）。
- 区域名称：远航之碑。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[59]；区域等级 40，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 57：石之遗迹三

- 区域 ID：`11:57`。
- 区域类型：Branch（支线）。
- 区域名称：石之遗迹三。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[60]；区域等级 39，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 58：遗迹草原

- 区域 ID：`11:58`。
- 区域类型：Branch（支线）。
- 区域名称：遗迹草原。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[61]；区域等级 40，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 59：遗迹群落

- 区域 ID：`11:59`。
- 区域类型：Branch（支线）。
- 区域名称：遗迹群落。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[62]；区域等级 42，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 60：海边森林

- 区域 ID：`11:60`。
- 区域类型：Branch（支线）。
- 区域名称：海边森林。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[63]；区域等级 41，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 61：石碑遗迹四

- 区域 ID：`11:61`。
- 区域类型：Branch（支线）。
- 区域名称：石碑遗迹四。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[64]；区域等级 42，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 62：海边蛛巢

- 区域 ID：`11:62`。
- 区域类型：Branch（支线）。
- 区域名称：海边蛛巢。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[66]；区域等级 42，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 63：蛛后森林

- 区域 ID：`11:63`。
- 区域类型：Branch（支线）。
- 区域名称：蛛后森林。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[67]；区域等级 44，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 64：蛛后巢穴

- 区域 ID：`11:64`。
- 区域类型：Branch（支线）。
- 区域名称：蛛后巢穴。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[68]；区域等级 42，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 65：光之林

- 区域 ID：`11:65`。
- 区域类型：Branch（支线）。
- 区域名称：光之林。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[65]；区域等级 42，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 66：石碑遗迹五

- 区域 ID：`11:66`。
- 区域类型：Branch（支线）。
- 区域名称：石碑遗迹五。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[69]；区域等级 40，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 67：藤蔓半岛

- 区域 ID：`11:67`。
- 区域类型：Branch（支线）。
- 区域名称：藤蔓半岛。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[70]；区域等级 40，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 68：阻塞密林

- 区域 ID：`11:68`。
- 区域类型：Branch（支线）。
- 区域名称：阻塞密林。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[71]；区域等级 40，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 69：下沉森林

- 区域 ID：`11:69`。
- 区域类型：Branch（支线）。
- 区域名称：下沉森林。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[72]；区域等级 40，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 70：蘑菇林

- 区域 ID：`11:70`。
- 区域类型：Branch（支线）。
- 区域名称：蘑菇林。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[73]；区域等级 70，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 71：隐藏营地

- 区域 ID：`11:71`。
- 区域类型：Branch（支线）。
- 区域名称：隐藏营地。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[74]；区域等级 70，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 72：藏匿点

- 区域 ID：`11:72`。
- 区域类型：Branch（支线）。
- 区域名称：藏匿点。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[75]；区域等级 70，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 73：雨阳岛

- 区域 ID：`11:73`。
- 区域类型：Branch（支线）。
- 区域名称：雨阳岛。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[76]；区域等级 100，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 74：晨曦岛

- 区域 ID：`11:74`。
- 区域类型：Branch（支线）。
- 区域名称：晨曦岛。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[77]；区域等级 100，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 75：藤蔓群落

- 区域 ID：`11:75`。
- 区域类型：Branch（支线）。
- 区域名称：藤蔓群落。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[79]；区域等级 40，SubRank=4；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 76：蘑菇群落

- 区域 ID：`11:76`。
- 区域类型：Branch（支线）。
- 区域名称：蘑菇群落。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[80]；区域等级 70，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

## 主线剧情详情

### Map11Story/SenSenStory


#### AskSenSen

- 剧情 ID：`AskSenSen`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、森森（841102）、小女孩（841103）。
- 剧情解锁的相关功能或玩法：`区域揭雾 {"MoveToTargetPos":{"x":133.0,"y":100.0},"UnlockRadius":-1,"SetOnSkip":0,"IsOnlyClient":0,"IsImmediatelyUnlock":0}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=101；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`EntityPlayableSupporterViewNode`、`GetFixAwardNode`、`PlayPlayableNode`、`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### SenSenHomeStore

- 剧情 ID：`SenSenHomeStore`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、森森（841100）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=106；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### SenSenHomeStore2

- 剧情 ID：`SenSenHomeStore2`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#39 PlayerOnSceneCondition(SceneType=2) → #48 StoryCount{"StoryKey":"SenSenHomeStore","Count":1,"Op":">="} → #38 CanRepaireFurnitureCondition(Furniture=8) → #40 AllNoTipWinClosedCondition() → #41 TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=107；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### FirstMeetSenSen

- 剧情 ID：`FirstMeetSenSen`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、森森（841102）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`EntityPlayableSupporterViewNode`、`SetStoryStateNode`。

#### SenSenThanks

- 剧情 ID：`SenSenThanks`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、森森（841100）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`PlayPlayableNode`、`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`。

#### ForestGuideToNPC

- 剧情 ID：`ForestGuideToNPC`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

### Map11Story/DungeonChallenge


#### WorldTreeMeetNPC

- 剧情 ID：`WorldTreeMeetNPC`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、秦（840800）、黑发少女（840802）、基利安（840900）、森灵男子（840902）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### WorldTreeGuideToNPC

- 剧情 ID：`WorldTreeGuideToNPC`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、秦（840800）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`IsPlayerHasFollowerIdsNode`、`SetStoryStateNode`、`SubgraphRunNode`、`WaitWindowClosedNode`、`WaitWindowOpenedNode`。 子图：`CombatAssistance`；保持原分支、顺序与去重。

#### WorldTreeRegionLeave

- 剧情 ID：`WorldTreeRegionLeave`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="WorldTreeFinish",Status=2))；条件链：#8 MapRegionLeaveCondition(MapClassId=11,RegionId=16,mAllowMetSplashHiding=0) → #13 PlayerOnSceneCondition(SceneType=3) → #15 WaitMapEntityInStateCondition(LoEntityId=1805,Tag="世界树",State=0) → #16 StoryCount{"StoryKey":"WorldTreeMeetNPC","Count":1,"Op":">="} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=-1（-1 为无限）。
- 剧情相关人物：秦（840800）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### WorldTreeBattleEnd

- 剧情 ID：`WorldTreeBattleEnd`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="WorldTreeBattleEnd",Status=2))；条件链：#38 CompositeOr{'ids':[4011]} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CloseAllWindowNode`、`SetStoryStateNode`、`WaitWindowOpenedNode`。

#### WorldTreeFinish

- 剧情 ID：`WorldTreeFinish`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="WorldTreeFinish",Status=2))；条件链：#30 WaitMapEntityInStateCondition(LoEntityId=1805,Tag="世界树",State=1) → #88 PlayerOnMapCondition(MapClassId=11,RegionId=16,mAllowMetSplashHiding=0) → #32 WaitStoryInStateCondition(StoryName="WorldTreeBattleEnd",Status=2) → #53 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、秦（840800）、基利安（840900）、森森（841100）。
- 剧情解锁的相关功能或玩法：`区域揭雾 {"MoveToTargetPos":{"x":49.0,"y":94.0},"UnlockRadius":-1,"SetOnSkip":0,"IsOnlyClient":0,"IsImmediatelyUnlock":0}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`、`RemovePlayerNpcFollowerAllNode`、`SetStoryStateNode`、`SubgraphRunNode`、`WaitAllNoTipWindowClosedNode`。 子图：`CureWorldTree`；保持原分支、顺序与去重。

#### CombatAssistance

- 剧情 ID：`CombatAssistance`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="CombatAssistance",Status=2))；条件链：#43 WaitStoryInStateCondition(StoryName="WorldTreeMeetNPC",Status=2) → #44 PlayerOnMapCondition(MapClassId=11,RegionId=16,mAllowMetSplashHiding=0) → #45 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；允许战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`IsPlayerHasFollowerIdsNode`、`SetStoryStateNode`、`WaitWindowClosedNode`、`WaitWindowOpenedNode`。

#### CureWorldTree

- 剧情 ID：`CureWorldTree`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、秦（840800）、基利安（840900）、森森（841100）。
- 剧情解锁的相关功能或玩法：`区域揭雾 {"MoveToTargetPos":{"x":49.0,"y":94.0},"UnlockRadius":-1,"SetOnSkip":0,"IsOnlyClient":0,"IsImmediatelyUnlock":0}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`。

#### WTBreakOffJilian

- 剧情 ID：`WTBreakOffJilian`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：基利安（840900）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### WTBreakOffQin

- 剧情 ID：`WTBreakOffQin`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：秦（840800）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

### Map11Story/GriffonStory


#### MeetQin2

- 剧情 ID：`MeetQin2`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：旁白（100000）、绯乐（840200）、克萝尔（840702）、秦（840800）。
- 剧情解锁的相关功能或玩法：`区域揭雾 {"MoveToTargetPos":{"x":48.0,"y":50.0},"UnlockRadius":-1,"SetOnSkip":0,"IsOnlyClient":0,"IsImmediatelyUnlock":0}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`。

#### MeetBlackCat

- 剧情 ID：`MeetBlackCat`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：克萝尔（840702）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### MeetJiLian2

- 剧情 ID：`MeetJiLian2`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、基利安（840900）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`。

#### GriffonGuideBrother

- 剧情 ID：`GriffonGuideBrother`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### GriffonTogether

- 剧情 ID：`GriffonTogether`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、赫密斯（840600）、秦（840800）、基利安（840900）、森森（841100）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`。

#### PreWarTalkQin

- 剧情 ID：`PreWarTalkQin`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：秦（840800）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`SubgraphRunNode`。 子图：`GriffonTeamUp`；保持原分支、顺序与去重。

#### PreWarTalkSenSen

- 剧情 ID：`PreWarTalkSenSen`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：森森（841100）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`SubgraphRunNode`。 子图：`GriffonTeamUp`；保持原分支、顺序与去重。

#### PreWarTalkJiLian

- 剧情 ID：`PreWarTalkJiLian`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：基利安（840900）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`SubgraphRunNode`。 子图：`GriffonTeamUp`；保持原分支、顺序与去重。

#### PreWarTalkHemisi

- 剧情 ID：`PreWarTalkHemisi`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：赫密斯（840600）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`SubgraphRunNode`。 子图：`GriffonTeamUp`；保持原分支、顺序与去重。

#### CallGriffon

- 剧情 ID：`CallGriffon`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`、`SubgraphRunNode`。

#### GriffonRegionLeave

- 剧情 ID：`GriffonRegionLeave`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="GriffonFinish",Status=2))；条件链：#8 MapRegionLeaveCondition(MapClassId=11,RegionId=40,mAllowMetSplashHiding=0) → #13 PlayerOnSceneCondition(SceneType=3) → #15 WaitMapEntityInStateCondition(LoEntityId=4313,Tag="狮鹫_私区",State=1) → #16 StoryCount{"StoryKey":"GriffonTogether","Count":1,"Op":">="} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=-1（-1 为无限）。
- 剧情相关人物：秦（840800）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### GriffonFinish

- 剧情 ID：`GriffonFinish`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="GriffonFinish",Status=2))；条件链：#87 MapLogicEntityEndByTag{Tag: "狮鹫_私区"} → #11 PlayerOnSceneCondition(SceneType=3) → #53 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`RemovePlayerNpcFollowerAllNode`。

#### GriffonTeamUp

- 剧情 ID：`GriffonTeamUp`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`。

#### GriffonPlaying

- 剧情 ID：`GriffonPlaying`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`IsPlayerHasFollowerIdsNode`、`SubgraphRunNode`。 子图：`GriffonTeamUp`；保持原分支、顺序与去重。

#### GriffonEndStory

- 剧情 ID：`GriffonEndStory`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="GriffonEndStory",Status=2))；条件链：#87 MapLogicEntityEndByTag{Tag: "金宝箱_森国圣兽"} → #109 PlayerOnMapCondition(MapClassId=11,RegionId=40,mAllowMetSplashHiding=0) → #53 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、神秘商人（841600）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

### Map11Story/CloseCrack


#### BeforeCrack

- 剧情 ID：`BeforeCrack`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、村长（840402）、赫密斯（840600）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`GetFixAwardNode`、`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`。

#### AfterCrack

- 剧情 ID：`AfterCrack`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、村长（840402）、赫密斯（840600）。
- 剧情解锁的相关功能或玩法：`区域揭雾 {"MoveToTargetPos":{"x":54.0,"y":160.0},"UnlockRadius":-1,"SetOnSkip":1,"IsOnlyClient":0,"IsImmediatelyUnlock":0}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`PlayPlayableNode`、`WaitAllNoTipWindowClosedNode`。

#### CrackForbid

- 剧情 ID：`CrackForbid`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### CrackChatHemisi

- 剧情 ID：`CrackChatHemisi`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：赫密斯（840600）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### CrackChatOldMan

- 剧情 ID：`CrackChatOldMan`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：村长（840402）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

### Map11Story/SteleStory


#### SteleGuideToOldMan

- 剧情 ID：`SteleGuideToOldMan`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### FinalTalkOldMan

- 剧情 ID：`FinalTalkOldMan`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、村长（840402）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`、`SetStoryStateNode`。

#### ByebyeCat

- 剧情 ID：`ByebyeCat`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：旁白（100000）、克萝尔（840702）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### ByebyeHemisi

- 剧情 ID：`ByebyeHemisi`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：赫密斯（840600）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### ByebyeJilian

- 剧情 ID：`ByebyeJilian`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：基利安（840900）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### ByebyeQin

- 剧情 ID：`ByebyeQin`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：秦（840800）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### ByebyeSenSen

- 剧情 ID：`ByebyeSenSen`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、森森（841100）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### FangjianbeiActive_map11

- 剧情 ID：`FangjianbeiActive_map11`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#28 PlayerOnMapCondition(MapClassId=11,RegionId=56,mAllowMetSplashHiding=0) → #27 PlayerOnSceneCondition(SceneType=3) → #29 WaitMapEntityInStateCondition(LoEntityId=-1,Tag="方尖碑_森国",State=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=-1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SubgraphRunNode`。

### Map11Story/BasicGuide


#### FindGoddessTip

- 剧情 ID：`FindGoddessTip`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="FindGoddessTip",Status=2))；条件链：#7 PlayerOnMapCondition(MapClassId=11,RegionId=-1,mAllowMetSplashHiding=0) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=100；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### FirstActivatedGoddess

- 剧情 ID：`FirstActivatedGoddess`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="FirstActivatedGoddess",Status=2))；条件链：#10 PlayerOnSceneCondition(SceneType=3) → #7 ActiveGoddessCondition(MapClassId=11,RegionId=0) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=102；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### SweepGameGuide1

- 剧情 ID：`SweepGameGuide1`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="SweepGameGuide1",Status=2))；条件链：#9 PlayerOnSceneCondition(SceneType=3) → #10 MapLogicEntityEndByTag{Tag: "铁矿洞_森国二"} → #11 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=103；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### SweepGameGuide2

- 剧情 ID：`SweepGameGuide2`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="SweepGameGuide2",Status=2))；条件链：#9 PlayerOnSceneCondition(SceneType=2) → #10 StoryCount{"StoryKey":"SweepGameGuide1","Count":1,"Op":">="} → #20 AllNoTipWinClosedCondition() → #21 PublicBottomBarActiveCondition() → #23 TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=104；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`GetFixAwardNode`、`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### Lv20Upgrade1

- 剧情 ID：`Lv20Upgrade1`。
- 剧情触发条件：直接入口 #1：QueryPlayerCondition(Type="SubRank",Param="{'SubRank':'BlackIron1','Op':'='}",IsMet=0)<br>等待入口 #2：允许；条件链：#5 PlayerOnSceneCondition(SceneType=2) → #6 SubRank{'SubRank':'Blackiron1','Op':'='} → #7 Level{'Level':20,'Op':'>='} → #8 AllNoTipWinClosedCondition() → #9 TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1) → #25 WaitMapTargetRegionActive(MapClassId=11,RegionId=8；Input=TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1)) → #27 WaitMapTargetRegionActive(MapClassId=11,RegionId=5；Input=WaitMapTargetRegionActive(MapClassId=11,RegionId=8；Input=TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1))) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=112；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### Lv20Upgrade2

- 剧情 ID：`Lv20Upgrade2`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#5 PlayerOnSceneCondition(SceneType=3) → #6 SubRank{'SubRank':'Blackiron1','Op':'='} → #7 Level{'Level':20,'Op':'>='} → #33 StoryCount{"StoryKey":"Lv20Upgrade1","Count":1,"Op":">="} → #8 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=113；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### Lv20Upgrade3

- 剧情 ID：`Lv20Upgrade3`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#5 PlayerOnSceneCondition(SceneType=3) → #6 SubRank{'SubRank':'Blackiron1','Op':'='} → #7 Level{'Level':20,'Op':'>='} → #35 CanBreakThroughRankCondition(SubRank=3) → #8 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=114；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### Lv20Upgrade4

- 剧情 ID：`Lv20Upgrade4`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#5 PlayerOnSceneCondition(SceneType=2) → #6 SubRank{'SubRank':'Blackiron1','Op':'='} → #7 Level{'Level':20,'Op':'>='} → #35 CanBreakThroughRankCondition(SubRank=3) → #36 StoryCount{"StoryKey":"Lv20Upgrade3","Count":1,"Op":">="} → #8 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=115；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### RepaireDesk

- 剧情 ID：`RepaireDesk`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#9 PlayerOnSceneCondition(SceneType=2) → #21 HasItemType{'ItemType':'Treasure','Count':1} → #22 非 HasItem{'ClassId':4001,'Count':1} → #5 CanRepaireFurnitureCondition(Furniture=1) → #13 AllNoTipWinClosedCondition() → #14 TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=116；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### UnlockCommunication

- 剧情 ID：`UnlockCommunication`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=117；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### AutoPushTower

- 剧情 ID：`AutoPushTower`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="AutoPushTower",Status=2))；条件链：#29 WaitWindowOpenCondition(WindowPrefab={"mWindowPath":"Fight/GameEndPanelDemonBattlefield","mPrefabGUID":"59f46c8fe2ee0664495ce84594024730"}) → #6 CompositeOr{'ids':[413,423,433,443]} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=118；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`、`WaitWindowOpenConditionNode`、`WaitWindowOpenedNode`。

#### HolyMonsterChallengeGuide

- 剧情 ID：`HolyMonsterChallengeGuide`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="HolyMonsterChallengeGuide",Status=2))；条件链：#9 PlayerOnSceneCondition(SceneType=2) → #10 StoryCount{"StoryKey":"GriffonFinish","Count":1,"Op":">="} → #20 AllNoTipWinClosedCondition() → #32 FunctionLimitCondition(Type=1,Arg0=0,Arg1=0,IsLimit=0) → #23 TabItemActiveCondition(StoryNodeKey="PublicBottomBar.HomeTabItem",IsOn=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

### Map11Story/Map11Chat


#### OldManAlways2

- 剧情 ID：`OldManAlways2`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、村长（840402）、莓莓（841701）。
- 剧情解锁的相关功能或玩法：`区域揭雾 {"MoveToTargetPos":{"x":127.0,"y":119.0},"UnlockRadius":-1,"SetOnSkip":0,"IsOnlyClient":0,"IsImmediatelyUnlock":0}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=105；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CloseWindowNode`、`GetFixAwardNode`、`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

#### FirstMeetBlackCat

- 剧情 ID：`FirstMeetBlackCat`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、黑猫（840701）、克萝尔（840702）。
- 剧情解锁的相关功能或玩法：JumpChangeAppearance[0,0] 条件 `{"StoryKey":"FirstMeetBlackCat","Count":1,"Op":">=","_type":"StoryCountCondition"}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`GetFixAwardNode`、`OpenWindowNode`、`SetStoryStateNode`、`WaitAllNoTipWindowClosedNode`、`WaitWindowOpenedNode`。

### Map11Story


#### LinShiJuQing

- 剧情 ID：`LinShiJuQing`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

既有小地图地面与区域预制体按[当前完整输入来源](../../assets/reference/official-map/current-identical-minimap-region-prefabs-source-manifest.json)保留相同内容及原有资源身份，处理约定见[官方来源](../../assets/reference/SOURCES.md)。
