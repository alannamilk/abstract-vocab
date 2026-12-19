"""
Cognitive Linguistics Morpheme & Geometric Image-Schema Knowledge Base.
Maps prefixes (vector directions), roots (physical core actions), suffixes (ontological categories),
and phonesthemes (atomic sound-symbolism) into unified abstract Meta-Senses, Logic Formulas,
16 Dynamic Geometric Schemas, and Cross-Domain Metaphors.
"""

from __future__ import annotations
from typing import Dict, List, Tuple, Any
import re

# 16 Canonical Dynamic Geometric Schemas
SCHEMAS: Dict[str, Dict[str, str]] = {
    "CONVERGE": {
        "name": "向心收敛图式",
        "symbol": "lim → ●",
        "geometry": "多条独立矢量轨迹向同一中心奇点收束耦合",
        "metaphor": "数学渐近线收敛 / 引力场坍缩聚变：离散个体在共同吸引子作用下合流为一",
    },
    "DIVERGE": {
        "name": "离心耗散图式",
        "symbol": "● ⇢  dispersion",
        "geometry": "单一源点向外多维分岔、解耦或剥离扩散",
        "metaphor": "棱镜光谱色散 / 热力学熵增扩散：原本聚合的整体沿不同维度拆解分流",
    },
    "PIERCE": {
        "name": "破界贯穿图式",
        "symbol": "─╢ ══▶ ╟─",
        "geometry": "高能矢量横穿介质边界或障碍层，从一侧直透另一侧",
        "metaphor": "量子隧穿效应 / 超平面穿透：不绕行而直接贯穿全域介质或完成跨态转换",
    },
    "EXTRACT": {
        "name": "破界抽离图式",
        "symbol": "[ ● ] ══▶ ●",
        "geometry": "外加牵引力从封闭容器内部逆阻力析出核心粒子",
        "metaphor": "化学萃取蒸馏 / 主成分降维提取（PCA）：剥离冗余外壳，把内核硬拽出来",
    },
    "SUPPRESS": {
        "name": "法向压制图式",
        "symbol": "▼ ──┬──",
        "geometry": "上方高势能场向下施加法向压强，将上涌扰动钳位在基准线之下",
        "metaphor": "阻尼减振器 / 负反馈钳位电路：把试图冒头或失控的能量按回底层边界",
    },
    "ELEVATE": {
        "name": "能级跃迁图式",
        "symbol": "▲ 阶跃突破",
        "geometry": "状态量突破原有水平阈值，向更高维度或高势能态跃升",
        "metaphor": "电子受激能级跃迁 / 第二宇宙速度逃逸：超越常规基线，实现量级放大",
    },
    "INJECT": {
        "name": "势阱注入图式",
        "symbol": "══▶ [ ● ]",
        "geometry": "外部矢量或结构向内穿透边界，嵌入系统内核并改写内部状态",
        "metaphor": "软件依赖注入（DI）/ 离子掺杂赋能：将外部能量或属性内化进载体之中",
    },
    "OPPOSE": {
        "name": "对冲博弈图式",
        "symbol": "──▶ ╫ ◀──",
        "geometry": "两个等量反向矢量在接触面上正面对抗，形成高张力驻波",
        "metaphor": "牛顿第三定律反作用力 / 正反命题辩证对冲：逆势阻截或镜像反转",
    },
    "CYCLE": {
        "name": "闭环递归图式",
        "symbol": "↻ f(f(x))",
        "geometry": "输出状态沿闭合回路折返输入端，形成周期往复或迭代强化",
        "metaphor": "递归函数自调用 / 谐振腔回授闭环：回到原点重塑，或在循环中再生响应",
    },
    "BOUNDARY": {
        "name": "拓扑围栏图式",
        "symbol": "⊂ [ Ω ] ⊃",
        "geometry": "在连续空间划定闭合超曲面，严格界定集合的包含与排斥边界",
        "metaphor": "集合论补集 Ω\\A / 沙箱隔离边界：定义“到此为止”的禁区、终局或纯粹补集",
    },
    "BRIDGE": {
        "name": "张量耦合图式",
        "symbol": "● ═══ ●",
        "geometry": "在两个分离节点间建立定向趋近与强绑定连接通道",
        "metaphor": "共价键电子云重叠 / 图论无向边桥接：消除隔阂，让孤立单元协同共振",
    },
    "DUAL": {
        "name": "双稳态叠加图式",
        "symbol": "⟨ψ₁ | ψ₂⟩",
        "geometry": "系统同时受左右对称双吸引子牵引，处于并列、等距或叠加态",
        "metaphor": "量子叠加态 / 李雅普诺夫双稳态鞍点：两侧皆通、平行对照或对称均衡",
    },
    "FRACTURE": {
        "name": "奇点断裂图式",
        "symbol": "── ⚡ ──",
        "geometry": "连续结构在局部高应力奇点处发生离散崩裂或切面分割",
        "metaphor": "材料脆性解理断裂 / 拓扑切分超平面：打破原有连续性，切出清晰断面",
    },
    "ANCHOR": {
        "name": "不动点锚定图式",
        "symbol": "⚓ f(x) = x",
        "geometry": "在外部流场剧烈扰动下，核心坐标锁定在相空间不动点上",
        "metaphor": "巴拿赫不动点定理 / 陀螺仪定轴惯性：抵抗时间与外力冲刷，维持结构恒定",
    },
    "FLOW": {
        "name": "连续场输运图式",
        "symbol": "≈≈≈▶ ∇φ",
        "geometry": "能量、物质或状态沿势能梯度方向无阻连续滑移与弥散",
        "metaphor": "流体力学层流场 / 梯度下降轨迹：顺应结构惯性自然演化、流转或蔓延",
    },
    "RADIATE": {
        "name": "信源显影图式",
        "symbol": "☀ ──▶ Signal",
        "geometry": "中心波源向外发射高信噪比波束，使隐匿结构在观测平面清晰显影",
        "metaphor": "点光源全向辐射 / 频谱特征显影：把内部信息编码投射到外部可观测空间",
    },
}

