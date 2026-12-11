# 职业、晋升与自由转职

[总索引](../README.md)

状态：未完成

## 功能简介

维护职业、晋升及自由转职；技能详见[技能目录](skills.md)。

职业条目原有红点根图及五个节点按[当前图配置来源](../../assets/reference/profession-ui/current-profession-tip-graphs-source-manifest.json)重新接入完整官方字段，节点按根图的实际有序引用选择，保留端口连接、本地脚本与托管类型映射、空值表示及 GUID；字段格式一致时直接替换，条件实现与界面入口分别维护。

职业界面原有属性／词条和 Wiki 配置按[当前表来源](../../assets/reference/profession-ui/current-property-wiki-tables-source-manifest.json)从完整官方 Luban 载荷重新解码，只接入原有表项，保持 JSON 字段格式、资源身份及客户端中国区域选择；同格式直接替换，图标资源和界面逻辑分别维护。

职业属性图标的原加载目录按[当前图标目录来源](../../assets/reference/profession-ui/current-property-image-catalog-source-manifest.json)重建原有地址，逐项对应当前官方 GUID 和完整原生 Sprite，保持条目顺序、本地资源身份及目录格式；同格式直接替换，不新增未使用图标。

既有男女角色骨骼包按[当前骨骼来源](../../assets/reference/profession-ui/current-player-skeleton-packets-source-manifest.json)替换完整骨骼、图集区域及原有动作范围，保留本地资源路径和 GUID。官方当前分段动画中已不存在的 `home/eat_03` 不保留旧载荷，其余新版未使用动作不主动接入。杯子骨骼增加的缩放与剪切物理参数由共用独立解算器处理；格式变化的 Unity 导入、全部既有动画采样、皮肤初始化、物理及身体网格渲染见[格式接入凭据](../../assets/reference/profession-ui/current-player-skeleton-format-source-manifest.json)。完整角色装配、界面和存档流程分别维护。

男女骨骼的原有元数据、骨骼载体、分段动画配置和资源目录按[当前角色资源来源](../../assets/reference/profession-ui/current-character-resources-source-manifest.json)重新生成完整官方字段，骨骼载体关联已迁移的当前数据包；保留分段字符串池、动画内容 GUID、未分段声明顺序、本地字段格式和资源身份，只替换原有资源范围。

角色纹理原加载目录按[当前页面来源](../../assets/reference/profession-ui/current-character-texture-catalog-source-manifest.json)保留已有页面，高清主纹理、染色纹理和占位图分别取当前原生加载器的实际引用。新版男女 `map` 页面及其占位图各自独立，原共用绑定拆为对应的四份完整当前纹理；只转换这些原已使用页面，保留其他共用素材、目录字段格式及原目录 GUID，同格式直接替换。

职业界面原音效目录按[当前事件绑定](../../assets/reference/profession-ui/current-audio-catalog-source-manifest.json)关联当前已接入的原生播放图及 PCM 素材，保留事件顺序、AudioClip 引用、目录字段格式和 GUID；同格式直接替换，不新增音效。

既有界面音效按[当前音频来源](../../assets/reference/current-standalone-ui-audio-source-manifest.json)保留 GUID 与导入格式，媒体位置及增益取自当前原生播放图；共用处理约定见[官方来源](../../assets/reference/SOURCES.md)。

职业界面已有的等级提示与选中循环片段按[当前原生片段](../../assets/reference/current-existing-ui-clip-weights-source-manifest.json)维护完整曲线权重，沿用原有字段格式、播放参数与资源身份。

职业详情中既有共用按钮的空闲片段按[当前空闲动画来源](../../assets/reference/current-existing-common-normal-clips-source-manifest.json)同步完整曲线、绑定和循环配置；保留原有片段格式、对象编号、GUID 与加载路径。

