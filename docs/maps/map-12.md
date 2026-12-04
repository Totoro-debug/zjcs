# 12 山之国

[地图索引](README.md) · [总索引](../README.md)

状态：未完成

共用地图迁移及活动保存规则见[世界地图](world-map.md)，开放范围见[离线政策](../common/offline-access.md)。

既有对话立绘与表情沿当前官方组件中的精灵代理更新，图片与立绘布局配套维护，见[当前立绘来源](../../assets/reference/official-map/current-map11-map12-dialogue-portraits-source-manifest.json)。

既有对白与背景音乐的版本及来源绑定见[当前音频清单](../../assets/reference/official-map/current-existing-map-audio-source-manifest.json)，共用处理约定见[官方来源](../../assets/reference/SOURCES.md)。

既有弹窗与组队音效的当前媒体选择与增益另见[界面音效来源](../../assets/reference/current-standalone-ui-audio-source-manifest.json)，保留原有 WAV、GUID 与导入设置。

地形分块、瓦片及关联精灵、纹理使用 `911_156995` 对应 APK 和资源，来源见[地形资源清单](../../assets/reference/official-map/map12-native-terrain-source-manifest.json)。

部分既有场景、环境与区域标签纹理按相同来源直接替换，保留原有序列化布局、GUID 与加载路径；具体范围见[纹理补充绑定](../../assets/reference/current-editor-texture-assets-source-manifest.json)的本地图输出，不代表整张地图的其余原生资源已全部替换。

既有地面、实体与界面 PNG 精灵按官方对象身份接入当前来源，保留图片尺寸、颜色通道和导入设置；范围见[PNG 精灵绑定](../../assets/reference/current-png-sprites-source-manifest.json)的本地图输出。

既有界面图片的补充来源见[界面 PNG 绑定](../../assets/reference/current-ui-png-images-source-manifest.json)，源目录和运行目录中的图片哈希、边框按[配套配置绑定](../../assets/reference/current-png-bindings-source-manifest.json)同步。

既有怪物头像按[当前头像来源](../../assets/reference/official-map/current-map12-monster-portraits-source-manifest.json)沿官方 IconId 与原生对象编号绑定，保留相同像素的 PNG、元数据及已有目录引用；不扩展头像选择范围。

既有共用 NPC 骨骼、图集文本和本地数据包采用[当前 NPC 数据来源](../../assets/reference/official-map/current-shared-npc-skeleton-data-source-manifest.json)，保留原数据包格式、GUID 和加载路径。分段动画按当前字符串表解码，仅转换已有选择范围；渲染器与预制体绑定继续保留各自来源身份。

既有邀请界面动画、控制器和覆盖控制器按[当前动画来源](../../assets/reference/official-map/current-map12-invite-animation-source-manifest.json)同步；保留原序列化格式、GUID、路径及依赖绑定，仅替换内容变化的已有片段。

既有组队面板的动画和按钮控制器另见[当前面板动画来源](../../assets/reference/official-map/current-map12-team-panel-animation-source-manifest.json)，复用当前已转换片段并保持面板原有绑定；其余面板素材分别维护来源。

既有组队面板、目标选择和邀请设置文本按[当前文本来源](../../assets/reference/current-map12-team-texts-source-manifest.json)更新，保持原有键、格式参数和目录结构；原生模板中的格式占位符沿用其当前文本组件配置。

既有环境预制体按[当前环境来源](../../assets/reference/official-map/current-map12-environment-prefabs-source-manifest.json)绑定完整原生层级、组件数据和实际使用的外部对象引用；内容和格式相同的资源保留原文件、GUID 与本地编号，不导入未用预制体。材质移包的既有引用另见[补充绑定](../../assets/reference/official-map/current-map12-relocated-environment-prefabs-source-manifest.json)，保持 prefab 的实际 GUID 并复用已安装当前材质；其他外部素材沿各自来源处理。

既有静态模型几何按[当前几何来源](../../assets/reference/official-map/current-map12-static-model-geometry-source-manifest.json)更新实际激活层级中的精灵、网格、变换及排序数据，保持原数据包字段、坐标约定和已有图片绑定。源目录与运行目录的几何计数、文件身份和必要图片引用配套同步；状态切换、Spine 帧数据及其他实体字段分别维护来源。

既有模型中使用完整纹理的网格几何另见[当前网格几何来源](../../assets/reference/official-map/current-map12-remaining-static-geometry-source-manifest.json)，按原生渲染器实际引用复用已安装当前 PNG，保留数据包格式、图片选择与坐标约定，不附带转换未使用图片。

既有状态模型几何见[当前状态几何来源](../../assets/reference/official-map/current-map12-state-model-geometry-source-manifest.json)。状态对象取自当前原生组件的托管引用，按官方配置顺序保留首个匹配状态的选择、非选中对象关闭和选中对象开启行为；仅更新已有模型及状态的数据包和配套目录，保持原格式与坐标约定，Spine 动画继续单独处理。

既有升降梯建筑预览的骨骼、图集文本、像素包及生成纹理，按[当前预览载荷来源](../../assets/reference/official-map/current-map12-preview-payloads-source-manifest.json)绑定完整官方资源包；内容相同的文件保留原字节、格式与 GUID。预览弹窗组件、材质和几何分别维护来源。

## 自定义实现