# Prefix spatial vectors: (canonical_prefix, variants, vector_symbol, spatial_gloss, preferred_schema)
PREFIX_VECTORS: List[Tuple[str, List[str], str, str, str]] = [
    ("con-", ["con", "com", "col", "cor", "co"], "→●←", "多向聚拢/共同耦合", "CONVERGE"),
    ("syn-", ["syn", "sym", "syl"], "⊕", "同步同构/协同叠加", "CONVERGE"),
    ("dis-", ["dis", "dif", "di"], "←●→", "离心拆解/否定剥离", "DIVERGE"),
    ("se-", ["se"], "⊘→", "切离主干/孤立分流", "DIVERGE"),
    ("ex-", ["ex", "ec", "ef"], "[●]→", "向外穿出/抽离析出", "EXTRACT"),
    ("ab-", ["ab", "abs"], "●⇢", "偏离源点/逆向脱钩", "EXTRACT"),
    ("de-", ["de"], "↓/⊖", "向下沉降/逆向剥除/彻底到底", "SUPPRESS"),
    ("sub-", ["sub", "suc", "suf", "sug", "sup", "sus"], "▼_", "潜于基准线之下/自下承托", "SUPPRESS"),
    ("under-", ["under"], "▼_", "低于阈值/底层潜伏", "SUPPRESS"),
    ("super-", ["super", "sur", "supra"], "▲‾", "凌驾基准面之上/超额溢出", "ELEVATE"),
    ("over-", ["over"], "↷▲", "越过顶点阈值/全域覆盖", "ELEVATE"),
    ("out-", ["out"], "══▶!", "向外超越边界/胜出", "ELEVATE"),
    ("hyper-", ["hyper"], "▲++", "高维超界/过度激发", "ELEVATE"),
    ("trans-", ["trans", "tra"], "─╢▶╟─", "横跨界面/跨态变换", "PIERCE"),
    ("per-", ["per"], "══▶", "从头至尾贯穿全域/彻底渗透", "PIERCE"),
    ("dia-", ["dia"], "╱●╱", "沿对角线穿透两端/交互穿行", "PIERCE"),
    ("inter-", ["inter", "intel"], "●↔●", "跨节点区间耦合/双向交互", "BRIDGE"),
    ("ad-", ["ad", "ac", "af", "ag", "al", "an", "ap", "ar", "as", "at"], "→|", "定向趋近目标并建立绑定", "BRIDGE"),
    ("contra-", ["contra", "contro", "counter"], "▶╫◀", "反向对冲/镜像抗衡", "OPPOSE"),
    ("anti-", ["anti", "ant"], "◀╫▶", "极性相斥/逆向阻断", "OPPOSE"),
    ("ob-", ["ob", "oc", "of", "op"], "→■", "迎面顶住/反向阻截或施压", "OPPOSE"),
    ("re-", ["re"], "↻", "折返原点/周期重构/反向回弹", "CYCLE"),
    ("retro-", ["retro"], "↩", "沿时间轴向后回溯", "CYCLE"),
    ("ambi-", ["ambi", "amphi"], "⟨⇄⟩", "双侧环绕/双极并存叠加", "DUAL"),
    ("bi-", ["bi", "bin"], "×2", "二元对称分叉", "DUAL"),
    ("equi-", ["equi", "equ"], "＝", "势能均等/对称平衡", "DUAL"),
    ("para-", ["para"], "∥", "平行伴随/近旁越界参照", "DUAL"),
    ("circum-", ["circum", "circu"], "◯", "环绕包络闭合场", "BOUNDARY"),
    ("in-(入)", ["in", "im", "en", "em", "intro", "intra"], "→[●]", "向内注入/置入场域赋能", "INJECT"),
    ("in-(否)", ["un", "non", "in", "im", "il", "ir", "ig"], "¬", "逻辑取反/划出补集禁区", "BOUNDARY"),
    ("pre-", ["pre", "pro", "fore"], "↦t₀", "时空坐标前移/向前推进投射", "FLOW"),
    ("post-", ["post"], "t₀↦", "时空坐标后置/延后演进", "FLOW"),
    ("tele-", ["tele"], "●⋯⋯▶●", "跨远距空间无损映射", "RADIATE"),
    ("auto-", ["auto"], "↻self", "自指闭环驱动", "CYCLE"),
    ("mono-", ["mono", "uni"], "1●", "单极收敛唯一态", "ANCHOR"),
    ("multi-", ["multi", "poly"], "∑●", "多维并发簇聚", "CONVERGE"),
    ("micro-", ["micro", "mini"], "ε→0", "微尺度精细局域", "EXTRACT"),
    ("macro-", ["macro", "mega", "magn"], "Ω→∞", "宏尺度全局场", "ELEVATE"),
]

