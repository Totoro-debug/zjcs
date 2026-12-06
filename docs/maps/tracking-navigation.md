# 追踪、寻路与托管

[总索引](../README.md) · [世界地图公共约定](world-map.md)

地图共用固定来源 `911_156995` 的方向提示、追踪面板和托管系统。方向提示保留原生预制体、屏幕安全区、目标优先级、替换与去重规则；点击箭头聚焦目标位置。任务目标读取实际主线条件与地区状态，物品和怪物目标读取官方来源地点及公开地区，进度随实际库存或任务更新。

点击地图位置启动寻路，选择实体则移动至原始交互范围。移动中可以更换目标，每段复查通行和目标状态；步行与可用传送路线按官方终点距离及长度阈值选择，传送后从实际落点重新寻路。机关与水路沿用各地图的共用导航适配。位置保存、失败回滚和女神落点遵循[世界地图约定](world-map.md)。

连续交互提示、自动采集及自动战斗使用原始功能开放条件、目标区域选择、交互间隔和安全重试间隔。确认窗保留次数、体力、预计获得量、开始和停止控件；消耗与奖励由所属交互模块实际结算。物品目标累计托管开始后实际增加的数量，怪物目标累计任务进度；达到需求或设定次数、消耗不足、功能禁用或玩家手动移动时，沿原始分支停止。暂时没有目标时等待实体刷新，活动刷新实体按原规则排除。

追踪提供器随地图退出清除当前请求，托管同时停止；地图进入时仍按官方目标地图检查处理主线任务目标。重新读档恢复已提交的位置、库存和地图状态，托管循环不写入存档。

规则与资源凭据分别见[寻路](../../assets/reference/official-map/current-map-navigation-source-manifest.json)、[方向提示与面板](../../assets/reference/official-map/current-map-tracking-code-source-manifest.json)、[原生界面](../../assets/reference/official-map/current-map-tracking-assets-source-manifest.json)、[追踪配置](../../assets/reference/official-map/current-map-tracking-data-source-manifest.json)、[托管控制](../../assets/reference/official-map/current-map-auto-code-source-manifest.json)、[原始托管与传送规则](../../assets/reference/official-map/current-map-auto-rules-source-manifest.json)及[共用运行时绑定](../../assets/reference/official-map/current-map-tracking-runtime-source-manifest.json)。
