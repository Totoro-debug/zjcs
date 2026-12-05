# 16 鲸背岛

[地图索引](README.md) · [总索引](../README.md)

状态：未完成

共用地图迁移及活动保存规则见[世界地图](world-map.md)，开放范围见[离线政策](../common/offline-access.md)。

## 自定义实现

- 地区时限从首次达到位阶 4 起算，保留各地区原偏移；高于位阶 4 免除该时限，绳索、等级及其他原条件保留，不使用合服加速。
- 独立准备至少五分钟；位阶恰为 4 时还需满十四天，取较晚者开放，高于 4 仍需完成五分钟。
- 启程、准备完成、到达、交绳、收尾及离岛剧情按确认的本地触发运行，自动完成节点仍沿原条件和次数。
- 独立奖励一次保存且不重复发放；踩格辅助消耗一把破局之匙，只开指定锁，重置保留领取记录，不增加重置入口。

## 地图专属采集物

按本地图实际采集产物记录；分类及区域记录范围见[字段口径](mainline.md#字段口径)。

| 类别 | 采集物 |
| --- | --- |
| 粮食 | 无（本图未配置对应采集点） |
| 突破材料 | 无（本图未配置对应采集点） |

## 区域详情

字段、完成口径及来源见[主线分章详情](mainline.md#字段口径)；本章单机差异见本页约定及[地图公共规则](world-map.md)。

### 区域 0：鲸背岛一

- 区域 ID：`16:0`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛一。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[0]；区域等级 100，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":14}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 1：鲸尾石板

- 区域 ID：`16:1`。
- 区域雕像：无。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸尾石板。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[1]；区域等级 100，SubRank=10；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 2：鲸背岛二

- 区域 ID：`16:2`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛二。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[2]；区域等级 100，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":14}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 3：鲸背岛三

- 区域 ID：`16:3`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛三。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[3]；区域等级 101，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":15}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 4：鲸背岛四

- 区域 ID：`16:4`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：铁矿石。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛四。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[4]；区域等级 101，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":15}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 5：鲸背岛五

- 区域 ID：`16:5`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛五。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[5]；区域等级 102，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":16}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 6：章鱼石板

- 区域 ID：`16:6`。
- 区域雕像：无。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：章鱼石板。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[6]；区域等级 102，SubRank=10；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 7：鲸背岛六

- 区域 ID：`16:7`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛六。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[7]；区域等级 102，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":16}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 8：鲸背岛七

- 区域 ID：`16:8`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：砂矿石。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛七。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[8]；区域等级 103，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":17}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 9：鲸背岛八

- 区域 ID：`16:9`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛八。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[9]；区域等级 103，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":17}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 10：鲸背岛九

- 区域 ID：`16:10`。
- 区域雕像：勇者雕像（无名勇者雕像）、失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛九。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[10]；区域等级 103，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":18}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 11：鲸背岛十

- 区域 ID：`16:11`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛十。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[11]；区域等级 104，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":18}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 12：鲸背岛十一

- 区域 ID：`16:12`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：金矿石。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛十一。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[12]；区域等级 104，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":19}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 13：鲸背岛十二

- 区域 ID：`16:13`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛十二。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[13]；区域等级 104，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":19}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 14：鲸背岛十三

- 区域 ID：`16:14`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛十三。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[14]；区域等级 105，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":20}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 15：鲸背岛十四

- 区域 ID：`16:15`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛十四。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[15]；区域等级 105，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":20}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 16：鲸背岛十五

- 区域 ID：`16:16`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛十五。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[16]；区域等级 105，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":21}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 17：鲸背岛十六

- 区域 ID：`16:17`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛十六。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[17]；区域等级 106，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":21}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 18：鲸背岛十七

- 区域 ID：`16:18`。
- 区域雕像：勇者雕像（岩拳斗者雕像）、失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛十七。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[18]；区域等级 106，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":22}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 19：荒村石板

- 区域 ID：`16:19`。
- 区域雕像：无。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：荒村石板。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[19]；区域等级 106，SubRank=10；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 20：鲸背岛十八

- 区域 ID：`16:20`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛十八。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[20]；区域等级 107，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":22}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 21：鲸背岛十九

- 区域 ID：`16:21`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛十九。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[21]；区域等级 107，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":23}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 22：鲸背岛二十

- 区域 ID：`16:22`。
- 区域雕像：勇者雕像（铁甲骑士雕像）、失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛二十。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[22]；区域等级 107，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":23}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 23：鲸背岛二十一

- 区域 ID：`16:23`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛二十一。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[23]；区域等级 108，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":24}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 24：鲸歌石板

- 区域 ID：`16:24`。
- 区域雕像：无。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸歌石板。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[24]；区域等级 108，SubRank=10；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 25：鲸背岛二十二

- 区域 ID：`16:25`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛二十二。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[25]；区域等级 108，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":24}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 26：鲸背岛二十三

- 区域 ID：`16:26`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：铁矿石。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛二十三。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[26]；区域等级 109，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":25}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 27：鲸背岛二十四

- 区域 ID：`16:27`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛二十四。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[27]；区域等级 109，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":25}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 28：鲸背岛二十五

- 区域 ID：`16:28`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛二十五。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[28]；区域等级 109，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":26}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 29：鲸背岛二十六

- 区域 ID：`16:29`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛二十六。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[29]；区域等级 110，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":26}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 30：鲸背岛二十七

- 区域 ID：`16:30`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：砂矿石。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛二十七。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[30]；区域等级 110，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":27}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 31：鲸背岛二十八

- 区域 ID：`16:31`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛二十八。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[31]；区域等级 110，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":27}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 32：鲸背岛二十九

- 区域 ID：`16:32`。
- 区域雕像：勇者雕像（飞鸢武者雕像）、失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛二十九。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[32]；区域等级 111，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":28}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 33：鲸背岛三十

- 区域 ID：`16:33`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛三十。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[33]；区域等级 111，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":28}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 34：鲸背岛三十一

- 区域 ID：`16:34`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛三十一。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[34]；区域等级 111，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":29}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 35：鲸背岛三十二

- 区域 ID：`16:35`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛三十二。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[35]；区域等级 112，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":29}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 36：鲸背岛三十三

- 区域 ID：`16:36`。
- 区域雕像：勇者雕像（胧月真君雕像）、失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛三十三。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[36]；区域等级 112，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":30}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 37：鲸背岛三十四

- 区域 ID：`16:37`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛三十四。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[37]；区域等级 112，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":30}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 38：鲸背岛三十五

- 区域 ID：`16:38`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：金矿石。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛三十五。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[38]；区域等级 113，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":31}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 39：鲸背岛三十六

- 区域 ID：`16:39`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛三十六。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[39]；区域等级 113，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":31}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 40：落樱石板

- 区域 ID：`16:40`。
- 区域雕像：无。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：落樱石板。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[40]；区域等级 113，SubRank=10；无额外 AccessibleConditionId。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 41：鲸背岛三十七

- 区域 ID：`16:41`。
- 区域雕像：勇者雕像（睿智法师雕像）、失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛三十七。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[41]；区域等级 114，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":32}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

### 区域 42：鲸背岛三十八

- 区域 ID：`16:42`。
- 区域雕像：失落女神像。
- 区域机关：无。
- 区域矿石：无。
- 区域采集物：无。
- 区域类型：Main（主线）。
- 区域名称：鲸背岛三十八。
- 区域命运探寻奖励：无（区域 DropItems 为空）；本图 CanExplore=false。
- 是否完成：否（尚无本区域完整游玩及存档恢复验证依据）。
- 实现要点：所属地块 Areas=[42]；区域等级 114，SubRank=10；无额外 AccessibleConditionId。 限制参数 `{"LimitServerRank":4,"LimitServerRankUnlockDayOffset":32}`；离线时间差异沿本页／公共约定。 保存区域公开／私人、探索、交互与领奖状态；探寻候选按原选择器取交集。

## 主线剧情详情

鲸背岛剧情按实际用途从 `Map13Story/WhaleIsland` 单列，保留原剧情 ID。

### Map13Story/WhaleIsland


#### LookForWhaleIsland

- 剧情 ID：`LookForWhaleIsland`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、大泽荣一（843800）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanHandInItemNode`、`HandInItemNode`、`PlayPlayableNode`、`SetStoryStateNode`、`SubgraphRunNode`。 子图：`SubmitRopes`；保持原分支、顺序与去重。

#### SubmitRopes

- 剧情 ID：`SubmitRopes`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：大泽荣一（843800）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`CanHandInItemNode`、`HandInItemNode`、`PlayPlayableNode`。

#### DiscoverWhaleIsland

- 剧情 ID：`DiscoverWhaleIsland`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：大泽荣一（843800）。
- 剧情解锁的相关功能或玩法：`地图激活 {"MapClassId":16}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitWindowOpenedNode`。

#### WhaleIslandArrive

- 剧情 ID：`WhaleIslandArrive`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、大泽荣一（843800）。
- 剧情解锁的相关功能或玩法：`区域揭雾 {"MoveToTargetPos":{"x":86.0,"y":73.0},"UnlockRadius":-1,"SetOnSkip":1,"IsOnlyClient":0,"IsImmediatelyUnlock":0}`。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`PlayPlayableNode`。

#### WhaleIslandFinish

- 剧情 ID：`WhaleIslandFinish`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许；条件链：#48 PlayerOnMapCondition(MapClassId=16,RegionId=42,mAllowMetSplashHiding=0) → #49 MapLogicEntityEndByTag{Tag: "金宝箱_鲸岛神龛"} → #4 FinishStoryCondition()<br>满足条件自动运行=是；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、大泽荣一（843800）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。 重点节点：`WaitAllNoTipWindowClosedNode`。

#### WhaleIslandFinishLoop

- 剧情 ID：`WhaleIslandFinishLoop`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=-1（-1 为无限）。
- 剧情相关人物：大泽荣一（843800）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

#### WhaleIslandLeave

- 剧情 ID：`WhaleIslandLeave`。
- 剧情触发条件：直接入口 #1：允许<br>等待入口 #2：允许<br>满足条件自动运行=否；最多次数=1（-1 为无限）。
- 剧情相关人物：绯乐（840200）、大泽荣一（843800）。
- 剧情解锁的相关功能或玩法：未检出功能限制表的直接剧情依赖或显式解锁节点；间接解锁须结合前置地图、道具及实体交互核对。
- 是否完成：否（尚无本条完整游玩及存档恢复验证依据）。
- 实现要点：原顺序 Order=10000；不可跳过；禁止战斗中运行；禁止队友运行。

既有小地图地面与区域预制体按[当前完整输入来源](../../assets/reference/official-map/current-identical-minimap-region-prefabs-source-manifest.json)保留相同内容及原有资源身份，处理约定见[官方来源](../../assets/reference/SOURCES.md)。