# High-leverage Core Roots: root_key -> (variants, physical_action_gloss, default_schema)
CORE_ROOTS: Dict[str, Tuple[List[str], str, str]] = {
    "tract": (["tract", "treat", "train"], "牵引矢量【强力拉扯/拖拽】", "EXTRACT"),
    "press": (["press", "prim", "prin"], "法向施压【按压/挤压】", "SUPPRESS"),
    "spect": (["spect", "spic", "spec", "scop"], "视线投射【聚焦审视/观测】", "RADIATE"),
    "vert": (["vert", "vers", "verg", "vorc"], "旋转轴变换【翻转/转向】", "CYCLE"),
    "fer": (["fer", "lat"], "定向承载输运【携带/转移/产生】", "FLOW"),
    "mit": (["mit", "miss", "mis"], "脉冲发射【投送/释放出去】", "RADIATE"),
    "pos": (["pos", "pon", "pound", "post"], "空间坐标落位【放置/设定姿态】", "ANCHOR"),
    "duc": (["duc", "duct", "duit"], "通道定向导引【牵引流向】", "FLOW"),
    "clud": (["clud", "clus", "clos", "claus"], "拓扑边界闭合【关锁/圈定】", "BOUNDARY"),
    "scrib": (["scrib", "script", "scriv"], "刻痕持久化编码【刻写/记录】", "ANCHOR"),
    "struct": (["struct", "stru"], "层级拓扑搭建【构建/堆叠组织】", "CONVERGE"),
    "tend": (["tend", "tens", "tent", "ton"], "弹性张力延展【朝目标拉伸/绷紧】", "BRIDGE"),
    "ced": (["ced", "ceed", "cess", "ceas"], "轨道位移步进【行走/退让/行进】", "FLOW"),
    "sta": (["sta", "sist", "stitut", "stat", "stin", "stab"], "重力平衡伫立【站稳/锚定不移】", "ANCHOR"),
    "cap": (["cap", "capt", "cept", "ceiv", "ceit", "cip", "cup"], "势阱捕获抓取【拿取/容纳接收】", "INJECT"),
    "ag": (["act", "ag", "ig"], "矢量驱动施力【行动/驱使指向】", "FLOW"),
    "fac": (["fac", "fact", "fect", "fic", "feit", "fy"], "做功塑形转化【制造/施加影响】", "INJECT"),
    "ject": (["ject", "jac", "jet"], "弹道抛射矢量【投掷/喷射】", "PIERCE"),
    "pend": (["pend", "pens", "pond", "pois"], "引力悬垂衡量【悬挂/称重/权衡代价】", "ANCHOR"),
    "flu": (["flu", "flux", "fluct", "float"], "连续流体运动【涌流/波动】", "FLOW"),
    "rupt": (["rupt", "rout"], "应力超限崩裂【冲破/断裂】", "FRACTURE"),
    "junct": (["junct", "jung", "join", "joint", "jug"], "节点刚性耦合【连接/套轭绑定】", "BRIDGE"),
    "sect": (["sect", "seg", "sec"], "超平面几何切割【切分/截断】", "FRACTURE"),
    "pel": (["pel", "puls", "peal", "push"], "动量冲击推斥【推动/驱赶/脉动】", "PIERCE"),
    "spir": (["spir", "spirit"], "节律能量吞吐【呼吸/赋予生机】", "CYCLE"),
    "gen": (["gen", "gener", "gn", "nat", "nasc"], "源点本源生成【孕育/衍生种类】", "RADIATE"),
    "form": (["form", "morph"], "几何同构轮廓【塑形/定式】", "ANCHOR"),
    "grad": (["grad", "gress", "gred"], "离散梯度迈步【逐级跨越/行进】", "ELEVATE"),
    "val": (["val", "vail", "valu"], "内在势能强度【有力量/有效价】", "ELEVATE"),
    "fin": (["fin", "finit"], "收敛极值边界【划定终点/界限】", "BOUNDARY"),
    "lim": (["lim", "limit", "limin"], "门槛临界阈值【界碑/临界线】", "BOUNDARY"),
    "term": (["term", "termin"], "时空端点截断【界标/终结定名】", "BOUNDARY"),
    "dict": (["dict", "dic"], "符号指认宣告【断言/说出指令】", "RADIATE"),
    "voc": (["voc", "vok", "vow", "voic"], "声波定向召唤【呼喊/发声赋名】", "RADIATE"),
    "claim": (["claim", "clam"], "高分贝脉冲宣告【呼喊/主张权利】", "RADIATE"),
    "vis": (["vis", "vid", "view", "vey", "vic"], "光学成像感知【看见/洞察全局】", "RADIATE"),
    "luc": (["luc", "lum", "lumin", "lust", "lustr"], "光子穿透照明【发光/澄明照亮】", "RADIATE"),
    "clar": (["clar", "clear"], "去噪高信噪比【清澈/阐明】", "RADIATE"),
    "sign": (["sign", "signif", "seal"], "特征标记锚点【刻下符号/表征】", "RADIATE"),
    "port": (["port"], "跨界载运通道【港口通行/搬运承载】", "FLOW"),
    "cur": (["cur", "curs", "cour", "cours"], "轨道高速奔流【跑动/流转发生】", "FLOW"),
    "mov": (["mov", "mot", "mob", "mom"], "动力学状态改变【运动/驱动力矩】", "FLOW"),
    "vad": (["vad", "vas", "wad"], "涉水强行推进【行进/渗透侵入】", "PIERCE"),
    "ven": (["ven", "vent"], "轨迹抵达交汇点【来到/降临出现】", "CONVERGE"),
    "ten": (["ten", "tin", "tain", "tent"], "持续握持维系【握住/保持容纳】", "ANCHOR"),
    "serv": (["serv"], "稳态守护留存【看护/保持原态/服务】", "ANCHOR"),
    "firm": (["firm"], "刚性结构加固【稳固/确认锁定】", "ANCHOR"),
    "dur": (["dur"], "高硬度抗时间磨损【持久/硬化承受】", "ANCHOR"),
    "fract": (["fract", "frag", "fring"], "刚体碎裂分形【折断/打破规则】", "FRACTURE"),
    "flect": (["flect", "flex"], "曲率弯折偏转【弯曲/反射折回】", "CYCLE"),
    "plic": (["plic", "ply", "plex", "ploy", "fold"], "多维折叠交织【折叠/卷入耦合】", "CONVERGE"),
    "volv": (["volv", "volut", "volt", "roll"], "角动量螺旋滚转【翻滚/演化缠绕】", "CYCLE"),
    "string": (["string", "strict", "strain", "stress"], "高张力收紧束缚【拉紧/捆绑约束】", "BOUNDARY"),
    "bind": (["bind", "band", "bond", "bund"], "拓扑束缚成捆【绑缚/契约联结】", "BRIDGE"),
    "solv": (["solv", "solut"], "解除键合约束【松开/溶解拆散】", "DIVERGE"),
    "liber": (["liber", "liver"], "脱离势阱束缚【自由释放/解救】", "EXTRACT"),
    "greg": (["greg"], "粒子群聚成簇【群体集合/归类】", "CONVERGE"),
    "part": (["part", "pars", "portio"], "整体切分子集【分割局部/分配份额】", "DIVERGE"),
    "equ": (["equ", "iqu"], "左右天平零偏差【均等/对称平权】", "DUAL"),
    "simil": (["simil", "simul", "sembl"], "形态同构映射【相似模拟/同时聚合】", "DUAL"),
    "alter": (["alter", "ali"], "相空间切换到另一分支【他者/交替变更】", "DUAL"),
    "mut": (["mut"], "内态基底互换【变异/交换改变】", "PIERCE"),
    "nov": (["nov", "new"], "零点全新涌现【更新/首创未有】", "ELEVATE"),
    "cresc": (["cresc", "cret", "cre", "cru"], "增量累积生长【增长/聚合滋生】", "ELEVATE"),
    "aug": (["aug", "auct", "aux"], "幅值增益放大【扩增/拔高】", "ELEVATE"),
    "min": (["min", "minut", "mini"], "尺度向零收缩【缩小/微量化】", "SUPPRESS"),
    "lev": (["lev", "liev"], "反重力轻盈抬升【举起/减轻负荷】", "ELEVATE"),
    "grav": (["grav", "griev"], "质量引力沉降【沉重/施加重荷】", "SUPPRESS"),
    "cad": (["cad", "cas", "cid", "cay"], "重力自由落体【跌落/偶发降临】", "SUPPRESS"),
    "scend": (["scend", "scens", "scal"], "沿阶梯轴向攀移【攀升/降落跨越】", "ELEVATE"),
    "sal": (["sal", "sult", "sil", "sail"], "弹性势能瞬时跃起【跳起/回弹突击】", "ELEVATE"),
    "pet": (["pet", "peat"], "矢量直指靶心追逐【追求/撞击趋向】", "CONVERGE"),
    "quer": (["quer", "quest", "quir", "quis"], "定向搜索探寻【追问/获取求解】", "EXTRACT"),
    "prob": (["prob", "prov"], "压力测试检验真伪【验证/证明正直】", "ANCHOR"),
    "jud": (["jud", "jur", "jus"], "基准法则裁决【锚定法度/公正判定】", "ANCHOR"),
    "leg": (["leg", "lect", "lig"], "从离散集合中挑选采集/阅读解码【拣选/采集】", "EXTRACT"),
    "opt": (["opt"], "分支路径择优锁定【选择/意愿锚定】", "EXTRACT"),
    "cern": (["cern", "cret", "cri", "crit"], "筛网过滤分离杂质【筛分/辨析临界点】", "EXTRACT"),
    "sci": (["sci", "scien"], "切开表象知晓内理【认知/切分洞察】", "RADIATE"),
    "cogn": (["cogn", "gnos", "not", "noiss"], "心智模型匹配识别【认知/标记习得】", "RADIATE"),
    "mem": (["mem", "memor", "mnem", "mind"], "时间轴印记驻留【心智铭记/回溯】", "ANCHOR"),
    "put": (["put", "count"], "修剪枝蔓量化推算【计算/归因考量】", "ANCHOR"),
    "rat": (["rat", "reas"], "比例核算与逻辑推演【定量配比/理性】", "DUAL"),
    "estim": (["estim", "aim"], "锚定量级估值【衡量价值/瞄准】", "ANCHOR"),
    "med": (["med", "mid", "medi", "mean"], "几何中点调和场【居间耦合/均值调解】", "BRIDGE"),
    "mod": (["mod", "meas", "mens"], "尺度模版与边界节制【度量尺度/适度模式】", "BOUNDARY"),
    "ord": (["ord", "ordin"], "序列秩次排列【编织秩序/坐标对齐】", "ANCHOR"),
    "reg": (["reg", "rect", "rig", "rul"], "直线矢量校准支配【拉直/规则导引】", "ANCHOR"),
    "domin": (["domin", "dom"], "顶层场域统摄【主宰领地/驯服】", "SUPPRESS"),
    "arch": (["arch", "archi"], "拓扑根节点/最高原初统治【元首/始源架构】", "ELEVATE"),
    "crac": (["crac", "crat"], "力量支配权柄【治理体系/权力场】", "ANCHOR"),
    "path": (["path", "pass", "pati"], "感官场共振受纳【承受感受/情绪共鸣】", "BRIDGE"),
    "sens": (["sens", "sent"], "神经信号感知定向【知觉/心智取向】", "RADIATE"),
    "phil": (["phil", "am", "amor"], "正极性亲和吸引【亲和吸引/热爱】", "BRIDGE"),
    "phob": (["phob", "tim", "terr", "horr"], "强斥力震颤规避【畏惧排斥/震慑】", "OPPOSE"),
    "bell": (["bell", "pugn", "gon", "mach"], "高烈度对抗碰撞【交战/搏斗冲突】", "OPPOSE"),
    "pac": (["pac", "peac", "plac", "peas"], "湍流抚平归于稳态【平息/缔结和解】", "ANCHOR"),
    "viv": (["viv", "vit", "bio", "anim"], "自维持生命负熵流【存活/生命活力】", "CYCLE"),
    "mort": (["mort", "morb", "nec"], "耗散终态坍缩【消亡/停摆】", "BOUNDARY"),
    "san": (["san", "salu", "hal", "heal"], "系统完整性自愈恢复【健全/修复稳态】", "ANCHOR"),
    "val_strong": (["fort", "forc", "robor", "pot", "poss"], "高能量密度支撑【强固赋能/潜能】", "ELEVATE"),
    "vac": (["vac", "van", "void", "vast"], "内部零粒子真空腔【掏空/空旷消散】", "DIVERGE"),
    "plen": (["plen", "plet", "ple", "pli", "full"], "容积饱和充盈【填满/补足完备】", "INJECT"),
    "fund": (["fund", "found", "fus", "fut"], "①基底浇筑奠基 ②液态熔融倾注【奠基/流注融合】", "FLOW"),
    "hab": (["hab", "hib", "habit"], "持续占有与稳态栖居【持有/惯常驻留】", "ANCHOR"),
    "don": (["don", "dot", "dow", "dat", "dit"], "单向能量馈赠交付【给予/赋予输出】", "RADIATE"),
    "sum": (["sum", "sumpt"], "从集合中取用吸纳【拿起/消耗承担】", "EXTRACT"),
    "em": (["em", "empt", "eem"], "置换赎取采买【拿出/承接获取】", "EXTRACT"),
    "merg": (["merg", "mers"], "没入介质深处【沉入融合/浮现出界】", "INJECT"),
    "ting": (["ting", "tang", "tact", "tig", "tag"], "曲面相切零距触碰【接触/邻接感知】", "BRIDGE"),
    "integr": (["integr", "entire"], "未被切分的完好流形【完整无缺/一体化】", "CONVERGE"),
    "chron": (["chron", "tempor"], "时间轴度规演化【时序同步/阶段节律】", "FLOW"),
    "loc": (["loc", "top"], "空间流形坐标点【定位/配置场域】", "ANCHOR"),
    "medi_mid": (["centr", "nucle"], "向心质量核焦点【中心奇点/核心】", "CONVERGE"),
    "err": (["err", "vag"], "脱离约束轨道随机游走【漫游偏离/误差】", "DIVERGE"),
    "migr": (["migr"], "跨区域整体迁徙位移【迁移转换栖息域】", "PIERCE"),
    "sequ": (["sequ", "secut", "su", "suit"], "沿前导轨迹紧随迭代【连续追随/后继结果】", "FLOW"),
    "trud": (["trud", "trus"], "高推力强行挤入或推出【突刺挤压/强推】", "PIERCE"),
    "spers": (["spers", "sparg"], "粒子向空间均匀播撒散射【散播/弥散】", "DIVERGE"),
    "stingu": (["stingu", "stinct", "stim"], "针尖刺点标记/淬灭区分【精准点刺标定/激发】", "EXTRACT"),
    "trib": (["trib", "tribut"], "按分支节点配给赋能【分配归属/贡献注入】", "DIVERGE"),
    "test": (["test"], "在场见证公理锚定【见证/检验确证】", "RADIATE"),
    "ver": (["ver", "veri"], "零失真本真映射【真实/核验对齐】", "ANCHOR"),
    "fid": (["fid", "feder", "fy_trust"], "高置信度契约耦合【信任绑定/联盟】", "BRIDGE"),
    "cred": (["cred"], "信念权重托付【相信/信用赋权】", "BRIDGE"),
    "fall": (["fall", "fals", "fail", "fault"], "支撑坍塌与逻辑失真【滑脱偏误/证伪】", "FRACTURE"),
    "umbr": (["umbr", "shad"], "光路遮蔽投影区【阴影包络/庇护遮蔽】", "SUPPRESS"),
    "vest": (["vest"], "外层包覆赋权【穿戴包裹/投入权益】", "INJECT"),
    "tex": (["tex", "text"], "经纬线精密编织网络【交织结构/语境脉络】", "CONVERGE"),
    "seri": (["seri", "sert"], "线性串联编排接合【串联插入/断言锁定】", "BRIDGE"),
    "orn": (["orn", "ord_deco"], "表层有序装配增辉【配置修饰】", "RADIATE"),
    "par": (["par", "pair", "per_eq"], "对称齐备就绪【对等匹配/准备成型】", "DUAL"),
    "emper": (["imper", "empir", "pare"], "指令控制调度【统筹号令/筹备】", "SUPPRESS"),
    "plic_sup": (["suppl", "compl"], "填补空缺使拓扑闭合【补齐完备】", "CONVERGE"),
    "clin": (["clin", "cliv", "lean"], "法线倾角偏斜【倾斜趋向/梯度递减】", "FLOW"),
    "hum": (["hum"], "贴近大地基面【接地气/谦抑底层】", "SUPPRESS"),
    "alt": (["alt", "enhanc"], "垂直高程拉升【高耸/拔高增益】", "ELEVATE"),
    "long": (["long", "leng"], "一维轴向延展【拉长延续】", "FLOW"),
    "brev": (["brev", "brief", "bridg_short"], "轴向压缩截短【浓缩精简】", "EXTRACT"),
    "ampl": (["ampl", "larg"], "包络体积扩张【宽广放大】", "ELEVATE"),
    "dense": (["dens", "thick"], "高粒子数密度聚集【致密压缩】", "CONVERGE"),
    "tenu": (["tenu", "thin", "attenu"], "拉伸至极薄低密度态【稀释衰减/精微】", "DIVERGE"),
}