- 私图战斗建筑等级取地区等级加放置偏移，未显式阶位继承地区；怪物沿原公式及阵型偏移计算。固定宝箱相对等级及阶位同样沿地区配置。
- 技能沿原候选优先级，由范围内首个目标决定方向，再保留同向目标，不声称取得完整服务器 AI。
- 推箱成功后角色跟进箱子原格；箱子占满目标格后保持解锁，不自动领奖。华容道重置恢复原箱障并将角色移至终端旁合法格。
- 私有剧情副本独立进度，不发公开副本奖励、不改公共挑战或购买次数。
- 机神山秘境详情和难度标签使用当前官方文本、标签路径与锁定状态。见[秘境窗口绑定来源](../../assets/reference/dungeon-ui/current-private-dialog-language-source-manifest.json)。
- 用户确认缺少助战头像时保留姓名并用文字显示，不制作替代头像。

## 区域详情

字段、完成口径及来源见[主线分章详情](mainline.md#字段口径)；本章单机差异见本页约定及[地图公共规则](world-map.md)。

### 区域 0：山之国一

- 区域 ID：`12:0`。
- 区域类型：Main（主线）。
- 区域名称：山之国一。
- 区域命运探寻奖励：乱舞水鸟护符（61806）、开山破壁镐（62401）、水晶之旋螺（62803）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[0]；区域等级 40，SubRank=5；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":36}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 1：大竞技场

- 区域 ID：`12:1`。
- 区域类型：Branch（支线）。
- 区域名称：大竞技场。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[1]；区域等级 40，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 2：通海门

- 区域 ID：`12:2`。
- 区域类型：Branch（支线）。
- 区域名称：通海门。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[2]；区域等级 47，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 3：山之国二

- 区域 ID：`12:3`。
- 区域类型：Main（主线）。
- 区域名称：山之国二。
- 区域命运探寻奖励：光明的谕示（61504）、唤醒之锤（62212）、机骸魔钻（62610）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[3]；区域等级 42，SubRank=5；进入条件 `1211 {"MapClassId":12,"Region":1,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 限制参数 `{"LimitLevel":38}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 4：机神山

- 区域 ID：`12:4`。
- 区域类型：Branch（支线）。
- 区域名称：机神山。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[4]；区域等级 43，SubRank=5；进入条件 `1212 {"MapClassId":12,"Region":3,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 5：山之国三

- 区域 ID：`12:5`。
- 区域类型：Main（主线）。
- 区域名称：山之国三。
- 区域命运探寻奖励：裂火崩星之螯（61913）、裂风炮弹（62209）、古兽化石（62907）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[5]；区域等级 44，SubRank=5；进入条件 `1213 {"MapClassId":12,"Region":4,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 限制参数 `{"LimitLevel":40}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 6：日照旷野

- 区域 ID：`12:6`。
- 区域类型：Branch（支线）。
- 区域名称：日照旷野。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[6]；区域等级 49，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 7：炽热悬崖

- 区域 ID：`12:7`。
- 区域类型：Branch（支线）。
- 区域名称：炽热悬崖。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[7]；区域等级 46，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 8：仙人掌悬崖

- 区域 ID：`12:8`。
- 区域类型：Branch（支线）。
- 区域名称：仙人掌悬崖。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[8]；区域等级 48，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 9：山之国四

- 区域 ID：`12:9`。
- 区域类型：Main（主线）。
- 区域名称：山之国四。
- 区域命运探寻奖励：秘之莱因瓶（61807）、蚌壳居（62307）、静默之弹（62906）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[9]；区域等级 46，SubRank=5；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":42}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 10：石林聚落

- 区域 ID：`12:10`。
- 区域类型：Branch（支线）。
- 区域名称：石林聚落。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[10]；区域等级 46，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 11：悬崖营寨

- 区域 ID：`12:11`。
- 区域类型：Branch（支线）。
- 区域名称：悬崖营寨。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[11]；区域等级 46，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 12：山之国五

- 区域 ID：`12:12`。
- 区域类型：Main（主线）。
- 区域名称：山之国五。
- 区域命运探寻奖励：解除限制之冠（61501）、炽热之锯（62404）、魔能车轮（62611）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[12]；区域等级 48，SubRank=5；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":44}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 13：方箱遗迹一

- 区域 ID：`12:13`。
- 区域类型：Branch（支线）。
- 区域名称：方箱遗迹一。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[13]；区域等级 51，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 14：山谷聚落

- 区域 ID：`12:14`。
- 区域类型：Branch（支线）。
- 区域名称：山谷聚落。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[14]；区域等级 50，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 15：飞沙谷

- 区域 ID：`12:15`。
- 区域类型：Branch（支线）。
- 区域名称：飞沙谷。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[15]；区域等级 49，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 16：飞沙群落

- 区域 ID：`12:16`。
- 区域类型：Branch（支线）。
- 区域名称：飞沙群落。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[16]；区域等级 50，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 17：堡垒镇

- 区域 ID：`12:17`。
- 区域类型：Main（主线）。
- 区域名称：堡垒镇。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[17]；区域等级 48，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 18：山之国六

- 区域 ID：`12:18`。
- 区域类型：Main（主线）。
- 区域名称：山之国六。
- 区域命运探寻奖励：万魔殿金砖（61605）、掘金探测器（62013）、绿洲通行证（62804）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[18,19]；区域等级 50，SubRank=5；进入条件 `4108 {"StoryKey":"FirstMeetNina","Count":1,"Op":">=","_type":"StoryCountCondition"}`。 限制参数 `{"LimitLevel":46}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 19：悬崖秘藏

- 区域 ID：`12:19`。
- 区域类型：Branch（支线）。
- 区域名称：悬崖秘藏。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[20]；区域等级 60，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 20：巨像废墟

- 区域 ID：`12:20`。
- 区域类型：Branch（支线）。
- 区域名称：巨像废墟。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[21]；区域等级 51，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 21：热情果林

- 区域 ID：`12:21`。
- 区域类型：Branch（支线）。
- 区域名称：热情果林。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[22]；区域等级 50，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 22：果林聚落

- 区域 ID：`12:22`。
- 区域类型：Branch（支线）。
- 区域名称：果林聚落。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[23]；区域等级 53，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 23：乱石荒野

- 区域 ID：`12:23`。
- 区域类型：Branch（支线）。
- 区域名称：乱石荒野。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[24]；区域等级 53，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 24：乱石峡谷

- 区域 ID：`12:24`。
- 区域类型：Branch（支线）。
- 区域名称：乱石峡谷。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[25]；区域等级 55，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 25：遗迹石谷

- 区域 ID：`12:25`。
- 区域类型：Branch（支线）。
- 区域名称：遗迹石谷。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[26]；区域等级 57，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 26：石之遗迹一

- 区域 ID：`12:26`。
- 区域类型：Branch（支线）。
- 区域名称：石之遗迹一。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[27]；区域等级 57，SubRank=5；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 27：山之国七

- 区域 ID：`12:27`。
- 区域类型：Main（主线）。
- 区域名称：山之国七。
- 区域命运探寻奖励：甲壳喷火器（61915）、魔力玩偶（62103）、大金牛项链（62506）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[28]；区域等级 50，SubRank=6；进入条件 `1218 {"MapClassId":12,"Region":18,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 28：高脚哨点

- 区域 ID：`12:28`。
- 区域类型：Branch（支线）。
- 区域名称：高脚哨点。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[29]；区域等级 50，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 29：山之国八

- 区域 ID：`12:29`。
- 区域类型：Main（主线）。
- 区域名称：山之国八。
- 区域命运探寻奖励：白金星纹手套（61503）、睿智水母盔（62308）、狂暴风叶（62701）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[30,31]；区域等级 52，SubRank=6；进入条件 `1219 {"MapClassId":12,"Region":27,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 限制参数 `{"LimitLevel":48}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 30：秘藏守卫

- 区域 ID：`12:30`。
- 区域类型：Branch（支线）。
- 区域名称：秘藏守卫。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[32]；区域等级 52，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 31：险地秘藏

- 区域 ID：`12:31`。
- 区域类型：Branch（支线）。
- 区域名称：险地秘藏。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[33]；区域等级 60，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 32：魔能邃渊

- 区域 ID：`12:32`。
- 区域类型：Branch（支线）。
- 区域名称：魔能邃渊。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[34]；区域等级 50，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 33：山之国九

- 区域 ID：`12:33`。
- 区域类型：Main（主线）。
- 区域名称：山之国九。
- 区域命运探寻奖励：地心岩颜石板（61914）、机关迅箭（62210）、秘银水壶（62801）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[35,102]；区域等级 54，SubRank=6；进入条件 `4110 {"StoryKey":"MountLiftAfterBattle","Status":2,"_type":"StoryStatusCondition"}`。 限制参数 `{"LimitLevel":50}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 34：流光河

- 区域 ID：`12:34`。
- 区域类型：Branch（支线）。
- 区域名称：流光河。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[36]；区域等级 54，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 35：取水区

- 区域 ID：`12:35`。
- 区域类型：Branch（支线）。
- 区域名称：取水区。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[37]；区域等级 57，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 36：豺狼岭

- 区域 ID：`12:36`。
- 区域类型：Branch（支线）。
- 区域名称：豺狼岭。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[38]；区域等级 54，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 37：山之国十

- 区域 ID：`12:37`。
- 区域类型：Main（主线）。
- 区域名称：山之国十。
- 区域命运探寻奖励：热浪推进器（61708）、械构积木（62102）、辉光魔球（62508）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[39,103]；区域等级 56，SubRank=6；进入条件 `1221 {"MapClassId":12,"Region":33,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 限制参数 `{"LimitLevel":52}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 38：小憩聚落

- 区域 ID：`12:38`。
- 区域类型：Branch（支线）。
- 区域名称：小憩聚落。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[40]；区域等级 59，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 39：山之国十一

- 区域 ID：`12:39`。
- 区域类型：Main（主线）。
- 区域名称：山之国十一。
- 区域命运探寻奖励：制冷魔匣（61808）、雷光大锤（62015）、辉石探照灯（62505）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[41]；区域等级 58，SubRank=6；进入条件 `1222 {"MapClassId":12,"Region":37,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 限制参数 `{"LimitLevel":54}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 40：峡谷守卫

- 区域 ID：`12:40`。
- 区域类型：Branch（支线）。
- 区域名称：峡谷守卫。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[42]；区域等级 60，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 41：石之遗迹二

- 区域 ID：`12:41`。
- 区域类型：Branch（支线）。
- 区域名称：石之遗迹二。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[43]；区域等级 68，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 42：山之国十二

- 区域 ID：`12:42`。
- 区域类型：Main（主线）。
- 区域名称：山之国十二。
- 区域命运探寻奖励：蔽日之镜（61608）、沙龙鱼之鳞（62305）、石像的断臂（62612）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[44]；区域等级 60，SubRank=6；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":56}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 43：方箱遗迹二

- 区域 ID：`12:43`。
- 区域类型：Branch（支线）。
- 区域名称：方箱遗迹二。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[45]；区域等级 60，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 44：深谷秘藏

- 区域 ID：`12:44`。
- 区域类型：Branch（支线）。
- 区域名称：深谷秘藏。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[46]；区域等级 65，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 45：栗子山脉

- 区域 ID：`12:45`。
- 区域类型：Branch（支线）。
- 区域名称：栗子山脉。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[47]；区域等级 57，SubRank=6；进入条件 `1219 {"MapClassId":12,"Region":27,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 46：栗子悬崖

- 区域 ID：`12:46`。
- 区域类型：Branch（支线）。
- 区域名称：栗子悬崖。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[48]；区域等级 59，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 47：方箱山丘

- 区域 ID：`12:47`。
- 区域类型：Branch（支线）。
- 区域名称：方箱山丘。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[49]；区域等级 58，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 48：山丘守卫

- 区域 ID：`12:48`。
- 区域类型：Branch（支线）。
- 区域名称：山丘守卫。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[50]；区域等级 62，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 49：方箱遗迹三

- 区域 ID：`12:49`。
- 区域类型：Branch（支线）。
- 区域名称：方箱遗迹三。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[51]；区域等级 62，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 50：魔能峡谷

- 区域 ID：`12:50`。
- 区域类型：Branch（支线）。
- 区域名称：魔能峡谷。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[52]；区域等级 63，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 51：废弃矿场

- 区域 ID：`12:51`。
- 区域类型：Branch（支线）。
- 区域名称：废弃矿场。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[53]；区域等级 66，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 52：煤球矿脉

- 区域 ID：`12:52`。
- 区域类型：Branch（支线）。
- 区域名称：煤球矿脉。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[54]；区域等级 75，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 53：巨兽矿坑

- 区域 ID：`12:53`。
- 区域类型：Branch（支线）。
- 区域名称：巨兽矿坑。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[55]；区域等级 63，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 54：暴风崖

- 区域 ID：`12:54`。
- 区域类型：Branch（支线）。
- 区域名称：暴风崖。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[56]；区域等级 67，SubRank=6；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 55：山之国十三

- 区域 ID：`12:55`。
- 区域类型：Main（主线）。
- 区域名称：山之国十三。
- 区域命运探寻奖励：博识者宝袋（61502）、魔剑士锁链（62104）、风魔雕刻刀（62703）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[57]；区域等级 60，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 56：守备山谷

- 区域 ID：`12:56`。
- 区域类型：Branch（支线）。
- 区域名称：守备山谷。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[58]；区域等级 62，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 57：山之国十四

- 区域 ID：`12:57`。
- 区域类型：Main（主线）。
- 区域名称：山之国十四。
- 区域命运探寻奖励：命运的大旗（61705）、光雾弹（62016）、炽热火山（62905）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[59]；区域等级 62，SubRank=7；进入条件 `1223 {"MapClassId":12,"Region":55,"Progress":10000,"_type":"WorldMapProgressCondition"}`。 限制参数 `{"LimitLevel":58}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 58：火山哨点

- 区域 ID：`12:58`。
- 区域类型：Branch（支线）。
- 区域名称：火山哨点。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[60]；区域等级 63，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 59：山之国十五

- 区域 ID：`12:59`。
- 区域类型：Main（主线）。
- 区域名称：山之国十五。
- 区域命运探寻奖励：倒影机（61805）、火核环绕之轮（62403）、星荧羽笔（62507）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[61]；区域等级 64，SubRank=7；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":60}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 60：方箱遗迹四

- 区域 ID：`12:60`。
- 区域类型：Branch（支线）。
- 区域名称：方箱遗迹四。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[62]；区域等级 64，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 61：熔融山脉

- 区域 ID：`12:61`。
- 区域类型：Branch（支线）。
- 区域名称：熔融山脉。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[63]；区域等级 60，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 62：熔融据点

- 区域 ID：`12:62`。
- 区域类型：Branch（支线）。
- 区域名称：熔融据点。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[64]；区域等级 66，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 63：荒漠绿洲

- 区域 ID：`12:63`。
- 区域类型：Branch（支线）。
- 区域名称：荒漠绿洲。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[65]；区域等级 61，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 64：绿洲王座

- 区域 ID：`12:64`。
- 区域类型：Branch（支线）。
- 区域名称：绿洲王座。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[66]；区域等级 74，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 65：崖下石滩

- 区域 ID：`12:65`。
- 区域类型：Branch（支线）。
- 区域名称：崖下石滩。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[67]；区域等级 70，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 66：崖下遗迹

- 区域 ID：`12:66`。
- 区域类型：Branch（支线）。
- 区域名称：崖下遗迹。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[68]；区域等级 65，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 67：遗迹群落

- 区域 ID：`12:67`。
- 区域类型：Branch（支线）。
- 区域名称：遗迹群落。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[69]；区域等级 71，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 68：藤蔓角落

- 区域 ID：`12:68`。
- 区域类型：Branch（支线）。
- 区域名称：藤蔓角落。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[70]；区域等级 74，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 69：山之国十六

- 区域 ID：`12:69`。
- 区域类型：Main（主线）。
- 区域名称：山之国十六。
- 区域命运探寻奖励：虚幻时漏（61606）、巨蜂刺（62211）、旅者时器（62702）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[71,72]；区域等级 66，SubRank=7；进入条件 `4113 {"StoryKey":"PhoenixFinish","Count":1,"Op":">=","_type":"StoryCountCondition"}`。 限制参数 `{"LimitLevel":62}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 70：黑耀守卫

- 区域 ID：`12:70`。
- 区域类型：Branch（支线）。
- 区域名称：黑耀守卫。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[73]；区域等级 74，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 71：熔火秘藏

- 区域 ID：`12:71`。
- 区域类型：Branch（支线）。
- 区域名称：熔火秘藏。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[74]；区域等级 70，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 72：山之国十七

- 区域 ID：`12:72`。
- 区域类型：Main（主线）。
- 区域名称：山之国十七。
- 区域命运探寻奖励：风暴雨燕之勋（61706）、沙海船模（62306）、崩坏的齿轮（62908）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[75,104]；区域等级 68，SubRank=7；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":64}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 73：避难营地

- 区域 ID：`12:73`。
- 区域类型：Branch（支线）。
- 区域名称：避难营地。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[76]；区域等级 72，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 74：山之国十八

- 区域 ID：`12:74`。
- 区域类型：Main（主线）。
- 区域名称：山之国十八。
- 区域命运探寻奖励：衔尾蛇护符（61916）、放逐者枷锁（62101）、古老温泉蟹壳（62802）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[77]；区域等级 70，SubRank=7；无额外 AccessibleConditionId。 限制参数 `{"LimitLevel":66}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 75：石之遗迹四

- 区域 ID：`12:75`。
- 区域类型：Branch（支线）。
- 区域名称：石之遗迹四。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[78]；区域等级 70，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 76：暗影峡

- 区域 ID：`12:76`。
- 区域类型：Branch（支线）。
- 区域名称：暗影峡。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[79]；区域等级 72，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 77：远航之碑

- 区域 ID：`12:77`。
- 区域类型：Main（主线）。
- 区域名称：远航之碑。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[80]；区域等级 70，SubRank=8；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 78：裂谷河岸

- 区域 ID：`12:78`。
- 区域类型：Branch（支线）。
- 区域名称：裂谷河岸。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[81]；区域等级 67，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 79：太阳高地

- 区域 ID：`12:79`。
- 区域类型：Branch（支线）。
- 区域名称：太阳高地。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[82]；区域等级 78，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 80：天火悬崖

- 区域 ID：`12:80`。
- 区域类型：Branch（支线）。
- 区域名称：天火悬崖。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[83]；区域等级 85，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 81：方箱高地

- 区域 ID：`12:81`。
- 区域类型：Branch（支线）。
- 区域名称：方箱高地。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[84]；区域等级 76，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 82：落日荒原

- 区域 ID：`12:82`。
- 区域类型：Branch（支线）。
- 区域名称：落日荒原。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[85]；区域等级 75，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 83：方箱遗迹五

- 区域 ID：`12:83`。
- 区域类型：Branch（支线）。
- 区域名称：方箱遗迹五。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[86]；区域等级 75，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 84：邪日祭坛

- 区域 ID：`12:84`。
- 区域类型：Branch（支线）。
- 区域名称：邪日祭坛。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[87]；区域等级 81，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 85：藤蔓荒原

- 区域 ID：`12:85`。
- 区域类型：Branch（支线）。
- 区域名称：藤蔓荒原。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[88]；区域等级 77，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 86：巨石半岛

- 区域 ID：`12:86`。
- 区域类型：Branch（支线）。
- 区域名称：巨石半岛。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[89]；区域等级 70，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 87：巨石平原

- 区域 ID：`12:87`。
- 区域类型：Branch（支线）。
- 区域名称：巨石平原。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[90]；区域等级 69，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 88：火山裂谷

- 区域 ID：`12:88`。
- 区域类型：Branch（支线）。
- 区域名称：火山裂谷。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[91]；区域等级 71，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 89：荒原隐谷

- 区域 ID：`12:89`。
- 区域类型：Branch（支线）。
- 区域名称：荒原隐谷。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[92]；区域等级 70，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 90：若云岛

- 区域 ID：`12:90`。
- 区域类型：Branch（支线）。
- 区域名称：若云岛。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[94]；区域等级 100，SubRank=10；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 91：海之崖

- 区域 ID：`12:91`。
- 区域类型：Branch（支线）。
- 区域名称：海之崖。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[95]；区域等级 100，SubRank=10；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 92：绿洲遗迹

- 区域 ID：`12:92`。
- 区域类型：Branch（支线）。
- 区域名称：绿洲遗迹。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[96]；区域等级 100，SubRank=10；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 93：康宁岛

- 区域 ID：`12:93`。
- 区域类型：Branch（支线）。
- 区域名称：康宁岛。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[93]；区域等级 100，SubRank=10；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 94：夕阳岛

- 区域 ID：`12:94`。
- 区域类型：Branch（支线）。
- 区域名称：夕阳岛。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[97]；区域等级 100，SubRank=10；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 95：秃鹫高崖

- 区域 ID：`12:95`。
- 区域类型：Branch（支线）。
- 区域名称：秃鹫高崖。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[98]；区域等级 78，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 96：巨蜥孤岛

- 区域 ID：`12:96`。
- 区域类型：Branch（支线）。
- 区域名称：巨蜥孤岛。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[99]；区域等级 70，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 97：海蚀柱群

- 区域 ID：`12:97`。
- 区域类型：Branch（支线）。
- 区域名称：海蚀柱群。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[100]；区域等级 86，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 98：海蚀孤岛

- 区域 ID：`12:98`。
- 区域类型：Branch（支线）。
- 区域名称：海蚀孤岛。
- 区域命运探寻奖励：无（区域 DropItems 为空）。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[101]；区域等级 82，SubRank=7；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

## 主线剧情详情

### Map12Story


#### ZhuxianMount_Arrive

- 剧情 ID：`ZhuxianMount_Arrive`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="ZhuxianMount_Arrive",Status=2))；条件链：#24 PlayerOnMapCondition(MapClassId=12,RegionId=-1,mAllowMetSplashHiding=0) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### FirstMeetMete

- 剧情 ID：`FirstMeetMete`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、米特（842400）、专注的山民少年（842401）、山民少年（842402）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`。

#### Earthquake

- 剧情 ID：`Earthquake`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#16 非 MapRegionActived{MapClassId:12,Region:17} → #17 WorldMapProgress{MapClassId:12,Region:12,Progress:1500} → #18 PlayerOnMapCondition(MapClassId=12,RegionId=12,mAllowMetSplashHiding=0) → #28 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### FirstMeetNina

- 剧情 ID：`FirstMeetNina`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、妮娜（842300）、高个子的女性（842302）。
- 剧情解锁的相关功能或玩法：`区域揭雾 {"MoveToTargetPos":{"x":133.0,"y":175.0},"UnlockRadius":-1,"SetOnSkip":0,"IsOnlyClient":0,"IsImmediatelyUnlock":0}`；`区域揭雾 {"MoveToTargetPos":{"x":177.0,"y":139.0},"UnlockRadius":-1,"SetOnSkip":0,"IsOnlyClient":0,"IsImmediatelyUnlock":0}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`GetFixAwardNode`。

#### FirstMeetMecna

- 剧情 ID：`FirstMeetMecna`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、梅克娜（842200）、忙碌的少女（842202）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`GetFixAwardNode`。

#### SecondMeetMete

- 剧情 ID：`SecondMeetMete`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、米特（842400）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`PlayPlayableNode`、`WaitAllNoTipWindowClosedNode`。

#### SecondEarthquake

- 剧情 ID：`SecondEarthquake`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#17 WorldMapProgress{MapClassId:12,Region:27,Progress:7500} → #18 PlayerOnMapCondition(MapClassId=12,RegionId=27,mAllowMetSplashHiding=0) → #28 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`WaitAllNoTipWindowClosedNode`。

#### LavaRiverMeetMecna

- 剧情 ID：`LavaRiverMeetMecna`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、梅克娜（842200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`。

#### LavaRiverHurt

- 剧情 ID：`LavaRiverHurt`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#44 WaitMapRegionActive(MapClassId=-1,RegionId=0,mAllowMetSplashHiding=0,RegionType=1,EntityClassId=28022,IsTriggerMetOnce=1；Input=WaitStartStory(CanStart=1,ConditionSatisfied=1,NewMode=0,ArrowReplayWhenMetConditions=0)) → #45 PlayerOnMapCondition(MapClassId=12,RegionId=33,mAllowMetSplashHiding=0) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### MecnaGiveGift

- 剧情 ID：`MecnaGiveGift`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、梅克娜（842200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`PlayPlayableNode`、`WaitAllNoTipWindowClosedNode`。

#### ThirdMeetMete

- 剧情 ID：`ThirdMeetMete`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：旁白（100000）、绯乐（840200）、米特（842400）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`。

### Map12Story/DungeonChallenge


#### IronMountBeforeBattle

- 剧情 ID：`IronMountBeforeBattle`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、卡尔（842100）、米特（842400）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`。

#### IronMountActive

- 剧情 ID：`IronMountActive`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="IronMountBattle",Status=2))；条件链：#48 PlayerOnMapCondition(MapClassId=12,RegionId=4,mAllowMetSplashHiding=0) → #22 PlayerOnSceneCondition(SceneType=3) → #24 StoryStatus{"StoryKey":'IronMountBeforeBattle',Status:'End'} → #50 WaitMapEntityInStateCondition(LoEntityId=503,Tag="机神山",State=0) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`SubgraphRunNode`、`WaitWindowOpenedNode`。

#### IronMountEndActive

- 剧情 ID：`IronMountEndActive`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#48 PlayerOnMapCondition(MapClassId=12,RegionId=4,mAllowMetSplashHiding=0) → #22 PlayerOnSceneCondition(SceneType=3) → #24 StoryStatus{"StoryKey":'IronMountBeforeBattle',Status:'End'} → #50 WaitMapEntityInStateCondition(LoEntityId=503,Tag="机神山",State=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SetStoryStateNode`。

#### IronMountBattle

- 剧情 ID：`IronMountBattle`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`WaitWindowOpenedNode`。

#### IronMountRegionLeave

- 剧情 ID：`IronMountRegionLeave`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#23 MapRegionLeaveCondition(MapClassId=12,RegionId=4,mAllowMetSplashHiding=0) → #24 PlayerOnSceneCondition(SceneType=3) → #25 WaitMapEntityInStateCondition(LoEntityId=503,Tag="机神山",State=1) → #26 StoryCount{"StoryKey":"IronMountBeforeBattle","Count":1,"Op":">="} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=-1（-1 为无限）。
- 剧情相关人物：卡尔（842100）、米特（842400）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`RemovePlayerNpcFollowerAllNode`。

#### IronMountReturnCarl

- 剧情 ID：`IronMountReturnCarl`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：卡尔（842100）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`SubgraphRunNode`、`WaitWindowOpenedNode`。 子图：`IronMountBattle`；保持原分支、顺序与去重。

#### IronMountReturnMete

- 剧情 ID：`IronMountReturnMete`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：卡尔（842100）、米特（842400）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`SubgraphRunNode`、`WaitWindowOpenedNode`。 子图：`IronMountBattle`；保持原分支、顺序与去重。

#### IronMountReturn

- 剧情 ID：`IronMountReturn`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：卡尔（842100）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`WaitWindowOpenedNode`。

#### IronMountAfterBattle

- 剧情 ID：`IronMountAfterBattle`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="IronMountAfterBattle",Status=2))；条件链：#20 WaitMapEntityInStateCondition(LoEntityId=503,Tag="机神山",State=2) → #23 PlayerOnMapCondition(MapClassId=12,RegionId=4,mAllowMetSplashHiding=0) → #22 AllNoTipWinClosedCondition() → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：卡尔（842100）、米特（842400）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`、`RemovePlayerNpcFollowerAllNode`。

