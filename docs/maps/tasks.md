# 主线任务进度

[总索引](../README.md)

状态：未完成

## 功能简介

维护主线、委托、日常／每周和活动任务进度。

委托已完成[固定来源定义与原文](../../assets/reference/home-delegate-task-data-source-manifest.json)、按组抽取、每日刷新和共用角色存档事务；资格宿主已接入共用基础等级、功能门槛、实际公开区域与[材料来源](../../assets/reference/home-delegate-task-sources-source-manifest.json)，原始代理及商品依赖已核对。实例附加参数、进度／交付就绪读取、列表排序与共用奖励预览已完成；查询不写入存档，也不把库存数量当作已交付进度。[原生分页控制器](../../assets/reference/home-task-panel-runtime-source-manifest.json)、[列表源／循环单元格复用模块](../../assets/reference/home-task-list-runtime-source-manifest.json)及[共用任务行／普通行控制器](../../assets/reference/home-task-row-runtime-source-manifest.json)已迁移并通过播放模式交互检查，包含状态优先级、预览限制、按钮分支、成功反馈和复用清理。[原生任务分类控件与好感度样式组](../../assets/reference/home-task-widgets-runtime-source-manifest.json)已接入，普通与星神好感度共用正式同伴显示及其监听生命周期。[委托专属行控制器](../../assets/reference/home-delegate-task-row-runtime-source-manifest.json)的同伴、材料／怪物目标、合成分支与入场生命周期已通过播放模式检查，[委托列表](../../assets/reference/home-delegate-task-list-runtime-source-manifest.json)已验证已领取过滤、独立排序及真实行的首次入场／滚动复用；当前入口仍为占位实现，完整原始预制体、实际存档宿主、进度事件、交付和领取尚未完成，不能以资格与存档模块通过验证认定委托可用。

## 委托任务规则原文

固定来源的 `CommissionTaskRule` 标题为“委托任务规则”，正文按原顺序保留：

1. 每日{DailyResetTime}{TimeZone}刷新10个委托任务.
2. 每日可以完成4个委托任务，使用委托卷轴可以额外进行提交。
3. 与同伴完成结识后，可以接收到该同伴发布的委托任务。
4. 完成同伴发布的委托任务，可以获得对应奖励，并提升该同伴的好感度。
5. 刷新委托任务时，有概率刷新出重金悬赏，完成后可以获得更多奖励。
6. 未结识同伴也有概率发布重金悬赏。

规则标题、正文及时间占位参数已绑定原始语言表，顺序和缺失校验通过独立规则检查；原生规则弹窗仍待接入。时间显示须采用[共用刷新约定](../common/refresh-time.md)。

## 自定义实现

- 只接受本地明确支持的官方条件，不将未知条件判为满足。委托按原组权重抽组，再从满足条件的组内等概率取任务；重要委托占普通名额，不启用未确认保底。
- 任务、刷新、随机、奖励和领取同笔保存；已移除的真人玩法不生成可领目标。
- 委托跨日时替换未完成旧任务，只保留当天刷新的 10 个；这是用户确认的单机方案，不能从原文推定旧任务累积。
- 长期玩法永久累计，活动与新纪录从首次打开对应活动建立起点，不补造历史；签到只在实际领取时每日记一次，同日多个主题不重复，登录不计数。
- 小游戏保留真实个人参与和分数任务，停用对手和名次目标；分类统计不同活动，完整提交才计参与，退出、重复或保存失败不计。
- 三消和拼图只推进已接取实例，不追补接取前行为；具体整局及练习规则见[活动小游戏](../settings/activity-minigames.md)。