# Suffix ontological transformations
SUFFIX_CATEGORIES: List[Tuple[str, List[str], str]] = [
    ("-tion/-sion", ["tion", "sion", "xion"], "n. 动态过程或状态坍缩成的【抽象实体/结果】"),
    ("-ment", ["ment"], "n. 动作凝结成的【客观载体/制度产物】"),
    ("-ity/-ty", ["ity", "ety", "ty"], "n. 剥离具体事物后的【纯粹性质/度规属性】"),
    ("-ance/-ence", ["ance", "ence", "ancy", "ency"], "n. 持续维持的【场域态势/行为倾向】"),
    ("-ism", ["ism"], "n. 系统化的【范式体系/主义现象】"),
    ("-ist/-er/-or/-ant/-ent", ["ist", "ian", "eer", "er", "or", "ant", "ent"], "n./adj. 执行该矢量动作的【施事主体/活跃因子】"),
    ("-able/-ible", ["able", "ible", "ile"], "adj. 具备可操作潜能的【可达性/易感态】"),
    ("-ive", ["ive", "ative", "itive"], "adj. 具有主动辐射倾向的【高活性特征】"),
    ("-ous/-ious/-eous", ["ous", "ious", "eous", "ose"], "adj. 内部高浓度充盈该属性的【弥散态】"),
    ("-al/-ial/-ic/-ical", ["ial", "ical", "al", "ic"], "adj. 归属于该概念范畴的【结构关联态】"),
    ("-ful", ["ful"], "adj. 满载该势能的【充盈态】"),
    ("-less", ["less"], "adj. 剥离清零该维度的【零值缺失态】"),
    ("-ize/-ise/-fy/-ate", ["ize", "ise", "ify", "fy", "ate"], "v. 施加外力使其向目标态转化的【使动算子】"),
    ("-en", ["en"], "v./adj. 触发状态渐变的【相变演化算子】"),
    ("-ward/-wards", ["wards", "ward"], "adv./adj. 空间矢量朝向的【定向导引】"),
    ("-ly", ["ly"], "adv./adj. 动作执行时的【高阶模态修饰】"),
    ("-ship/-hood/-dom", ["ship", "hood", "dom"], "n. 集合身份与全域状态空间的【拓扑域】"),
    ("-logy/-nomy/-graphy", ["logy", "nomy", "graphy", "metry"], "n. 系统的【底层法则/拓扑测绘学】"),
]