### Map12Story/HelpParu


#### FirstMeetParu

- 剧情 ID：`FirstMeetParu`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、帕鲁（842700）、壮硕的商人（842701）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`SubgraphRunNode`。 子图：`HelpParuTeamUp`；保持原分支、顺序与去重。

#### HelpParuLeave

- 剧情 ID：`HelpParuLeave`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#25 MapRegionLeaveCondition(MapClassId=12,RegionId=9,mAllowMetSplashHiding=0) → #26 PlayerOnSceneCondition(SceneType=3) → #32 非 MapLogicEntityEndByTag{Tag: "群落_帕鲁助战"} → #28 StoryCount{"StoryKey":"FirstMeetParu","Count":1,"Op":">="} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=-1（-1 为无限）。
- 剧情相关人物：帕鲁（842700）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`RemovePlayerNpcFollowerAllNode`。

#### HelpParuReturn

- 剧情 ID：`HelpParuReturn`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#26 PlayerOnSceneCondition(SceneType=3) → #29 非 MapLogicEntityEndByTag{Tag: "群落_帕鲁助战"} → #28 StoryCount{"StoryKey":"FirstMeetParu","Count":1,"Op":">="} → #25 EnterMapRegionCondition(MapClassId=12,RegionId=9,mAllowMetSplashHiding=0,RegionStatus=0,OnlyCheckMove=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=-1（-1 为无限）。
- 剧情相关人物：帕鲁（842700）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`SubgraphRunNode`。 子图：`HelpParuTeamUp`；保持原分支、顺序与去重。

