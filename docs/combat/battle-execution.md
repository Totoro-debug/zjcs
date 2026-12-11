# 战斗执行

[总索引](../README.md)

状态：未完成

## 功能简介

所有剧情、地图和玩法战斗共用官方规则、原生演出、战报及可恢复检查点；专属奖励与退出结算归对应玩法。

战报页签的既有原生开关动画按[当前动画来源](../../assets/reference/battle-hud/current-report-tab-animations-source-manifest.json)维护。完整官方包与历史转换输入一致时沿用原载荷和导入绑定，同步来源配置；战报界面层级及控制脚本分别维护来源。

战报页签的既有动画覆盖控制器按[当前覆盖来源](../../assets/reference/current-tab-override-controllers-source-manifest.json)维护，片段键的对象身份沿[素材共用约定](../asset-management.md#目录与版本管理)。

战报下拉控件的既有空闲片段与控制器按[当前动画来源](../../assets/reference/battle-hud/current-report-dropdown-animations-source-manifest.json)维护；完整原生对象与既有转换输入相同时保留状态转换、曲线、资源身份和导入设置。显示、隐藏片段沿用[当前下拉动画来源](../../assets/reference/current-dropdown-motion-clips-source-manifest.json)，条目层级及交互绑定分别维护来源。

战报保留的共享图集与旋钮 PNG 按[当前图片来源](../../assets/reference/battle-hud/current-report-remaining-pngs-source-manifest.json)同步完整像素及采样配置；沿用原尺寸、RGBA 通道、GUID 与加载路径，精灵几何及界面层级分别维护来源。

元素反馈既有 PNG 按[当前图片来源](../../assets/reference/battle-hud/current-element-feedback-remaining-pngs-source-manifest.json)维护；完整像素与当前原生对象一致时沿用文件和 GUID，同步采样配置来源。字体状态、精灵几何及反馈控制逻辑分别维护来源。

战斗功能入口的既有折叠、展开和折叠初始姿态动画及其 Fold 控制器按[当前动画来源配置](../../assets/reference/battle-hud/current-function-entry-animations-source-manifest.json)维护。完整原生对象与历史转换输入一致时沿用原载荷、状态转换、事件、GUID 和对象编号；入口层级、窗口引用及聊天适配分别维护来源。

回合时间轴既有角色卡片的行动、死亡、受伤与待机动画及控制器按[当前动画来源配置](../../assets/reference/battle-hud/current-timeline-animations-source-manifest.json)维护。导入时的完整动画配置通过 Git 原始快照恢复；当前完整对象和已安装载荷一致时沿用原文件，图片、粒子、材质与预制体分别维护来源。

恶魔结算中既有奖励条目、使用结果图标和物品来源条目按[当前完整原生内容](../../assets/reference/current-reindexed-recovered-prefabs-source-manifest.json)维护；字段、数值与实际引用相同且仅编号重排时保留原载荷和资源身份，所属窗口及外部依赖分别迁移。

退出确认文案和原生确认窗口按[当前退出资源来源](../../assets/reference/battle-rules/leave-source-manifest.json)维护，复用共享确认窗口，不复制其预制体；沿用既有目录、加载身份和单机提示覆盖。

战斗时间轴与 HUD 材质目录绑定当前配置和贴图，保留原有资源与引用；来源见[当前目录绑定](../../assets/reference/battle-hud/current-native-source-bindings-source-manifest.json)。

时间轴既有 PNG 副本按[当前图片来源](../../assets/reference/battle-hud/current-timeline-pngs-source-manifest.json)从实际原生对象同步，保持图片尺寸、通道、导入设置及加载身份；目录中的内容摘要随图片更新。格式一致时直接替换，其他时间轴资源分别维护来源。

既有角色移动轨迹与动画分别按[当前轨迹来源](../../assets/reference/battle-animation/current-grid-motion-source-manifest.json)及[当前动画来源](../../assets/reference/battle-animation/current-move-animators-source-manifest.json)维护，保留原有曲线和格式；角色规则的选择范围按其所属来源单独维护。

既有战斗主角动画绑定按[当前主角来源](../../assets/reference/battle-animation/current-player-animation-binding-source-manifest.json)维护；挂点及外观资源分别迁移。

战斗主角的既有挂点按[当前挂点来源](../../assets/reference/battle-animation/current-player-attachments-source-manifest.json)维护，状态容器沿用原生排序组及其层级配置。

既有怪物挂点按[当前怪物挂点来源](../../assets/reference/battle-animation/current-monster-attachments-source-manifest.json)维护，3803 沿用原生排序组；身体特效加载与当前资源版本一致。

既有战斗演出镜头按[当前镜头来源](../../assets/reference/battle-scenes/current-performance-camera-source-manifest.json)维护，保留场景选择、镜头参数和层级格式。

既有战斗角色、怪物和场景的层级及渲染配置按[当前场景来源](../../assets/reference/battle-scenes/current-layout-source-manifest.json)维护，保留原有资源身份和配置格式。

既有战斗宠物控件的引用、动画和显示配置按[当前宠物控件来源](../../assets/reference/battle-hud/current-pet-widget-source-manifest.json)核对；头像和技能图标按各自来源维护。

战斗宠物跟随及传送目录按模型条目、动作图地址和实际本地资源引用加载；运行时不读取来源版本或限定某版的条目数量，来源身份由提取配置与资源凭据维护。

既有战斗技能槽引用、状态切换和宠物解锁条件按[当前技能槽来源](../../assets/reference/battle-hud/current-skill-slots-source-manifest.json)维护，保留已有节点和配置格式。

已用怪物血条层数按[当前配置来源](../../assets/reference/battle-rules/current-monster-hp-plies-source-manifest.json)维护，保留原有表结构和加载绑定。

战场状态的文本、缩放状态编号及弹窗设置按[当前复合界面配置来源](../../assets/reference/current-compound-ui-text-catalogs-source-manifest.json)同步；[状态条原生预制体](../../assets/reference/battle-hud/current-stage-status-prefab-source-manifest.json)的实际引用对象与字段一致，[状态窗口](../../assets/reference/battle-hud/current-stage-status-dialog-prefab-source-manifest.json)更新组件结构并读取当前配置版本；共享遮罩的加载地址、目标路径和 UV 按当前原生节点核对，遮罩素材本身继续按所属来源维护。

技能内嵌和结算界面复用的怪物骨骼包按[当前完整数据来源](../../assets/reference/battle-animation/current-remaining-monster-packets-source-manifest.json)维护，核对全部骨骼、动画、图集区域和缩放，保留相同载荷、消费者编号及读取兼容标签；动画控制器、材质、纹理和适配资产分别迁移。怪物原生资源、着色器、动画和角色视图代码从所选官方来源对应的缓存读取并核验；纹理序列化模板替换后同时核验历史绑定和[当前纹理来源](../../assets/reference/current-recovered-native-textures-source-manifest.json)，保留其行内或分行的采样设置格式。

已安装怪物的动画应用控制器按[当前控制器来源](../../assets/reference/battle-animation/current-monster-animation-controller-bindings-source-manifest.json)维护，保留原有实体范围、层级地址及配置格式。

[既有战斗头像目录](../../assets/reference/battle-hud/current-battle-portrait-catalogs-source-manifest.json)将已接入的幻兽与怪物头像编号逐项对应当前官方图片地址、实际精灵及完整输出凭据；PNG 纹理引用修正沿原始精灵来源追溯。目录顺序、图片、资源标识及导入设置保持原样，不扩展未使用头像。

已用怪物的动画状态顺序及实际片段引用按[当前状态图来源](../../assets/reference/battle-animation/current-monster-animator-bindings-source-manifest.json)维护，动画资源本身继续分别核验。

状态图已引用的原生怪物动画片段按[当前片段来源](../../assets/reference/battle-animation/current-monster-animation-clips-source-manifest.json)核对；原始对象字节相同且无对象引用时保留既有载荷与资源标识。

职业效果见[技能目录](../character/skills.md)。

<a id="自定义实现"></a>

## 行动、选敌与移动

- 开战前战技先结算开场被动，再按速度、技能槽顺序尝试；同速按编队顺序。无视初始冷却尝试一次，成功正常计次和进冷却，条件或目标不满足不消耗。“初始冷却完成”的技能首回合可释放。
- 行动间隔按当前最终速度及原阶位速度系数计算；状态变化后，后续间隔和开场战技的速度排序共用最终属性。
- 普通行动先移动再放技能，无可释放技能时原地不退避。普通移动在行动力的欧氏距离圆内选合法完整身体落点，中途不按四向步数寻路，沿原小跳表现；特殊位移沿原配置。
- 落点由空地范围决定的跳跃，直接跳至范围内可站立且容纳完整身体的空地；途中单位和阻挡不影响落点。
- 大型目标任一身体格在范围内即可选中，接近位置也按身体格寻找；不扩展施法者自身范围。多格攻击逐格独立命中，大怪多格覆盖可多次受伤，但技能只放一次，保留原衰减、随机及明确限制。
- 对敌攻击／减益互斥选敌优先级：优先标记敌人、覆盖最多的大怪身体格、可同时命中至少两名敌人的落点；否则最后一个战技优先安全，其他优先少移动，再按敌方生命百分比。有效分支同分优先远离敌方整体，无合法施法位置则尽力接近；治疗与增益沿自身目标规则。安全性依次比较最近敌格距离、至各敌最近身体格距离之和。
- 命中范围沿技能释放时的方向、翻转与原中心变换；随机抽中的实际身体格保留，不改回单位中心，空格选择也保留，多次抽中同一实体不同格仍为独立命中。
- 连锁首跳从技能施法位置开始，后续从上次实际命中格开始；禁止重复时排除已命中目标，禁止返回时排除上一目标，优先未访问后按距离与实体标识排序，无候选停止。同一起始命中的分叉共享访问集合，不同随机起点独立；下一跳平移原技能范围搜索，实际伤害仍用原命中范围。
- 子命中与命中监听触发的子技能均从父命中实际触发时刻起等待各自延迟；连锁在上一跳伤害触发后等待子引用延迟再创建，自身飞行和范围延迟继续保留。由命中触发并使用自身位置的子技能从实际命中格开始，继承该命中方向／翻转，施法者身份与真实位置独立。

- 恐惧沿官方词条降低状态施加者的攻击目标优先级；有其他可攻击目标时优先其他目标，只有施加者可攻击时仍可攻击。公共选敌和移动选点共用此规则，状态禁用、移除或到期后恢复正常选敌，原有强制选敌继续生效。
- 行动提前按官方回合间隔公式扣除完整比例，保留超过当前剩余等待的提前量，不额外截断；状态生效时机按对应技能的已确认规则执行，排队时间与读档恢复使用同一回合链路。

## 受击位移与召唤

已有两个召唤物模型的骨骼与图集文本按[当前文本来源](../../assets/reference/battle-rules/current-summon-source-texts-source-manifest.json)从当前官方完整输入重新接入，保留原动画选择、文本格式和资源 GUID；同格式直接替换，运行模型配置、纹理及材质分别维护来源。

- 24008 按已确认的单机规则保护持有者：敌方不能主动选中，也不能通过范围或其他攻击命中；友方效果、自身行动与占格保留。禁用或移除状态后解除保护。原生状态没有透明度或特效绑定，模型保持正常显示；此行为与官方潜行词条说明有单机差异。
- 受击位移从触发它的命中时刻起按原配置延迟执行。
- 负一距离的靠近配置以原来源或选定目标加偏移为参考；非零偏移须到参考点，零偏移取最近可站且比起点更近的位置。完整身体和阻挡继续检查，缺少参考目标不猜测；不支持的远离配置不移动。
- 已确认的前方范围直线击退沿释放时四向朝向，受阻缩短；目标相对位移以选定目标为参考，重合或缺目标不动，风压护盾则以持盾者向外推。
- 路径两侧位移以施法者至选定目标连线为中心；横向距离不小于纵向时上下侧移，否则左右侧移。中心线上先正轴、受阻再负轴，线外只缩短已选方向，靠近不得更远，无方向不推测。
- 灵铠与汐卫靠近既选敌方，在原范围内按距目标身体的曼哈顿距离、距施法者身体距离、原范围顺序选一合法格。无合法范围格才尝试自身格，只忽略施法者自身占用，其余合法性、概率和数量限制保留。上述召唤父节点不伤害、不抽随机，回退格不增加逐格延迟。

- 靠近监听按官方移动原因区分主动移动与被动位移；进入范围事件只接受范围外到范围内的变化，重复进入独立判定。标准击退按直线路径逐格检查阻挡，并复用身体格、碰撞目标和碰撞伤害链路。
- 范围增益在离开范围或载体消失时按原来源移除，保留其他来源的同名状态。召唤数量监听在通用属性刷新中同步，入场和最后一只离场均在本次结算更新增益，并保留对应原生状态事件。模型释放前通过原生跟随器的清理接口解除附着特效绑定，避免残留特效继续访问已销毁的骨骼。

## 状态、伤害与统计

- 伤害先经过公共命中入口解析来源、属性与触发，再由物理、元素、固定真实伤害和破灭函数执行各自规则，保留官方公式的阶段与取整。物理／元素通道可同时具有破灭效果。破灭在公共伤害响应后先处理召唤物倍率，再按官方公式处理数值护盾增伤，最后统一扣盾与生命；无视护盾和固定真实伤害不获得破盾增伤。
- 配置为生命消耗的施法按当前生命与最大生命的正比例项相加，最多消耗至剩余 1 点，向零取整；保留独立消耗回执及其向后续效果传递的实际消耗值。

- 用户确认的单机来源规则：不同施法实体或同一实体不同技能施加的同种状态独立存在、分别结算；同实体同技能刷新最早的合格旧实例，采用最新来源与培养，保留实例、护盾余量、已有属性效果、调用次数和条件累计。叠层与追加持续时间仍按官方配置处理，否则刷新为原配置持续回合；同场战斗同一实体同一技能的培养保持一致。
- 已施加的来源型效果在施法者死亡或离场后，继续使用战斗中保留的来源记录结算；没有来源记录时不补造施法者，也不放宽目标的存活条件。
- 未释放战技的回合检查在持有者回合末执行，额外触发的状态子技能与幻兽支援不计为普通战技。状态自身结束时，沿配置继承来源与养成，执行其结束子技能；结束回执恢复时不重复施加或治疗。
- 状态表现回执保留施加技能标识，共享状态可按技能来源绑定原生表现。状态调用事件沿官方事件源、参数转换器和处理器顺序执行；重入事件舍弃，参数使用后清理，卸载时解绑。
- 同时配置伤害和地块召唤的命中，共用官方 Base 范围与逐格延时，先结算命中伤害，再按各格独立概率创建地块。地块状态复用原生状态视图及统一状态数据；按来源角色和技能归组的回合内衰减保留在状态生命周期中，恢复不重复结算。
- 用户确认的燃烧实体计数：以状态持有者当前位置统计范围内未移除的燃烧实体，不区分归属，先按配置封顶再加偏移；治疗倍率只对当前命中临时合入，单纯属性修正不受子技能开关限制。
- 伤害在命中或碰撞动画到达目标时结算，同步生命变化、受击事件和伤害数字；增益与减益表现随实际状态变化播放，暂停时不提前结算。
- 公共生命结算将治疗后的生命值限制在最大生命以内，即使原生命值与治疗量之和超出整数范围。回执分别保留原始治疗量和实际恢复量。施疗方或受疗方的治疗评级基数缺失或为零时，跳过该项评级加成，基础疗量、直接百分比和其他有效加成照常结算。
- 状态改变最大生命时，按变更前的生命比例计算当前生命，存在小数时向上取整，结果受新的最大生命限制。
- 次数护盾若未配置扣减剩余盾值，每次仍按原有吸收额度结算，直到用完次数。护盾实际吸收量超过回执的整数上限时，回执取上限，剩余伤害仍按实际吸收量结算。
- 未另定规则的唯一效果由新效果替换并刷新。虚空祝祷按实际最大生命加成取较强者，同强换新来源并刷新，弱效果不刷新也不在强效果结束后恢复；最大生命增益对所有目标使用施法开始的同一来源属性快照，额外治疗子技能读取自身发起时的来源属性，且只在生命严格低于 30% 时触发。
- 基础吸血以本命中实际扣除生命为基数，排除护盾、溢出及后续共享／复活；乘配置比例后向零截断，不另封顶，正数经原统一治疗链处理。满血仍有治疗演出，统计只记实际恢复，独立技能吸收规则不套用本项。
- 仅实际驱散时通知一次，同刻先受伤再驱散；无状态、概率失败或自然到期不通知。免疫保护的正次数只按实际拒绝消耗，非正数不限，达限按原销毁标记移除。
- 伤害元素取实际施放技能元素，包含状态改写；本次伤害直接状态列表至少成功施加或续期一次才播放状态触发特效，其他被动连带状态不计。
- 伤害实体位置冻结于本次结算及位移前：范围命中用实际身体格，点命中用当时目标位置，方向／翻转沿施法快照，不追随后续位置。
- 伤害、治疗与未执行两者分别分类，零伤害或免疫仍属伤害；无伤害／治疗的命中保留实际状态、驱散、位移和子技能，不凭生命正负猜分类或增加伤害次数。
- 伤害、护盾、增益、减益分别统计，增减益都计人物施加状态；只记成功添加或续期，恢复不重计，纯护盾不改成增减益。战报[玩家标签](../../assets/reference/battle-hud/current-result-report-player-tab-source-manifest.json)和[分隔控件](../../assets/reference/battle-hud/current-result-report-split-source-manifest.json)保留当前原生对象和资源标识。战报已有中文文本按[当前文本来源](../../assets/reference/battle-hud/current-report-text-source-manifest.json)维护。
- 标为非独立倍率的同类增减伤先合并再应用一次，扣盾前处理，保留原条件过滤；共享状态首次施加只分配剩余额度，额度不足部分分配、为零不创建，结束释放占用。
- 状态蓝图同一次事件共用临时黑板、事件结束丢弃；持久端口按所属状态保存恢复，两类同标识不串读，触发技能先捕获倍率再结束事件。
- 幻兽主动支援在主人回合开始且原回合监听后、普通技能前检查，符合原条件额外释放，不占普通行动，支援次数及冷却独立。
- 普通命中与替身传导致死共用死亡响应、即时复活和召唤物移除链路，按原命中时序执行；生命阈值效果和上述响应完成后仍为零生命，才确认死亡、禁用相关状态并播放死亡表现。同次即时复活不禁用，恢复正生命后解除并播放复活表现。召唤物自然消失单独派发移除响应，回执恢复不重复触发。
- 状态 26030 的服务器属性倍率单机固定为 1，不附加缩放，准备阶段保留待计算说明，开始后显示无衰减。
- 用户统一约定：技能的比例项与固定项均须生效，基础伤害按“固定伤害＋倍率×基础属性”求和，再进入公共精通、会心、亲和、伤害或治疗加成、抵抗等后续链路；角色和宠物的战技减伤同样作用于求和后的整体。条件组件中的成对固定值不能因只指定百分比属性而遗漏；同一效果的固定项先于百分比处理，具体触发阶段及其它分支仍沿用官方链路。条件减伤使用状态自身的培养数值，并在满足条件的命中中按层数及来源技能类型缩放；禁用时不生效，也不重复计入常驻属性。
- 受击状态监听默认匹配实际受击者，明确配置攻击者匹配时沿其来源规则筛选。禁用或没有层数的监听不触发；闪避、致盲和免疫不作为有效受伤触发，护盾完全吸收的有效命中仍可触发。各技能继续使用原配置的次数、叠层、培养属性和持续时间。
- 战技、秘法、武器、伙伴和幻兽通过公共命中执行器结算。物理和各元素共用战斗公式，按命中配置选择精通、抵抗和亲和。追加、状态和地块伤害保留各自的触发条件和来源归属。固定伤害与碰撞沿配置选择公式和修正阶段，再共用护盾和生命结算。明确直接扣除生命的效果（如替身传导）共用生命结算，沿各自规则生成战报及后续响应。
- 范围状态的人数判断只统计已入场且未离场的单位，同一大体型目标计一次；人数分支产生的自身状态在父状态禁用或移除时一并清理，重新启用后按当前人数重新计算。
- 致命伤害的生命下限响应与普通生命下限监听共用配置中的附加状态、子技能及冷却变化，致命结算已消耗的次数不重复计数。官方死亡状态直接将生命设为零，再发出死亡与击杀响应，绕过护盾、免伤和保留生命；暗影形态的结束动作按技能描述保留胜利豁免，使用同一战斗结果判定，未入场的后续波次也参与判断。
- 全局回合状态复用官方触发次数、开场调用、目标枚举与冷却修改逻辑；回合时钟、已检查开场标记和调用次数随战斗存档恢复。已冷却完成的槽位保持原值，仅实际变化发送冷却通知。
- 施法监听按官方配置组合元素与动作条件，使用共用状态、属性和回合生命周期处理叠层、刷新与到期；触发计数和状态来源随战斗存档恢复。子技能是否继续触发秘法，由原配置的触发开关和状态白名单决定。
- 状态开场附加的子状态与禁用操作复用官方目标枚举；创建者、应用者和触发来源分别解析，开场不存在的触发来源或目标保持为空。
- 连续追加施放使用共用子技能创建、培养继承和动作结束调度，保持原目标与各段原生时长；依技能说明在概率失败或目标被击败时中断。追加段不再次消耗普通槽位次数或冷却，旧存档遗漏的追加技能定义从校验后的官方组件恢复。
- 直接同步生命的子技能沿用原始命中图生成施放快照、命中记录和伤害回执，不重复计算伤害或选取目标；致死、溢出与非命中扣血也保留原生演出所需的目标和时序。

## 表现与恢复

- 格心和指针以地形局部坐标为准。读档用原场景校正原点，保留逻辑格坐标。入场格锚定玩家位置，开场旧地形的偏移由开场场景转换。
- 战斗界面保留原生控件、动画、浮字、字体、血条、状态图标、回合条和官方装配顺序。角色按各单位真实外观档案加载本地原生模型。共用图像和资源生命周期见[共用界面](../common/shared-ui.md)。[界面来源](../../assets/reference/battle-hud/current-panel-source-manifest.json) · [浮字来源](../../assets/reference/battle-hud/damage-ui-native-source-manifest.json) · [角色绑定](../../assets/reference/battle-animation/player-model-prefab-source-manifest.json)
- 剧情战斗通过调用方的节点管理器注册原始面板上的剧情目标，随面板启用与关闭注册、注销；开战引导指向实际准备界面的按钮，全局剧情遮罩在地图窗口暂时隐藏期间继续保留。[当前节点绑定来源](../../assets/reference/battle-hud/current-story-nodes-source-manifest.json)
- 首领只显示顶部血条及其头像，保留单位状态图标。分层持久护盾读取实际状态。行动动画先显示本次行动时间，切换后显示下次时间。
- 倍速档位、提示及可用条件沿官方玩法规则。成功切换时保存已点击及历史最高实际倍率，解锁更高倍率重新提示。[倍速来源](../../assets/reference/battle-hud/current-speed-settings-source-manifest.json)
- 普通存档按普通位面处理。洛天依主题继续沿原类型筛选与概率，既有提示文本取固定来源的官方简中条目。[主题 NPC 原生实现](../../assets/reference/battle-animation/theme-ui-runtime-source-manifest.json) · [当前角色预制体](../../assets/reference/current-theme-npc-prefab-source-manifest.json) · [提示文本来源](../../assets/reference/battle-animation/current-theme-npc-texts-source-manifest.json)
- 位移保留原生路径、逐段计时、碰撞和恢复，由同一演出时钟驱动。EC 视图承接当前原生配置的技能、命中、伤害和状态演出。
- 已安装的移动特效图按[当前移动特效来源](../../assets/reference/battle-animation/current-movement-effects-source-manifest.json)同步十个已有技能与行动图及实际材质、纹理、着色器依赖，保留原嵌套序列和资源身份；未使用的技能图不随本批转换。
- 既有地面烟尘与波纹图按[当前地面特效来源](../../assets/reference/battle-animation/current-ground-effects-source-manifest.json)维护完整原生图和实际依赖，按官方地址及对象编号区分同名根节点；复用已安装当前纹理和对应 Windows 着色器，保留目录、GUID 与格式，触发规则分别维护来源。
- 既有角色材质属性的启用状态、渲染器及外观对象路径按[当前材质绑定来源](../../assets/reference/battle-animation/current-actor-material-bindings-source-manifest.json)维护，沿实际原生对象层级核对，保留原角色范围、空引用和资源格式；材质载荷与外观运行模块分别维护来源。
- 既有角色的延迟显示对象路径按[当前显示配置来源](../../assets/reference/battle-scenes/current-character-visibility-source-manifest.json)从实际注册的角色视图及原生层级读取，保留原条目、数组顺序、空引用与加载身份；配置来源与其完整模型、阴影及显示时序分别维护。
- 已安装的三个施法特效图按[当前施法图来源](../../assets/reference/battle-animation/current-cast-graphs-source-manifest.json)维护完整原生图及实际依赖，保留原目录条目、路径和 GUID；内容与格式一致的载荷保留原字节，运行时代码及音频路由分别维护来源。
- 已安装的三组轨迹图按[当前轨迹图来源](../../assets/reference/battle-animation/current-track-graphs-source-manifest.json)维护完整原生序列、曲线及已有依赖，保留原路径、GUID 与格式；相同载荷保留原字节，不扩展未使用轨迹。
- 既有独立状态演出图的[材质效果](../../assets/reference/battle-animation/current-status-materials-source-manifest.json)、[骨骼附着](../../assets/reference/battle-animation/current-status-spine-followers-source-manifest.json)及[动画暂停](../../assets/reference/battle-animation/current-status-animations-source-manifest.json)按当前完整原生图维护，保留已有条目、加载身份及相同格式；状态实体、运行时代码和角色渲染器分别维护来源。
- 既有环绕状态演出图按[当前环绕图来源](../../assets/reference/battle-animation/current-status-orbits-source-manifest.json)维护完整原生图与实际引用；仅补齐这些已有图需要且与已用格式一致的网格依赖，保留原目录条目、路径和 GUID，状态实体及运行时代码分别维护来源。
- 既有冻结演出图按[当前冻结图来源](../../assets/reference/battle-animation/current-status-frozen-source-manifest.json)维护完整原生引用，仅补齐原图所需且与已用格式一致的网格和动画帧，保留原目录条目、路径及 GUID。
- 既有普通死亡与开场死亡图按[当前死亡图来源](../../assets/reference/battle-animation/current-character-death-graphs-source-manifest.json)维护；三个已有角色的启用条件和可空图引用取自[当前角色视图](../../assets/reference/battle-animation/current-character-death-views-source-manifest.json)，保留原角色范围、加载路径与数据格式。
- 初始剧情录像将官方实体通知接入同一角色、技能、命中、伤害、状态、移动、镜头、行动时间轴及战场几何模块；只读取录像结果，不重新结算战斗。共用 NPC 模型保留原始 Mecanim、完整延迟动画、应用控制器和材质属性绑定。[NPC 控制器来源](../../assets/reference/battle-animation/npc-mecanim-source-manifest.json)
- 逻辑与表现的技能来源各自核验。纯属性秘法保存技能对应的培养分组、等级和默认值，显式零值继续生效。带技能或状态图的秘法可以独立迁移培养属性，保留原图。技能包按声明的实体绑定加载并检查完整引用与来源。共享技能及召唤物的记录按各自来源维护。[官方来源](../../assets/reference/SOURCES.md)
- 共享伤害实体存在不同迁移载荷时，按施加技能标识选择明确登记的原生绑定并分别维护对象池；同一实体与同一技能的重复登记仍报错。

既有战斗音乐节点与事件配置按[当前音乐资源来源](../../assets/reference/battle-animation/current-bgm-scene-assets-source-manifest.json)替换，目录中的场景选择及资源路径保持既有范围，音乐切换与主题条件使用当前官方表值；沿用原生音乐子节点的提取边界和既有 Wwise 绑定，不附带转换未用场景或配置。

既有怪物头像按[当前头像来源](../../assets/reference/battle-hud/current-monster-portraits-source-manifest.json)维护原生 Sprite、图集与纹理引用，保留 PNG 格式和目录中的图标编号；像素一致时保留原载荷，不扩展未使用头像。

技能内嵌补充头像、状态图头像与 NPC 技能贴图按[当前补充位图来源](../../assets/reference/battle-animation/current-remaining-combat-png-inputs-source-manifest.json)维护；完整原始资源包、流式纹理输入及 PNG 像素均一致时，保留原载荷、GUID 和导入配置，其他角色与技能配置继续按各自来源维护。

既有主角、怪物和伙伴的战斗阴影按固定来源 `911_156995` 核对完整原生子树与目录配置，保留原有资源路径、GUID 和骨骼绑定；官方 Sprite 与纹理本体一致时复用已核实的转换结果。[默认阴影来源](../../assets/reference/battle-animation/current-characters-shadows-source-manifest.json) · [怪物阴影来源](../../assets/reference/battle-animation/current-monsters-shadows-source-manifest.json) · [伙伴阴影来源](../../assets/reference/battle-animation/current-partners-shadows-source-manifest.json)

既有地块实体及其状态资源按[当前地块资源来源](../../assets/reference/battle-animation/current-grid-entity-assets-source-manifest.json)维护；当前状态的播放配置使用原生子节点中的 EC 视图，保留已有目录范围、路径、GUID 与共用播放图绑定；[原生结构记录](../../assets/reference/battle-animation/current-grid-item-source-trees-source-manifest.json)同步相同来源。跨模块引用的持续火焰图见[当前火焰图来源](../../assets/reference/battle-animation/current-status-burn-assets-source-manifest.json)。

附加状态目录按[当前附加状态来源](../../assets/reference/battle-animation/current-additional-status-assets-source-manifest.json)使用完整原生 EC 视图及托管引用，保留原生空播放槽；注册、堆叠、禁用、释放及存档恢复共用正式状态模块。

暗影状态按[当前暗影状态来源](../../assets/reference/battle-animation/current-dark-status-assets-source-manifest.json)绑定完整原生 EC 视图及已有特效图，计数、禁用恢复、骨骼附着与存档恢复共用正式状态播放器；保留既有资源范围、路径及 GUID。

既有伙伴血条按[当前血条来源](../../assets/reference/battle-animation/current-partner-native-hp-bars-source-manifest.json)维护完整原生子树、阵营效果和父级锁定关系，保留目录中的伙伴范围。

全局音乐节点和所有已选场景共用的默认监听节点按[当前监听来源](../../assets/reference/battle-animation/current-listener-nodes-source-manifest.json)绑定；保留独立／默认监听设置、相机局部位置和原有挂载关系，监听目录同步当前来源版本。

一转已有状态的当前层级复用正式 EC 状态视图，保留原节点身份和已用依赖；浮空动画使用真实角色控制器，骨骼跟随特效接入角色原生骨骼。目录按条目标记已迁移视图的来源，未迁移条目继续保留原来源。[当前状态层级来源](../../assets/reference/battle-animation/current-first-promotion-status-view-hierarchies-source-manifest.json)

既有浮空连击演出预制体的完整原生对象与当前来源一致，按[浮空演出来源](../../assets/reference/battle-animation/current-air-combo-playable-source-manifest.json)保留既有资源身份；状态预制体分别维护来源。

既有浮空及恢复状态预制体采用当前原生层级，依赖与资源身份按[浮空状态来源](../../assets/reference/battle-animation/current-air-combo-status-views-source-manifest.json)维护。

既有职业状态预制体按[当前职业状态来源](../../assets/reference/battle-animation/current-profession-status-view-source-manifest.json)保留原生层级、依赖和资源身份。

护盾耗尽表现使用当前原生事件视图时，旧组件停止订阅重复的播放回调；余量判定、替换播放和释放时是否停止沿官方事件及处理器配置执行。[护盾状态视图来源](../../assets/reference/battle-animation/current-first-promotion-shield-status-views-source-manifest.json)

状态的原生特效引用移到独立图时，只补齐已有状态所需的当前图，保留原共享图及其他引用；材质、网格和脚本绑定按实际对象及现有来源逐项匹配。[状态引用迁移来源](../../assets/reference/battle-animation/current-first-promotion-rebound-status-view-source-manifest.json)

### 检查点

- 逻辑已结束而演出交接未完成的检查点，恢复后首个未暂停更新先交战报再交完成，不重复规则步骤。普通战斗仍等待最后演出结束。
- 日常副本、混沌中退正常部分结算，竞技场主动退出判负；细则见[副本](../travel-notes/dungeons.md)、[每周挑战](../travel-notes/weekly-challenges.md)及[竞技场](../travel-notes/arena.md)。幻想阶梯隐藏时仍执行真实后台规则，不向停用模型发送新演出，返回按当前检查点刷新。
- 按全新游戏制作，不新增旧存档兼容规则。重放已结算的步骤只读取回执并返回独立的事件副本。继续战斗的状态及回执应与未中断的战斗一致。部分消耗的护盾恢复后应保留剩余值，下一次受击分别核对护盾吸收量和生命损失。专属地图等级、奖励和回滚归对应页面。

## 原生战斗声音

沿原声音事件及角色保存的音量设置播放，静音验证仍检查事件和播放状态。音频包统一使用固定官方来源，保留原包名、语言映射与加载顺序；发布前校验当前来源清单覆盖整个目录，并核验载荷。新增技能音效共用事件标识、动作顺序、共享路由与媒体依赖核对。[音频包来源](../../assets/reference/battle-animation/current-all-sound-packages-source-manifest.json)

## 待确认规则

地块召唤 17001 的非零额外偏移坐标系仍待确认，不套用其他召唤的落点假设。

## 验证范围

一般战斗的开战、移动、暂停、施法、受击、状态动作和模型切换已核验部分编辑器流程。完整换装、过渡帧混合和 Windows Player 流程按所属玩法及职业页继续核验。[工程验证](../common/unity-project.md#验证约定)

一转已有特效按[当前转换来源](../../assets/reference/battle-animation/current-first-promotion-existing-playables-source-manifest.json)复用原生导出与项目既有适配，保留粒子坐标、贴图动画、节点和脚本绑定。格式及完整载荷相同的条目保留原字节，加载目录与路径不变；引用或格式尚未确认的条目继续沿独立来源迁移。

已有特效改用当前切片图时，粒子尺寸曲线、网格与切片引用按[同一当前转换来源](../../assets/reference/battle-animation/current-first-promotion-sprite-playables-source-manifest.json)配套更新，保留节点及脚本身份，切片纹理复用已迁移资源；仅补齐这些已有特效实际需要的依赖。

已有特效的裁切纹理与配套材质按[当前实际依赖](../../assets/reference/battle-animation/current-first-promotion-remaining-playables-source-manifest.json)一起接入；只保留这些特效引用到的依赖，复用既有 Windows 着色器。无独立包标签的空中连击图从浮空状态的原生引用绑定，不按同名对象推测来源。

已有特效的动画和控制器按[当前实际引用](../../assets/reference/battle-animation/current-first-promotion-typed-assets-source-manifest.json)绑定，沿状态机找到实际动画；导出时重名文件编号变化不改变项目原有资源路径。

既有怪物外观目录按[当前外观选择来源](../../assets/reference/battle-animation/current-monster-appearance-catalog-source-manifest.json)对应当前原生预制体的渲染节点、材质属性节点、启用状态、骨骼及图集；保留低清默认值与直接网格复制分支。贴图目录、加载器、外观管理器及材质须具备完整当前输出凭据，材质对应实际原生对象；不扩展怪物范围，内容和格式一致时保留既有目录。

既有技能内嵌 3205 Mecanim 资料按[当前资源目录来源](../../assets/reference/battle-animation/current-embedded-mecanim-catalogs-source-manifest.json)核对原生启用层级、所选节点、渲染器、骨骼、动画器与完整控制器图，材质参数及实际贴图／着色器引用沿当前来源对应。低清加载器和材质使用同一占位对象，动态贴图路径沿当前完整输出凭据核对；资料中的读取兼容标签与历史预制体凭据保留，实际当前来源单独维护，不扩展未使用内容。

Windows 原生音频引擎与 DSP 沿[当前平台 SDK 来源](../../assets/reference/battle-animation/current-wwise-windows-sdk-source-manifest.json)维护：固定来源 APK 的实际 SDK 版本与厂商 Windows 包对应，各现有二进制及导入配置保持一致。平台 DLL 保留独立厂商来源、Profile／Release／DSP 的加载分工与既有 ABI 适配；游戏设置、音频包、媒体及路由各自维护当前来源。

原生音频的全局与 Windows 初始化设置按[当前启动包设置来源](../../assets/reference/battle-animation/current-wwise-windows-settings-source-manifest.json)对应 Launch 包的实际 WwiseGlobal 资源。保留 Windows 平台投影、原生用户／高级／通信参数、属性列表和 SDK 脚本绑定；内容与格式一致时沿用载荷，不接入未使用的平台资源。

既有魔神结算 3803 RT 怪物清单与目录按[当前来源](../../assets/reference/battle-animation/current-rt-monster-catalogs-source-manifest.json)核对完整骨骼包、渲染参数、变换、动画、材质、贴图及网格副本引用；运行读取所用历史标签独立于真实当前输入保留，素材内容与格式一致时直接沿用，不扩大怪物资源范围。