# Phonesthemes (sound-symbolic clusters for atomic Germanic/monosyllabic words!)
PHONESTHEMES: List[Tuple[str, str, str, str]] = [
    ("gl", "光子微闪/平滑掠过", "gl- 音义场：光滑表面反射光线或视线瞬时捕捉", "RADIATE"),
    ("fl", "轻质流态/瞬时掠动", "fl- 音义场：流体、火焰或薄片在空气中无阻滑翔闪烁", "FLOW"),
    ("str", "一维紧绷/线性拉伸", "str- 音义场：沿直线施加强张力、束紧或条带延伸", "BRIDGE"),
    ("sp", "奇点喷发/点状辐射", "sp- 音义场：从微小孔径向外高速旋转、迸射或散布", "DIVERGE"),
    ("sl", "零摩擦滑移/切向偏溜", "sl- 音义场：沿低阻力斜面顺滑切出或悄然沉降", "FLOW"),
    ("sw", "弧线摆荡/全域席卷", "sw- 音义场：围绕支点做宽幅圆弧摆动或流体包络", "CYCLE"),
    ("cr", "曲率弯折/脆性裂响", "cr- 音义场：刚体受压弯曲蜷缩或突破极限发出脆裂", "FRACTURE"),
    ("cl", "钳口咬合/聚拢抱团", "cl- 音义场：两个表面紧密贴合锁死或凝结成团块", "CONVERGE"),
    ("gr", "粗糙抓握/深层摩擦", "gr- 音义场：手掌用力攥紧锚定或底部持续研磨生长", "ANCHOR"),
    ("tr", "节律踏行/轨迹追踪", "tr- 音义场：沿既定路径稳步踩踏推进或牵引传输", "FLOW"),
    ("thr", "高密度穿透/簇拥突进", "thr- 音义场：高动能穿过狭窄通道或密集丛生爆发", "PIERCE"),
    ("shr", "向内坍缩/锐减聚拢", "shr- 音义场：表面积急剧向心收缩或高频尖锐收敛", "SUPPRESS"),
    ("wr", "扭矩拧转/螺旋形变", "wr- 音义场：施加旋转力矩产生扭曲缠绕张力", "CYCLE"),
    ("bl", "气团膨胀/脉冲迸发", "bl- 音义场：内部气压急剧扩张鼓起或色彩能量喷涌", "ELEVATE"),
    ("br", "破壁分岔/刚性迸裂", "br- 音义场：打破静态平衡向外辐射分支或脆断", "FRACTURE"),
    ("dr", "持续牵引/重力垂落", "dr- 音义场：沿轨迹缓慢拖拽或液滴顺重力下坠流淌", "EXTRACT"),
    ("st", "刚性驻立/静力学锚点", "st- 音义场：抵抗外力位移、稳固矗立于坐标原点", "ANCHOR"),
    ("sn", "瞬时截获/敏锐捕捉", "sn- 音义场：短促精准的闭合抓取或鼻息直觉感知", "EXTRACT"),
    ("sm", "平面涂抹/柔和消融", "sm- 音义场：沿表面细腻铺展或冲击波耗散压平", "SUPPRESS"),
    ("sk", "表层掠行/切面剥离", "sk- 音义场：仅接触介质最表层高速擦过或撇取浮层", "EXTRACT"),
    ("pl", "平面贴合/定向置入", "pl- 音义场：平整铺展叠加或精准落入目标槽位", "ANCHOR"),
    ("pr", "前端探出/正向突进", "pr- 音义场：向前沿边界主动探刺、施压或展示", "PIERCE"),
    ("ch", "往复切碎/腔体包裹", "ch- 音义场：节律性切分咬合或通道引导", "FRACTURE"),
    ("sh", "界面遮蔽/离散滑脱", "sh- 音义场：薄层覆盖保护或平滑卸除分离", "BOUNDARY"),
    ("qu", "高频微颤/本源探求", "qu- 音义场：临界态的高频振荡或直指核心的追问", "DUAL"),
    ("tw", "二元缠绕/双极分叉", "tw- 音义场：两股力量相互拧合或一分为二对称裂变", "DUAL"),
    ("wh", "气流旋涡/瞬时转向", "wh- 音义场：高速旋转气流场或注意力的急剧切换", "CYCLE"),
]