#### HelpParuFinish

- 剧情 ID：`HelpParuFinish`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#28 MapLogicEntityEndByTag{Tag: "群落_帕鲁助战"} → #38 PlayerOnMapCondition(MapClassId=12,RegionId=9,mAllowMetSplashHiding=0) → #32 PlayerOnSceneCondition(SceneType=3) → #33 StoryCount{"StoryKey":"FirstMeetParu","Count":1,"Op":">="} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：帕鲁（842700）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`PlayPlayableNode`、`RemovePlayerNpcFollowerAllNode`、`WaitAllNoTipWindowClosedNode`。

#### HelpParuTeamUp

- 剧情 ID：`HelpParuTeamUp`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`。

### Map12Story/TowerChallenge


#### MountLiftGuideToNPC

- 剧情 ID：`MountLiftGuideToNPC`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### MountLiftBeforeBattle

- 剧情 ID：`MountLiftBeforeBattle`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、梅克娜（842200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### MountLiftAfterBattle

- 剧情 ID：`MountLiftAfterBattle`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、梅克娜（842200）、妮娜（842300）。
- 剧情解锁的相关功能或玩法：`区域揭雾 {"MoveToTargetPos":{"x":66.0,"y":123.0},"UnlockRadius":-1,"SetOnSkip":0,"IsOnlyClient":0,"IsImmediatelyUnlock":0}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`PlayPlayableNode`、`WaitAllNoTipWindowClosedNode`。

