# 新建存档与角色创建

[总索引](../README.md)

状态：未完成

## 功能简介

从本地槽位进入开场、角色外观与命名、初始武器选择；保留官方交互和竖屏表现。

创角后进入正式家园，以原始未转职状态执行黑幕对白、倒地与转场，沿用同一场景和玩家角色；家园修复剧情的状态决定原始初始镜头焦点。后续按官方剧情恢复家园修复、初始武器、首次穿装备、首次装技能及进入初始岛的引导，删除自定义职业选择页与创建完成菜单。剧情图、分支、对白及奖励见[初始主线来源](../../assets/reference/character-creation/initial-mainline-source-manifest.json)，初始镜头与对白语音见[运行资源来源](../../assets/reference/character-creation/initial-mainline-runtime-source-manifest.json)，家园角色动作及场景绑定见[动作来源](../../assets/reference/character-creation/home-forced-story-actions-source-manifest.json)，模型层级及 Animator 见[原生模型来源](../../assets/reference/character-creation/home-actor-models-source-manifest.json)、[控制器来源](../../assets/reference/character-creation/home-animators-source-manifest.json)。初始武器及后续引导衔接仍未完成，连续主线仍待完整游玩验证。

家园玩家模型复用正式角色的外观、骨骼、材质与部件服务，保留官方家园阶段、层间深度、离屏更新及倒地、起身动作覆盖；见[家园模型绑定](../../assets/reference/character-creation/home-native-player-source-manifest.json)。

家园 NPC 模型保留固定来源的完整原生层级、家园状态机和原配置指定的纹理加载器，复用正式 NPC 的完整动画载荷与共用 Spine 外观、材质和资源生命周期；见[NPC 模型来源](../../assets/reference/home-npc-models-source-manifest.json)。传送沿用原始粒子、挂点、显隐序列和共用播放及对象池服务，家园缩放与父节点变换以[传送及场景来源](../../assets/reference/home-npc-story-playables-source-manifest.json)为准。剧情行为已接入正式家园，与家具共用动画时钟；本地资源定位见[运行绑定来源](../../assets/reference/home-npc-runtime-source-manifest.json)。后续引导衔接仍待完成。

家园修复段沿原始剧情打开小推车、领取产出、查看并关闭背包。背包关闭按钮沿固定来源的原始外部节点绑定，见[背包剧情绑定](../../assets/reference/character-creation/initial-inventory-story-nodes-source-manifest.json)。

家园剧情转场使用官方层级、图片及显示动画，复用共用窗口生命周期；见[转场来源](../../assets/reference/character-creation/initial-mainline-transition-source-manifest.json)。

首段家园对白的薇兰立绘与表情使用固定来源的完整原生预制体和 Sprite 代理，沿用共用剧情肖像、区域选择及资源加载服务；见[首段立绘来源](../../assets/reference/character-creation/initial-story-portrait-source-manifest.json)。

创角界面、试穿品质底框与遮罩、外观分组及细节选项图标从项目固定来源迁移，保留官方 Sprite 的完整矩形、网格、UV、完整图集和贴图采样设置。创角、外观编辑、确认框及试穿控件布局按固定来源恢复，保留安全区、网格及变换参数；动画与音频沿各自来源凭据继续迁移。

职业展示、头像与战斗的外观配置及皮肤、染色数据统一使用固定来源，保留原始预设、数据顺序和客户端解析规则；见[外观配置](../../assets/reference/profession-ui/appearance-config-source-manifest.json)及[数据表来源](../../assets/reference/profession-ui/appearance-tables-source-manifest.json)。

开场的剧情配置、录像、对白语音及界面图集采用固定来源，保留官方肖像绑定和窗口布局。见[开场资源来源](../../assets/reference/character-creation/opening-source-manifest.json)。

开场录像保留原始时序、结果与剧情专属界面，公共战斗能力见[表现与恢复](../combat/battle-execution.md#表现与恢复)。

开场界面保留官方图片组件的启用状态；对白容器原本禁用的矩形底图不得重新显示，以免覆盖波浪上沿外的透明区域。

开场先异步准备共用 HUD 与模型依赖，再按原顺序装配场景和角色；角色装配按帧分批完成，全部准备完毕后才开始对白及录像。显示数据和玩家源骨骼的复用遵循[共用资源约定](../common/shared-ui.md)。

## 自定义实现

- 每槽独立保存创建草稿。编辑时在后台顺序写入草稿，离开页面前确认保存。保存失败阻止继续，损坏草稿保留原文件。
- 随机名字依赖缺失的服务端规则，按用户确认隐藏随机名按钮，由玩家手动命名。输入沿用官方字符及长度校验。
- 新角色按确认的初心者位阶初始化，初始体力为 300。选择原剑或法杖后继续本地流程。不为旧角色补改初始位阶。
- 开场对白逐句点击推进；未创角槽位的观看标记只在进程内保留，重启后重新播放，不增加“看过一次永久跳过”规则。
- 开场技能特效找不到指定的骨骼挂点时，按挂接配置在对应单位的根节点定位和跟随。
- 缺少遮罩的 `ethnicity_06`、`ethnicity_07`、`ethnicity_22` 至 `ethnicity_27` 选项按用户确认保留，沿官方空遮罩行为不染色，不生成替代遮罩。
- 创角预览以材质参数指定直通 Alpha 贴图，混合前按 Alpha 预乘颜色，避免 Windows 构建裁剪着色器变体后透明区域叠色。
- 窗口缩放保持官方画布比例及控件关系；过渡结束后将输入焦点交给命名框。离线命名隐藏覆盖输入框的预创角提示按钮，允许失焦后点击继续输入。
- Windows 命名光标随画布缩放保持至少两个屏幕像素宽，保留原有闪烁。命名框获得焦点时隐藏“请输入你的名字”，失焦且名字为空时恢复提示。
- 角色创建界面打开时按草稿准备男女两套预览。体型切换复用已载入的网格，从首帧播放待机动作，并执行原选择过渡。
- 装扮时只替换变更的部件，沿当前待机动作进度显示。染色更新材质，色板只重绘输入变化的渐变。
- 同一官方图集页的附件共用染色通道；脸型和眼部共享脸部图集时，肤色同时作用于两者。
- 男女同名但资源不同的脸部、眉毛及表演图集按体型分别绑定贴图和染色遮罩，不能按页名合并；见[图集来源](../../assets/reference/character-creation/sex-atlases-source-manifest.json)。

### Spine 迁移决策

采用已确认的免费原生动画迁移方案，复用官方贴图、骨骼、网格、权重、附件和动画数据，保持原表现及执行顺序。

不以购买 runtime 为前置条件，不复制或反编译旧 npm runtime 构造替代实现；未恢复的动画分支继续迁移并实际验证，不能以近似动作当作完成。

开场地面溶解的 Windows shader 适配方案仍待确认。

连续主线、家园引导与初始岛衔接仍待完整游玩验证。