# English definition keyword -> Schema classifier fallback/refinement
SEMANTIC_SCHEMA_CUES: List[Tuple[List[str], str]] = [
    (["together", "combine", "unite", "gather", "merge", "collect", "join", "assemble", "synthes", "aggregate", "cluster"], "CONVERGE"),
    (["separate", "divide", "scatter", "spread", "apart", "distribute", "split", "diverg", "dispers", "depart"], "DIVERGE"),
    (["through", "across", "penetrate", "pierce", "transform", "beyond", "convert", "pervade", "traverse"], "PIERCE"),
    (["remove", "pull out", "draw out", "take out", "extract", "escape", "free from", "derive", "elicit", "strip"], "EXTRACT"),
    (["press down", "keep down", "restrain", "prevent", "reduce", "decrease", "lower", "subdue", "inhibit", "crush", "decline"], "SUPPRESS"),
    (["increase", "rise", "above", "exceed", "surpass", "grow", "higher", "improve", "elevate", "boost", "thrive", "flourish"], "ELEVATE"),
    (["put into", "insert", "absorb", "fill", "embed", "immerse", "instill", "include", "enclose", "inject"], "INJECT"),
    (["against", "oppose", "conflict", "fight", "contrary", "opposite", "resist", "argue", "contradict", "clash"], "OPPOSE"),
    (["again", "return", "repeat", "back", "restore", "cycle", "rotate", "reverse", "echo", "revolve"], "CYCLE"),
    (["limit", "boundary", "border", "forbid", "exclude", "restrict", "confine", "prohibit", "ban ", "barrier", "enclose"], "BOUNDARY"),
    (["connect", "between", "link", "relate", "attach", "bind", "mutual", "interact", "bridge", "bond", "share", "communicate", "associate"], "BRIDGE"),
    (["both", "two", "equal", "uncertain", "ambiguous", "parallel", "double", "balance", "either", "doubt", "more than one way", "compare"], "DUAL"),
    (["break", "cut", "crack", "shatter", "sudden", "burst", "fragment", "rupture", "tear", "destroy", "damage", "split"], "FRACTURE"),
    (["keep", "stay", "firm", "fixed", "stable", "constant", "endure", "maintain", "stand", "establish", "rule", "system", "protect"], "ANCHOR"),
    (["flow", "move", "run", "stream", "current", "gradual", "course", "drift", "wander", "follow", "travel", "send", "carry", "produce", "give"], "FLOW"),
    (["light", "shine", "clear", "show", "reveal", "see", "look", "watch", "glimpse", "speak", "say", "declare", "signal", "express", "visible", "sound", "voice"], "RADIATE"),
]