### Map12Story/PhoenixStory


#### SubmitBlaze

- 剧情 ID：`SubmitBlaze`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitWindowOpenedNode`。

#### CallPhoenix

- 剧情 ID：`CallPhoenix`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、米特（842400）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### PhoenixActive

- 剧情 ID：`PhoenixActive`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="PhoenixActive",Status=2))；条件链：#34 PlayerOnMapCondition(MapClassId=12,RegionId=61,mAllowMetSplashHiding=0) → #32 PlayerOnSceneCondition(SceneType=3) → #33 StoryStatus{"StoryKey":'CallPhoenix',Status:'End'} → #35 WaitMapEntityInStateCondition(LoEntityId=6410,Tag="烈焰祭坛",State=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：卡尔（842100）、米特（842400）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`SetStoryStateNode`、`SubgraphRunNode`。 子图：`PhoenixTeamUp`；保持原分支、顺序与去重。

#### PhoenixPlaying

- 剧情 ID：`PhoenixPlaying`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；允许战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`IsPlayerHasFollowerIdsNode`、`SubgraphRunNode`。 子图：`PhoenixTeamUp`；保持原分支、顺序与去重。

#### PhoenixTeamUp

- 剧情 ID：`PhoenixTeamUp`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`。

#### PhoenixRegionLeave