职业页签的既有动画覆盖控制器按[当前覆盖来源](../../assets/reference/current-tab-override-controllers-source-manifest.json)维护，片段键的对象身份沿[素材共用约定](../asset-management.md#目录与版本管理)。

职业面板既有显示片段按[当前完整导出来源](../../assets/reference/current-remaining-ui-clip-projections-source-manifest.json)同步官方曲线和实际 Image 属性名，脚本引用绑定现有 UI 包；保留播放模式、序列化格式和资源身份。

既有星级闪烁控制器按[当前完整控制器来源](../../assets/reference/current-remaining-flat-controllers-source-manifest.json)维护状态、参数、过渡及实际片段引用；完整导出字段相同且仅片段 GUID 映射不同时沿用原文件与资源身份。

原立绘拍摄配置按[当前拍摄来源](../../assets/reference/profession-ui/current-portrait-settings-source-manifest.json)维护完整官方尺寸、镜头、偏移、粒子、深度缓冲、外观权重与排除项，默认、加载和禁用图片绑定当前实际 Sprite；保留本地脚本、字段格式、对象编号及 GUID，同格式直接替换。

既有职业立绘 PNG 按[当前立绘来源](../../assets/reference/profession-ui/current-existing-portrait-pngs-source-manifest.json)核对原始图片身份、像素、枢轴、边框及 PPU；与当前来源一致时保留原载荷、路径和资源引用。角色目录的其他字段分别维护来源。

职业信息、角色技能与战斗技能栏共用项目固定来源的技能图标，保留原始 Sprite 网格、UV、图集采样和 mip 数据；技能品质取自固定来源配置，品质框共用当前原生 Sprite 和完整图集，保留官方浮点裁剪范围及留白。职业信息的装备类型图标沿同一来源迁移。见[职业图标来源](../../assets/reference/profession-ui/skill-icons-source-manifest.json)及[战斗与角色绑定](../../assets/reference/battle-animation/skill-icons-source-manifest.json)和[品质框来源](../../assets/reference/battle-hud/skill-quality-source-manifest.json)。

既有武器高、低清原生贴图使用固定来源，保留原有 GUID、加载路径、对象编号及纹理格式；来源见[武器贴图绑定](../../assets/reference/battle-animation/current-weapon-texture-assets-source-manifest.json)与[重新分包条目的补充绑定](../../assets/reference/battle-animation/current-weapon-relocated-textures-source-manifest.json)。此范围仅覆盖已接入的贴图，不表示武器骨骼、动画或其他外观资源已全部替换。

武器预制体目录中已有的独立贴图另见[预制体贴图绑定](../../assets/reference/current-weapon-prefab-textures-source-manifest.json)。同格式沿用既有容器、路径和 GUID；无独立地址的共享依赖按实际原生对象恢复，当前材质引用的线上载荷优先于 APK 保留副本，不扩展贴图范围。

现有武器 Sprite 的原生网格、图集 UV、枢轴和实际纹理依赖见[Sprite 绑定](../../assets/reference/current-weapon-sprites-source-manifest.json)。仍被既有 Sprite 引用的 APK 单图与线上分帧图片分别管理，避免共用 GUID 覆盖不同载荷。

武器原生加载器及高清资源绑定中的已有材质，完整字段与当前固定来源一致时直接沿用现有文件；实际纹理、着色器引用须同时匹配当前对象身份。范围见[武器材质绑定](../../assets/reference/current-weapon-materials-source-manifest.json)。预制体内既有特效材质见[特效材质绑定](../../assets/reference/current-weapon-effect-materials-source-manifest.json)，数值按原生字段类型比较并保留原材质写法，贴图来源沿当前实际引用选择；这些绑定不代表预制体层级已全部迁移。

图集材质索引与高、低清加载器保留原有载体及 GUID，顺序和映射取自当前原生配置，见[图集与加载器绑定](../../assets/reference/current-weapon-loader-assets-source-manifest.json)。占位纹理必须与材质使用同一 Unity 对象；新增映射仅引用已安装的当前资源。 职业界面独立副本按[职业图集与高清加载器来源](../../assets/reference/profession-ui/current-weapon-loaders-source-manifest.json)维护同一原生顺序，保留已有独立材质及占位纹理引用；仅补齐当前映射所需的既有资源，不扩展实际高清贴图加载范围。

现有武器预制体和完整层级记录取自当前原生对象，见[预制体与层级绑定](../../assets/reference/current-weapon-prefabs-source-manifest.json)。保留加载路径、GUID、根对象编号以及已有绘制端点；节点、粒子和原生字段沿官方配置更新，标准依赖复用项目已迁移资源，G_073 的显式低清加载器沿当前映射绑定。同格式替换不扩展预制体范围。

共享武器模型保留现有数据容器、资源路径和 GUID，完整骨骼及图集区域取自固定来源；图集代理按官方 GUID 解析实际图集，载体显式登记数据来源版本。武器未混合采样通过共用骨骼和插槽模块执行附件切换与绘制顺序。范围及变化依赖的运行验证见[共享模型来源](../../assets/reference/current-weapon-shared-model-source-manifest.json)，新增未用贴图和预制体不随此绑定导入。

既有武器独立网格沿当前预制体的实际引用取自固定来源，保留加载路径、GUID 和 Unity 序列化布局；同格式直接替换，导出重命名及共享依赖拆分按实际消费者处理。范围见[武器网格来源](../../assets/reference/current-weapon-meshes-source-manifest.json)及其[剩余条目补充绑定](../../assets/reference/current-weapon-mesh-completion-source-manifest.json)，各类依赖仍由所属来源凭据分别限定。

职业角色的主纹理、染色纹理及武器占位纹理沿用安装时的序列化布局并接入当前来源，具体范围见[职业纹理绑定](../../assets/reference/current-version-layout-texture-assets-source-manifest.json)。

既有角色场景动画片段使用当前来源，保留原有 GUID、加载路径、序列化格式及官方循环标志；见[动画片段来源](../../assets/reference/battle-animation/current-native-animations-source-manifest.json)。片段来源绑定不表示角色骨骼、控制器和所有演出已全部迁移。

既有角色控制器片段的补充绑定见[共用动画来源](../../assets/reference/battle-animation/current-common-animations-source-manifest.json)与[模板动画来源](../../assets/reference/battle-animation/current-template-animations-source-manifest.json)，范围以其输出记录为准。

既有角色战斗控制器按当前原生来源绑定，保留对象 GUID、序列化布局及既有片段加载入口；见[角色控制器来源](../../assets/reference/battle-animation/current-game-controllers-source-manifest.json)。

[既有动画命名与控制器目录](../../assets/reference/battle-animation/current-appearance-animation-catalogs-source-manifest.json)逐项对应当前原生命名规则及官方控制器地址；保留规则顺序、占位参数、目录引用和资源身份。内容与格式一致时沿用现有载荷，角色动作的实际执行继续由所属流程维护。

## 自定义实现

自由转职生成三组方案后取消不消耗转职石，最终确认才扣：免费方案零个、非免费一个。免费间隔沿原 168 小时，生成免费方案时推进，放弃不重置；费用、方案、职业和奖励同笔保存。

职业动画沿[免费原生迁移方案](character-creation.md#spine-迁移决策)。

既有职业与战斗武器高、低清资源目录按[当前目录来源](../../assets/reference/current-weapon-resource-catalogs-source-manifest.json)维护：加载器地址及 GUID 对应当前官方配置，每个已接入贴图的直接引用或动态 Resources 地址均对应实际当前原生对象和完整输出凭据。外观管理器的 UI 染色着色器与默认骨骼材质沿相同来源核对；保留目录顺序与尚未绑定的贴图范围。

已有场景动作目录按[当前动作目录来源](../../assets/reference/battle-animation/current-scene-motion-catalog-source-manifest.json)逐项对应男女模型的实际原生动画片段与完整当前输出凭据。保留既有性别、动作名称、顺序和片段引用；动画载荷沿各自来源维护，不主动扩展新动作。