def clean_cn_gloss(trans_list: List[Dict[str, Any]]) -> Tuple[str, str]:
    """Extract concise Chinese meanings and first clear English core definition."""
    cn_parts = []
    en_def = ""
    for t in trans_list:
        pos = (t.get("pos") or "").strip().rstrip(".")
        cn = (t.get("tranCn") or "").strip()
        en = (t.get("tranOther") or "").strip()
        if cn:
            # Keep first 2-3 core items per POS to avoid overwhelming clutter while preserving multi-sense
            cleaned = re.sub(r"（[^）]{12,}）", "", cn)
            cn_parts.append(f"{pos + '. ' if pos else ''}{cleaned}")
        if en and not en_def:
            en_def = en
    return "；".join(cn_parts[:4]), en_def


def synthesize_meta_sense(
    word: str,
    cn_summary: str,
    en_def: str,
    morpheme_parts: List[Dict[str, str]],
    schema_key: str,
    raw_rem: str,
) -> Dict[str, Any]:
    """
    Generate the unified Abstract Memory Blueprint for a word:
    - schema: one of 16 geometric schemas
    - decomposition: structured morpheme vector breakdown
    - logic_formula: symbolic cognitive equation (e.g., [ex- 向外破界] ⊗ [tract 牵引矢量] ⇒ 逆阻力析出内核)
    - meta_sense: single abstract mental model unifying multiple surface Chinese translations
    - cross_metaphor: spatial/scientific/philosophical analogy
    """
    # Refine schema using English definition cues if morphemes didn't strongly dictate one
    en_lower = en_def.lower()
    detected_schema = schema_key
    if not detected_schema:
        for keywords, skey in SEMANTIC_SCHEMA_CUES:
            if any(kw in en_lower for kw in keywords):
                detected_schema = skey
                break

    # Secondary check on Chinese summary if English definition absent
    if not detected_schema:
        cn_cues = [
            (["聚", "合", "共同", "汇", "集", "融"], "CONVERGE"),
            (["散", "分", "离", "裂", "拆"], "DIVERGE"),
            (["穿", "透", "跨", "转", "变"], "PIERCE"),
            (["抽", "拔", "提", "取", "脱", "免"], "EXTRACT"),
            (["压", "抑", "降", "减", "低", "潜"], "SUPPRESS"),
            (["升", "超", "高", "增", "涨", "盛"], "ELEVATE"),
            (["入", "注", "含", "纳", "浸", "满"], "INJECT"),
            (["反", "抗", "逆", "敌", "冲", "驳"], "OPPOSE"),
            (["回", "复", "重", "再", "环", "转"], "CYCLE"),
            (["界", "限", "禁", "止", "终", "无", "不", "非"], "BOUNDARY"),
            (["连", "接", "互", "贴", "绑", "交"], "BRIDGE"),
            (["双", "两", "等", "均", "模棱", "平"], "DUAL"),
            (["断", "碎", "破", "切", "割", "崩"], "FRACTURE"),
            (["稳", "定", "固", "持", "留", "守", "立", "法"], "ANCHOR"),
            (["流", "移", "走", "趋", "漫", "顺"], "FLOW"),
            (["光", "明", "显", "示", "看", "视", "声", "言", "宣"], "RADIATE"),
        ]
        for kws, skey in cn_cues:
            if any(k in cn_summary for k in kws):
                detected_schema = skey
                break

    if not detected_schema:
        detected_schema = "ANCHOR"

    schema_info = SCHEMAS[detected_schema]

    # Build symbolic logic formula
    if morpheme_parts:
        tokens = []
        for p in morpheme_parts:
            sym = p.get("symbol", "")
            label = f"{p['part']}({sym + ' ' if sym else ''}{p['gloss']})"
            tokens.append(label)
        formula_lhs = " ⊗ ".join(tokens)
    else:
        formula_lhs = f"{word} [{schema_info['symbol']}]"

    # Distill short core sense anchor from cn_summary
    raw_senses = [s.strip() for s in re.split(r"[；;，,、]", re.sub(r"^[a-zA-Z&]+\.\s*", "", cn_summary)) if s.strip()]
    cleaned_senses = []
    for s in raw_senses:
        s2 = re.sub(r"\b[a-zA-Z&]+\.\s*", "", s).strip()
        if s2 and s2 not in cleaned_senses:
            cleaned_senses.append(s2)
    sense_chain = " / ".join(cleaned_senses[:3]) if cleaned_senses else cn_summary[:24]

    logic_formula = f"{formula_lhs}  ⇒  {sense_chain}"

    # Build unifying Meta-Sense explanation (connects spatial geometry -> English essence -> Chinese multi-senses)
    if len(morpheme_parts) >= 2 and any(p.get("role") == "root" for p in morpheme_parts):
        parts_desc = " + ".join(f"「{p['part']}」({p['gloss']})" for p in morpheme_parts if p.get("role") != "suffix" or len(morpheme_parts) == 2)
        meta_sense = f"底层构词由 {parts_desc} 耦合而成，空间本质呈现为【{schema_info['name']}】：{schema_info['geometry']}。抓住这一核心动态模型，即可自然推演出“{sense_chain}”等表层释义。"
    elif morpheme_parts:
        p0 = morpheme_parts[0]
        meta_sense = f"核心锚点源自「{p0['part']}」（{p0['gloss']}），对应【{schema_info['name']}】({schema_info['symbol']})。不必孤立背诵中文翻译，在脑海中建立“{schema_info['geometry']}”的抽象图景即可贯通“{sense_chain}”。"
    else:
        meta_sense = f"在认知空间中映射为【{schema_info['name']}】({schema_info['symbol']})：{schema_info['geometry']}，由此统一锚定“{sense_chain}”的核心概念边界。"

    if en_def:
        # Append concise English essence cue because English definitions preserve the single underlying prototype!
        short_en = en_def if len(en_def) <= 135 else en_def[:132].rsplit(" ", 1)[0] + "..."
        meta_sense += f"（原生元定义：{short_en}）"

    cross_metaphor = schema_info["metaphor"]
    if raw_rem:
        # Include curated etymological/associative hint as extra spark without overriding structural logic
        clean_rem = raw_rem.strip()
        if clean_rem and len(clean_rem) < 120:
            cross_metaphor = f"{cross_metaphor} ｜ 巧记锚点：{clean_rem}"

    return {
        "schema": detected_schema,
        "schema_name": schema_info["name"],
        "schema_symbol": schema_info["symbol"],
        "morphemes": morpheme_parts,
        "logic_formula": logic_formula,
        "meta_sense": meta_sense,
        "cross_metaphor": cross_metaphor,
    }