- 剧情 ID：`PhoenixRegionLeave`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#20 MapRegionLeaveCondition(MapClassId=12,RegionId=61,mAllowMetSplashHiding=0) → #21 PlayerOnSceneCondition(SceneType=3) → #23 非 MapLogicEntityEndByTag{Tag: "凤凰_私区"} → #22 StoryCount{"StoryKey":"PhoenixTeamUp","Count":1,"Op":">="} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：卡尔（842100）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### PhoenixReturnCarl

- 剧情 ID：`PhoenixReturnCarl`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：卡尔（842100）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`SubgraphRunNode`。 子图：`PhoenixTeamUp`；保持原分支、顺序与去重。

#### PhoenixReturnMete

- 剧情 ID：`PhoenixReturnMete`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：米特（842400）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`SubgraphRunNode`。 子图：`PhoenixTeamUp`；保持原分支、顺序与去重。

#### PhoenixFinish

- 剧情 ID：`PhoenixFinish`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#41 MapLogicEntityEndByTag{Tag: "凤凰_私区"} → #44 PlayerOnMapCondition(MapClassId=12,RegionId=61,mAllowMetSplashHiding=0) → #42 PlayerOnSceneCondition(SceneType=3) → #43 StoryCount{"StoryKey":"PhoenixActive","Count":1,"Op":">="} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、卡尔（842100）、米特（842400）。
- 剧情解锁的相关功能或玩法：`区域揭雾 {"MoveToTargetPos":{"x":83.0,"y":146.0},"UnlockRadius":-1,"SetOnSkip":0,"IsOnlyClient":0,"IsImmediatelyUnlock":0}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`、`RemovePlayerNpcFollowerAllNode`。

### Map12Story/DefeatChaos


#### ChaosBeforeBattleCarl

- 剧情 ID：`ChaosBeforeBattleCarl`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：卡尔（842100）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### ChaosBeforeBattleNina

- 剧情 ID：`ChaosBeforeBattleNina`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：妮娜（842300）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### ChaosBattle

- 剧情 ID：`ChaosBattle`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：卡尔（842100）、妮娜（842300）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；允许战斗中运行；禁止队友运行。 重点节点：`AddNpcFollowerNode`、`CanGetFixedRewardNode`、`GetFixAwardNode`、`PlayPlayableNode`、`RemovePlayerNpcFollowerAllNode`、`SubgraphRunNode`、`WaitAllNoTipWindowClosedNode`、`WaitGameResultNode`。 子图：`ChaosAfterBattle`；保持原分支、顺序与去重。

#### ChaosAfterBattle

- 剧情 ID：`ChaosAfterBattle`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：卡尔（842100）、妮娜（842300）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanGetFixedRewardNode`、`GetFixAwardNode`、`PlayPlayableNode`、`RemovePlayerNpcFollowerAllNode`、`WaitAllNoTipWindowClosedNode`。

### Map12Story/SmashStone


#### BeforeSmashNina

- 剧情 ID：`BeforeSmashNina`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、妮娜（842300）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### BeforeSmashCarl-Mete

- 剧情 ID：`BeforeSmashCarl-Mete`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：卡尔（842100）、米特（842400）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### BeforeSmashMecna-Paru

- 剧情 ID：`BeforeSmashMecna-Paru`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、梅克娜（842200）、帕鲁（842700）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### SmashStone

- 剧情 ID：`SmashStone`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：非(IsStoryState(StoryName="SmashStone",Status=2))；条件链：#34 PlayerOnMapCondition(MapClassId=12,RegionId=77,mAllowMetSplashHiding=0) → #32 PlayerOnSceneCondition(SceneType=3) → #33 CompositeAnd{'ids':[4117,4118,4119]} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：妮娜（842300）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`。

#### AfterSmashCarl

- 剧情 ID：`AfterSmashCarl`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：卡尔（842100）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### AfterSmashMecna

- 剧情 ID：`AfterSmashMecna`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：梅克娜（842200）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### AfterSmashMete

- 剧情 ID：`AfterSmashMete`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：米特（842400）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### AfterSmashNina

- 剧情 ID：`AfterSmashNina`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：妮娜（842300）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### AfterSmashParu

- 剧情 ID：`AfterSmashParu`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、帕鲁（842700）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### FangjianbeiActive_map12

- 剧情 ID：`FangjianbeiActive_map12`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#28 PlayerOnMapCondition(MapClassId=12,RegionId=77,mAllowMetSplashHiding=0) → #27 PlayerOnSceneCondition(SceneType=3) → #29 WaitMapEntityInStateCondition(LoEntityId=-1,Tag="方尖碑_山国",State=1) → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=-1（-1 为无限）。
- 剧情相关人物：无配置对白人物；实体演出对象按剧情图绑定。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`SubgraphRunNode`。

既有小地图地面与区域预制体按[当前完整输入来源](../../assets/reference/official-map/current-identical-minimap-region-prefabs-source-manifest.json)保留相同内容及原有资源身份，处理约定见[官方来源](../../assets/reference/SOURCES.md)。

既有界面预制体中，完整官方输入未变化的部分按[当前界面输入](../../assets/reference/official-map/current-identical-map-ui-prefabs-source-manifest.json)保留原内容和本地身份，处理约定见[官方来源](../../assets/reference/SOURCES.md)。
