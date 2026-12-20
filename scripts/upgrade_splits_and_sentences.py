"""
Upgrade all 10,554 words in vocab.db & seed_vocab.db with:
1. Pure-Chinese Visual Puzzle-Block Word Splits (no academic filler paragraphs, no raw English Wiktionary glosses!)
2. Short, vivid, easy-to-understand bilingual example sentences (100% coverage, scored for clarity & brevity!)
3. Crisp 1-line spatial action cues for the 16 geometric charts.
Preserves all existing user learning progress in data/vocab.db!
"""

from __future__ import annotations
import json
import re
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = PROJECT_DIR / ".raw_cache"
USER_DB_PATH = PROJECT_DIR / "data" / "vocab.db"
SEED_DB_PATH = PROJECT_DIR / "data" / "seed_vocab.db"

# Crisp, zero-jargon 1-line spatial intuition for each of the 16 geometric charts
PLAIN_SCHEMA_HINTS: Dict[str, str] = {
    "CONVERGE": "空间直觉：多股力量从四面八方向同一中心聚拢",
    "DIVERGE":  "空间直觉：从一个中心向外四散分开、拆解剥离",
    "PIERCE":   "空间直觉：直接穿透中间的阻碍，从一头通向另一头",
    "EXTRACT":  "空间直觉：从封闭整体内部，把核心部分硬拽出来",
    "SUPPRESS": "空间直觉：从上往下施加压力，把冒头的势头按下去",
    "ELEVATE":  "空间直觉：突破原本的高度或界限，向上跃升放大",
    "INJECT":   "空间直觉：把外部的东西往里塞进容器、注入内部",
    "OPPOSE":   "空间直觉：两股力量迎面顶牛、正面对抗或反转",
    "CYCLE":    "空间直觉：转一圈又回到起点，反复循环或往回折返",
    "BOUNDARY": "空间直觉：画一道圈定死边界，限制在界内或排除在外",
    "BRIDGE":   "空间直觉：把原本分开的两端拉近、绑紧、接通连接",
    "DUAL":     "空间直觉：左右两边同时并存、对等平衡或摇摆不定",
    "FRACTURE": "空间直觉：原本连续完整的东西突然断裂、切开或破碎",
    "ANCHOR":   "空间直觉：像打入锚点一样稳稳钉住，保持固定不变",
    "FLOW":     "空间直觉：像水流一样顺着方向自然流淌、滑移或蔓延",
    "RADIATE":  "空间直觉：像光源或信号向四周发散，让事物显露出来",
}

# Plain-Chinese Prefixes (longest variants matched cleanly)
CN_PREFIXES: List[Tuple[str, List[str], str]] = [
    ("contra-", ["contra", "contro", "counter"], "反对/逆向"),
    ("circum-", ["circum", "circu"], "环绕/周围"),
    ("inter-", ["inter", "intel"], "在…之间/相互"),
    ("trans-", ["trans", "tra"], "穿过/转换"),
    ("super-", ["super", "sur", "supra"], "在上面/超越"),
    ("under-", ["under"], "在下面/不足"),
    ("hyper-", ["hyper"], "过度/超级"),
    ("micro-", ["micro", "mini"], "微小"),
    ("macro-", ["macro", "mega", "magn"], "宏大"),
    ("multi-", ["multi", "poly"], "多/多重"),
    ("retro-", ["retro"], "向后/追溯"),
    ("intro-", ["intro", "intra"], "向内/内部"),
    ("over-", ["over"], "越过/过度"),
    ("anti-", ["anti", "ant"], "反对/抗"),
    ("auto-", ["auto"], "自己/自动"),
    ("tele-", ["tele"], "远距离"),
    ("mono-", ["mono", "uni"], "单一/唯一"),
    ("para-", ["para"], "旁边/半边/辅助"),
    ("cata-", ["cata", "cat"], "向下/彻底"),
    ("meta-", ["meta"], "跨越/变化"),
    ("hypo-", ["hypo"], "在下面/次"),
    ("peri-", ["peri"], "周围/靠近"),
    ("ambi-", ["ambi", "amphi"], "两边/周围"),
    ("equi-", ["equi", "equ"], "相等/平均"),
    ("fore-", ["fore"], "在前/预先"),
    ("post-", ["post"], "在后/推迟"),
    ("with-", ["with"], "向后/对抗"),
    ("down-", ["down"], "向下"),
    ("out-", ["out"], "向外/超过"),
    ("con-", ["con", "com", "col", "cor", "co"], "共同/聚拢"),
    ("syn-", ["syn", "sym", "syl"], "共同/同步"),
    ("dis-", ["dis", "dif", "di"], "分开/否定"),
    ("sub-", ["sub", "suc", "suf", "sug", "sup", "sus"], "在下面/往下"),
    ("pre-", ["pre"], "在前/预先"),
    ("pro-", ["pro"], "向前/赞成"),
    ("per-", ["per"], "贯穿/彻底"),
    ("dia-", ["dia"], "穿过/对角"),
    ("epi-", ["epi"], "在上面/附加"),
    ("non-", ["non"], "非/无"),
    ("mis-", ["mis"], "错误/坏"),
    ("mal-", ["mal", "male"], "坏/恶"),
    ("ben-", ["bene", "bon"], "好/善"),
    ("bio-", ["bio"], "生命/生物"),
    ("geo-", ["geo"], "地球/土地"),
    ("neo-", ["neo"], "新"),
    ("ex-", ["ex", "ec", "ef"], "向外/出来"),
    ("ab-", ["ab", "abs"], "偏离/离开"),
    ("de-", ["de"], "向下/去掉/彻底"),
    ("re-", ["re"], "回/重新/反"),
    ("se-", ["se"], "分开/脱离"),
    ("ad-", ["ad", "ac", "af", "ag", "al", "an", "ap", "ar", "as", "at"], "朝向/加强"),
    ("ob-", ["ob", "oc", "of", "op"], "迎面/对抗"),
    ("in-", ["in", "im", "il", "ir"], "向内 / 不(否定)"),
    ("en-", ["en", "em"], "使进入/使…"),
    ("un-", ["un"], "不/解开"),
    ("bi-", ["bi", "bin"], "二/双"),
    ("up-", ["up"], "向上"),
]

# 200+ High-Yield Plain-Chinese Roots (2-5 chars, crystal clear!)
CN_ROOTS: List[Tuple[List[str], str]] = [
    (["tract", "treat", "train"], "拉 / 拽"),
    (["press", "prim"], "按 / 压"),
    (["spect", "spic", "spec", "scop"], "看 / 观察"),
    (["lyse", "lyze", "lys", "lyt"], "松开 / 分解"),
    (["vert", "vers", "verg", "vorc"], "转 / 转向"),
    (["fer", "lat"], "拿 / 带来"),
    (["mit", "miss"], "送 / 发射"),
    (["pos", "pon", "pound"], "放 / 置"),
    (["duc", "duct", "duit"], "引导 / 牵引"),
    (["clud", "clus", "clos", "claus"], "关 / 锁住"),
    (["scrib", "script"], "写 / 记录"),
    (["struct", "stru"], "建造 / 搭建"),
    (["tend", "tens", "tent", "ton"], "伸展 / 拉紧"),
    (["ced", "ceed", "cess", "ceas"], "走 / 让步"),
    (["stitut", "sist", "stat", "stab", "stin", "sta"], "站立 / 稳固"),
    (["capt", "cept", "ceiv", "ceit", "cip", "cap"], "抓 / 拿取"),
    (["fact", "fect", "fic", "feit", "fac"], "做 / 制作"),
    (["ject", "jac", "jet"], "扔 / 投射"),
    (["pend", "pens", "pond"], "悬挂 / 衡量 / 付"),
    (["fluct", "flux", "flu", "float"], "流 / 涌动"),
    (["rupt", "rout"], "破 / 断裂"),
    (["junct", "join", "joint", "jug"], "连接 / 结合"),
    (["sect", "seg", "sec"], "切 / 割开"),
    (["puls", "pel", "peal"], "推 / 驱动"),
    (["spir"], "呼吸 / 气息"),
    (["gener", "gen", "nat", "nasc"], "生 / 产生"),
    (["morph", "form"], "形状 / 形成"),
    (["gress", "grad", "gred"], "迈步 / 逐级"),
    (["valu", "val", "vail"], "价值 / 强壮"),
    (["finit", "fin"], "边界 / 终点"),
    (["limit", "limin", "lim"], "界限 / 门槛"),
    (["termin", "term"], "终点 / 界定"),
    (["dict", "dic"], "说 / 宣告"),
    (["voc", "vok", "voic"], "喊 / 声音"),
    (["claim", "clam"], "呼喊 / 主张"),
    (["vis", "vid", "view"], "看 / 看见"),
    (["lumin", "lustr", "luc", "lum"], "光 / 照亮"),
    (["clar", "clear"], "清楚 / 明亮"),
    (["signif", "sign"], "标记 / 信号"),
    (["port"], "搬运 / 港口"),
    (["cours", "curs", "cour", "cur"], "跑 / 流转"),
    (["mot", "mov", "mob"], "移动 / 动力"),
    (["vad", "vas"], "走 / 闯入"),
    (["vent", "ven"], "来 / 降临"),
    (["tain", "ten", "tin"], "握住 / 保持"),
    (["serv"], "保持 / 服务"),
    (["firm"], "坚固 / 确认"),
    (["dur"], "持久 / 硬"),
    (["fract", "frag", "fring"], "打碎 / 折断"),
    (["flect", "flex"], "弯曲 / 折转"),
    (["plic", "plex", "ply", "ploy"], "折叠 / 交织"),
    (["volut", "volv", "volt"], "滚动 / 卷"),
    (["strict", "string", "strain", "stress"], "拉紧 / 捆绑"),
    (["bind", "band", "bond", "bund"], "绑 / 捆束"),
    (["solut", "solv"], "松开 / 溶解"),
    (["liber", "liver"], "自由 / 释放"),
    (["greg"], "群体 / 聚集"),
    (["portio", "part", "pars"], "部分 / 分割"),
    (["equ", "iqu"], "相等 / 平"),
    (["simil", "simul", "sembl"], "相似 / 同时"),
    (["alter", "ali"], "另一个 / 变更"),
    (["mut"], "改变 / 交换"),
    (["nov"], "新"),
    (["cresc", "cret", "cre", "cru"], "生长 / 增加"),
    (["auct", "aug", "aux"], "增加 / 扩大"),
    (["minut", "mini", "min"], "小 / 缩小"),
    (["lev", "liev"], "举起 / 变轻"),
    (["grav", "griev"], "重 / 沉重"),
    (["cad", "cas", "cid", "cay"], "落下 / 发生"),
    (["scend", "scens", "scal"], "攀爬 / 升降"),
    (["sult", "sal", "sil", "sail"], "跳 / 弹起"),
    (["pet", "peat"], "追求 / 趋向"),
    (["quest", "quir", "quis", "quer"], "寻求 / 追问"),
    (["prob", "prov"], "测试 / 证明"),
    (["jud", "jur", "jus"], "法律 / 评判"),
    (["lect", "leg", "lig"], "挑选 / 阅读 / 绑"),
    (["opt"], "选择 / 视力"),
    (["cern", "crit", "cri"], "筛分 / 辨别"),
    (["scien", "sci"], "知道 / 认知"),
    (["cogn", "gnos", "not"], "知道 / 认识"),
    (["memor", "mem", "mind"], "记忆 / 心智"),
    (["put", "count"], "计算 / 思考"),
    (["rat", "reas"], "计算 / 理性"),
    (["estim"], "估计 / 价值"),
    (["medi", "med", "mid"], "中间 / 调解"),
    (["mens", "meas", "mod"], "测量 / 尺度"),
    (["ordin", "ord"], "顺序 / 秩序"),
    (["rect", "reg", "rig", "rul"], "直 / 规则 / 统治"),
    (["domin", "dom"], "统治 / 家"),
    (["arch", "archi"], "统治 / 起始"),
    (["crac", "crat"], "统治 / 权力"),
    (["path", "pass", "pati"], "感受 / 承受"),
    (["sens", "sent"], "感觉 / 意识"),
    (["phil", "amor", "am"], "爱 / 亲近"),
    (["phob", "terr", "horr", "tim"], "害怕 / 恐惧"),
    (["bell", "pugn", "gon"], "战争 / 打斗"),
    (["pac", "plac", "peac", "peas"], "和平 / 平息"),
    (["viv", "vit", "anim"], "生命 / 活力"),
    (["mort", "morb"], "死 / 病"),
    (["san", "salu", "heal"], "健康 / 健全"),
    (["fort", "forc", "pot", "poss"], "强壮 / 力量"),
    (["vac", "van", "void", "vast"], "空 / 掏空"),
    (["plen", "plet", "ple", "pli"], "满 / 填满"),
    (["found", "fund", "fus", "fut"], "底部 / 倾倒融合"),
    (["habit", "hab", "hib"], "拥有 / 居住"),
    (["don", "dot", "dow", "dat", "dit"], "给 / 交付"),
    (["sumpt", "sum"], "拿取 / 消耗"),
    (["empt", "eem"], "拿 / 买"),
    (["merg", "mers"], "沉没 / 浸入"),
    (["tang", "tact", "ting", "tig", "tag"], "接触 / 触碰"),
    (["integr"], "完整"),
    (["chron", "tempor"], "时间"),
    (["loc", "top"], "地方 / 位置"),
    (["centr", "nucle"], "中心 / 核"),
    (["vag", "err"], "漫游 / 走偏"),
    (["migr"], "迁移"),
    (["secut", "sequ", "suit"], "跟随 / 连续"),
    (["trud", "trus"], "推 / 挤入"),
    (["spers", "sparg"], "散播 / 撒"),
    (["stinct", "stingu", "stim"], "刺 / 区分 / 刺激"),
    (["tribut", "trib"], "分配 / 给予"),
    (["test"], "见证 / 测试"),
    (["veri", "ver"], "真实"),
    (["feder", "fid"], "信任 / 联盟"),
    (["cred"], "相信 / 信用"),
    (["fals", "fall", "fail", "fault"], "错 / 跌倒"),
    (["umbr", "shad"], "阴影 / 遮蔽"),
    (["vest"], "衣服 / 投入"),
    (["text", "tex"], "编织"),
    (["sert", "seri"], "排列 / 插入"),
    (["clin", "cliv", "lean"], "倾斜"),
    (["hum"], "泥土 / 低下"),
    (["alt"], "高"),
    (["long", "leng"], "长"),
    (["brev", "brief"], "短"),
    (["ampl"], "大 / 宽广"),
    (["dens"], "密集"),
    (["tenu"], "薄 / 细"),
    (["norm"], "规则 / 标准"),
    (["graph", "gram"], "写 / 图表"),
    (["phon", "son"], "声音"),
    (["therm"], "热 / 温度"),
    (["hydr", "aqu"], "水"),
    (["astr", "stell"], "星星"),
    (["anthrop"], "人类"),
    (["dem"], "人民"),
    (["log", "loqu", "locu"], "说话 / 学科"),
    (["nom", "nym"], "名字 / 法则"),
    (["erg", "org", "urg"], "做功 / 工作"),
    (["sphere"], "球体 / 领域"),
    (["tox"], "毒"),
    (["somn", "dorm"], "睡眠"),
    (["ambul"], "行走"),
    (["cid_kill", "cide", "cis"], "切 / 杀 / 决断"),
    (["vor", "vour"], "吃 / 吞"),
    (["act", "ag", "ig"], "做 / 驱动"),
    (["nav", "naut"], "船 / 航行"),
    (["ped", "pod"], "脚 / 足"),
    (["man", "manu"], "手"),
    (["cord", "card", "cour_heart"], "心"),
    (["corp", "corpor"], "身体 / 团体"),
    (["capit", "chief"], "头 / 首领"),
    (["dent"], "牙齿"),
    (["liter"], "文字 / 字母"),
    (["numer"], "数字"),
    (["urb"], "城市"),
    (["rur", "rust"], "乡村"),
    (["ann", "enn"], "年"),
    (["diurn", "jour"], "白天 / 日"),
    (["noct"], "夜晚"),
    (["lum", "phot"], "光"),
    (["pyr", "ign"], "火"),
    (["terr_earth"], "土地 / 地球"),
    (["mar", "mer"], "海洋"),
    (["flor"], "花"),
    (["foli"], "叶子"),
    (["radic"], "根"),
    (["semin"], "种子"),
    (["sens", "aesth"], "感觉 / 审美"),
]

CN_SUFFIXES: List[Tuple[str, List[str], str]] = [
    ("-ability", ["ability", "ibility"], "可…性(名词)"),
    ("-ation", ["ation", "ition", "tion", "sion", "xion"], "动作/结果(名词)"),
    ("-ment", ["ment"], "行为/结果(名词)"),
    ("-ness", ["ness"], "性质/状态(名词)"),
    ("-ity", ["ity", "ety", "ty"], "性质/程度(名词)"),
    ("-ance", ["ance", "ence", "ancy", "ency"], "状态/性质(名词)"),
    ("-ship", ["ship", "hood", "dom"], "身份/状态(名词)"),
    ("-logy", ["ology", "logy"], "…学/理论"),
    ("-able", ["able", "ible"], "能…的"),
    ("-less", ["less"], "无…的"),
    ("-ful", ["ful"], "充满…的"),
    ("-ous", ["itious", "uous", "ious", "eous", "ous"], "具有…的"),
    ("-ive", ["ative", "itive", "ive"], "有…倾向的"),
    ("-ical", ["ical", "ial", "al", "ic"], "…的(形容词)"),
    ("-ize", ["ize", "ise", "ify", "fy"], "使…化(动词)"),
    ("-ate", ["ate"], "使…(动词)/…的"),
    ("-ward", ["wards", "ward"], "朝…方向"),
    ("-ist", ["ist", "ian", "eer"], "专业人员"),
    ("-er", ["er", "or", "ant", "ent"], "人 / 物 / …的"),
    ("-en", ["en"], "使变成…"),
    ("-ly", ["ally", "ly"], "…地(副词)"),
    ("-y", ["ery", "ry", "y"], "状态 / …的"),
]


def uk_us_equivalents(w: str) -> List[str]:
    """Generate British <-> American spelling twins so paralyse <-> paralyze share mnemonics & sentences!"""
    out = {w}
    swaps = [
        ("yse", "yze"), ("yze", "yse"),
        ("ysing", "yzing"), ("yzing", "ysing"),
        ("ysed", "yzed"), ("yzed", "ysed"),
        ("ise", "ize"), ("ize", "ise"),
        ("isation", "ization"), ("ization", "isation"),
        ("our", "or"), ("or", "our"),
        ("re", "er"), ("er", "re"),
        ("ogue", "og"), ("og", "ogue"),
        ("ence", "ense"), ("ense", "ence"),
        ("ll", "l"),
    ]
    for a, b in swaps:
        if w.endswith(a) and len(w) > len(a) + 1:
            out.add(w[:-len(a)] + b)
        elif a in w and len(a) >= 3:
            out.add(w.replace(a, b, 1))
    return list(out)


def load_enrichment_pool() -> Tuple[Dict[str, str], Dict[str, List[Tuple[str, str, int]]], Dict[str, str]]:
    """
    Scan all 7 full JSONLs to collect:
    1. word -> best Chinese remMethod string
    2. word -> list of candidate (en_sentence, cn_sentence, book_ease_bonus)
    3. simple_base_words -> short 2-4 char Chinese gloss for compound/affix splitting!
    """
    rem_pool: Dict[str, str] = {}
    sent_pool: Dict[str, List[Tuple[str, str, int]]] = {}

    books = [
        ("gaozhong.jsonl", 20),
        ("cet4.jsonl", 18),
        ("ielts.jsonl", 15),
        ("cet6.jsonl", 12),
        ("kaoyan.jsonl", 10),
        ("toefl.jsonl", 8),
        ("gre.jsonl", 2),
    ]

    for fname, ease_bonus in books:
        fpath = CACHE_DIR / fname
        if not fpath.exists():
            continue
        for line in fpath.read_text("utf-8").splitlines():
            if not line.strip():
                continue
            obj = json.loads(line)
            hw = (obj.get("headWord") or "").strip().lower()
            if not hw:
                continue
            c = obj.get("content", {}).get("word", {}).get("content", {})

            if isinstance(c.get("remMethod"), dict):
                val = (c["remMethod"].get("val") or "").strip()
                if val and (hw not in rem_pool or ("＋" in val or "+" in val) and ("＋" not in rem_pool[hw] and "+" not in rem_pool[hw])):
                    rem_pool[hw] = val

            if isinstance(c.get("sentence"), dict):
                for s in c["sentence"].get("sentences", []):
                    en = (s.get("sContent") or "").strip()
                    cn = (s.get("sCn") or "").strip()
                    if en and cn:
                        # Remove noisy inline dictionary explanations like "(= are refusing...)" if overly cluttered
                        en_clean = re.sub(r"\s*\(=\s*[^)]+\)", "", en).strip()
                        sent_pool.setdefault(hw, []).append((en_clean, cn, ease_bonus))

    return rem_pool, sent_pool


def parse_rem_into_blocks(word: str, rem: str) -> Tuple[List[Dict[str, str]], str]:
    """
    Parse classic Chinese mnemonic formulas like:
    'para(在旁边) ＋ lyze(分开) → 身体的一边分开了 → 使瘫痪， 使麻痹'
    into structured visual puzzle blocks + 1-line punchy conclusion!
    """
    if not rem:
        return [], ""

    # Normalize full-width plus & arrows
    norm = rem.replace("＋", "+").replace("->", "→").replace("＝", "=").replace("—", "→")
    segments = [s.strip() for s in norm.split("→") if s.strip()]
    lhs = segments[0] if segments else ""

    blocks: List[Dict[str, str]] = []
    if "+" in lhs:
        raw_tokens = [t.strip() for t in lhs.split("+") if t.strip()]
        for idx, tok in enumerate(raw_tokens):
            m = re.match(r"^([a-zA-Z\-]+)\s*[（(]([^）)]+)[）)]", tok)
            if m:
                part_str = m.group(1).strip()
                gloss_str = m.group(2).strip()
            else:
                m2 = re.match(r"^([a-zA-Z\-]+)\s*$", tok)
                if m2:
                    part_str = m2.group(1).strip()
                    gloss_str = "连接字母" if len(part_str) <= 2 else "词干"
                else:
                    blocks = []
                    break
            role = "prefix" if (idx == 0 and len(raw_tokens) >= 2 and len(part_str) <= 6) else (
                "suffix" if (idx == len(raw_tokens) - 1 and len(raw_tokens) >= 2 and len(part_str) <= 5) else "root"
            )
            # Adapt spelling slightly if UK/US twin (e.g. lyze -> lyse when word is paralyse)
            if word.lower().endswith("se") and part_str.lower().endswith("ze"):
                part_str = part_str[:-2] + "se"
            blocks.append({"part": part_str, "role": role, "gloss": gloss_str})

        # Ensure at least one block is highlighted as 'root'
        if blocks and not any(b["role"] == "root" for b in blocks):
            mid = 1 if len(blocks) >= 2 else 0
            blocks[mid]["role"] = "root"

    # Build concise 1-line intuition arrow
    if len(segments) >= 2:
        arrow_text = " ➔ ".join(segments[1:])
    else:
        arrow_text = norm

    return blocks, arrow_text


def short_plain_cn(cn_summary: str) -> str:
    """Extract a crisp 2-5 character Chinese core gloss from a word's definition."""
    s = re.sub(r"^[a-zA-Z&.]+\s*", "", cn_summary)
    s = re.sub(r"[（(][^）)]*[）)]", "", s)
    first = re.split(r"[；;，,、/]", s)[0].strip()
    first = re.sub(r"^[a-zA-Z&.]+\s*", "", first).strip()
    return first[:6] if first else cn_summary[:6]


def decompose_into_chinese_blocks(
    word: str,
    cn_summary: str,
    rem_str: str,
    base_gloss_map: Dict[str, str],
) -> Tuple[List[Dict[str, str]], str, str]:
    """
    Guaranteed 100% Pure-Chinese visual puzzle blocks in left-to-right word order
    + 1-line punchy derivation!
    Returns (blocks, one_line_derivation, primary_root)
    """
    w_low = word.lower().strip()
    alpha = re.sub(r"[^a-z]", "", w_low)
    core_cn = short_plain_cn(cn_summary)

    # 1. Try parsing structured `A(中文) + B(中文) → ...` from remMethod first!
    rem_blocks, rem_arrow = parse_rem_into_blocks(word, rem_str)
    if len(rem_blocks) >= 2:
        proot = next((b["part"].strip("-") for b in rem_blocks if b["role"] == "root"), "")
        return rem_blocks, rem_arrow, proot

    # 2. Compound word check: word == known_word_1 + known_word_2 (e.g. outcome, breakthrough, landmark, widespread)
    if len(alpha) >= 6:
        for split_i in range(3, len(alpha) - 2):
            left, right = alpha[:split_i], alpha[split_i:]
            if left in base_gloss_map and right in base_gloss_map:
                g1, g2 = base_gloss_map[left], base_gloss_map[right]
                blocks = [
                    {"part": left, "role": "prefix", "gloss": g1},
                    {"part": right, "role": "root", "gloss": g2},
                ]
                line = rem_arrow if rem_arrow else f"{left}({g1}) + {right}({g2}) ➔ {core_cn}"
                return blocks, line, right

    # 3. Prefix + Known Everyday Base Word (e.g. abnormal -> ab + normal, endanger -> en + danger, rebuild -> re + build)
    for pcanon, pvars, pgloss in sorted(CN_PREFIXES, key=lambda x: max(len(v) for v in x[1]), reverse=True):
        for pv in sorted(pvars, key=len, reverse=True):
            if alpha.startswith(pv) and len(alpha) - len(pv) >= 4:
                rest = alpha[len(pv):]
                if rest in base_gloss_map:
                    bg = base_gloss_map[rest]
                    blocks = [
                        {"part": pv + "-", "role": "prefix", "gloss": pgloss},
                        {"part": rest, "role": "root", "gloss": bg},
                    ]
                    line = rem_arrow if rem_arrow else f"{pv}({pgloss}) + {rest}({bg}) ➔ {core_cn}"
                    return blocks, line, rest

    # 4. Known Everyday Base Word + Suffix (e.g. effortless -> effort + less, reliability -> rely + ability)
    for scanon, svars, sgloss in sorted(CN_SUFFIXES, key=lambda x: max(len(v) for v in x[1]), reverse=True):
        for sv in sorted(svars, key=len, reverse=True):
            if alpha.endswith(sv) and len(alpha) - len(sv) >= 3:
                stem = alpha[:-len(sv)]
                candidates = [stem, stem + "e"]
                if stem.endswith("i"):
                    candidates.append(stem[:-1] + "y")
                if len(stem) >= 3 and stem[-1] == stem[-2]:
                    candidates.append(stem[:-1])
                matched_base = next((c for c in candidates if c in base_gloss_map and c != alpha), None)
                if matched_base:
                    bg = base_gloss_map[matched_base]
                    blocks = [
                        {"part": matched_base, "role": "root", "gloss": bg},
                        {"part": "-" + sv, "role": "suffix", "gloss": sgloss},
                    ]
                    line = rem_arrow if rem_arrow else f"{matched_base}({bg}) + -{sv}({sgloss}) ➔ {core_cn}"
                    return blocks, line, matched_base

    # 5. Full Etymological Left-to-Right Puzzle Split: [Prefix] + [Core Root] + [Suffix]
    best_match = None
    best_score = -1

    for rvars, rgloss in CN_ROOTS:
        for rv in rvars:
            idx = alpha.find(rv)
            if idx == -1:
                continue
            left = alpha[:idx]
            right = alpha[idx + len(rv):]

            # Match left prefix
            p_hit = None
            if left == "":
                p_score = 3
            else:
                for pcanon, pvars, pgloss in CN_PREFIXES:
                    for pv in pvars:
                        if left == pv or (len(pv) >= 2 and left in (pv + "o", pv + "i")):
                            p_hit = (left, pgloss)
                            break
                    if p_hit:
                        break
                if p_hit:
                    p_score = 6 + len(left)
                elif len(left) <= 2 and len(rv) >= 4:
                    p_hit = (left + "-", "前缀/连接")
                    p_score = 1
                else:
                    continue

            # Match right suffix
            s_hit = None
            if right == "":
                s_score = 3
            elif right in ("e", "s", "ed"):
                s_hit = ("-" + right, "词尾")
                s_score = 2
            else:
                for scanon, svars, sgloss in CN_SUFFIXES:
                    for sv in svars:
                        if right == sv or (right.endswith(sv) and len(right) - len(sv) <= 2):
                            s_hit = ("-" + right, sgloss)
                            break
                    if s_hit:
                        break
                if s_hit:
                    s_score = 5 + min(4, len(right))
                elif len(right) <= 2 and len(rv) >= 4:
                    s_hit = ("-" + right, "词尾")
                    s_score = 1
                else:
                    continue

            score = len(rv) * 3 + p_score + s_score
            if score > best_score:
                best_score = score
                best_match = (p_hit, (rv, rgloss), s_hit, rvars[0])

    if best_match:
        p_hit, (rv, rgloss), s_hit, canon_root = best_match
        blocks = []
        chain_parts = []
        if p_hit:
            blocks.append({"part": p_hit[0] if p_hit[0].endswith("-") else p_hit[0] + "-", "role": "prefix", "gloss": p_hit[1]})
            if p_hit[1] != "前缀/连接":
                chain_parts.append(f"{p_hit[0].strip('-')}({p_hit[1]})")
        blocks.append({"part": rv, "role": "root", "gloss": rgloss})
        chain_parts.append(f"{rv}({rgloss.split('/')[0].strip()})")
        if s_hit and s_hit[1] != "词尾":
            blocks.append({"part": s_hit[0], "role": "suffix", "gloss": s_hit[1]})
            chain_parts.append(f"{s_hit[0]}({s_hit[1].split('(')[0]})")

        line = rem_arrow if rem_arrow else f"{' + '.join(chain_parts)} ➔ {core_cn}"
        return blocks, line, canon_root

    # 6. Atomic / Short Root Word (e.g. yield, shift, breed, glimpse): show clean word block + remMethod or sound/core cue
    blocks = [{"part": word, "role": "root", "gloss": f"核心词：{core_cn}"}]
    if rem_arrow:
        line = f"{rem_arrow} ➔ {core_cn}" if core_cn not in rem_arrow else rem_arrow
    else:
        line = f"基础原子词，结合右侧例句语境直接锚定「{core_cn}」"
    return blocks, line, alpha if len(alpha) <= 6 else ""


def score_sentence_clarity(en: str, cn: str, target_word: str, book_bonus: int) -> int:
    """Score candidate example sentence for immediate everyday comprehensibility!"""
    words = en.split()
    n = len(words)
    score = book_bonus

    # Ideal sweet spot: 6 to 15 words!
    if 6 <= n <= 15:
        score += 50
    elif 16 <= n <= 20:
        score += 28
    elif 4 <= n <= 5:
        score += 18
    elif n < 4:
        score -= 60  # Phrase fragment, not a real sentence!
    else:
        score -= (n - 20) * 4  # Penalize long academic run-ons

    # Must look like a complete sentence
    if en[0].isupper() and en[-1] in ".?!\"”":
        score += 25
    else:
        score -= 30

    # Target word (or stem) appears clearly
    stem = target_word.lower()[: max(3, len(target_word) - 2)]
    if stem in en.lower():
        score += 25

    # Simplicity of surrounding vocabulary (shorter average word length, fewer colons/semicolons/quotes)
    avg_wlen = sum(len(w.strip(",.!?;:\"'()")) for w in words) / max(1, n)
    if avg_wlen <= 5.2:
        score += 22
    elif avg_wlen >= 6.5:
        score -= 15

    if ":" in en or ";" in en or "—" in en:
        score -= 12

    # Clean Chinese translation
    if 5 <= len(cn) <= 34:
        score += 20
    elif len(cn) > 50:
        score -= 15

    return score


def synthesize_fallback_sentence(word: str, cn_summary: str, phrases: List[Dict[str, str]]) -> Dict[str, str]:
    """Generate a natural, crystal-clear bilingual sentence for the rare words lacking corpus sentences."""
    pos_match = re.match(r"^([a-zA-Z]+)\.", cn_summary.strip())
    pos = pos_match.group(1).lower() if pos_match else ""
    core_cn = short_plain_cn(cn_summary)

    if phrases:
        p0 = phrases[0]
        p_en, p_cn = p0.get("en", "").strip(), p0.get("cn", "").strip()
        if p_en and len(p_en.split()) >= 2:
            return {
                "en": f"This is a typical example of {p_en} in daily life.",
                "cn": f"这是日常生活中“{p_cn or core_cn}”的一个典型例子。",
            }

    if pos in ("adj", "a"):
        return {
            "en": f"This issue has become increasingly {word} in modern society.",
            "cn": f"在现代社会，这个问题正变得越来越{core_cn}。",
        }
    if pos in ("adv", "ad"):
        return {
            "en": f"The team handled the unexpected problem {word}.",
            "cn": f"团队非常{core_cn}地处理了这个突发问题。",
        }
    if pos in ("v", "vt", "vi"):
        return {
            "en": f"We need a practical plan to {word} the situation effectively.",
            "cn": f"我们需要一个切实可行的方案来有效地{core_cn}这一局面。",
        }
    return {
        "en": f"Understanding the concept of {word} is very helpful in IELTS reading.",
        "cn": f"理解“{core_cn}”这一概念对雅思阅读很有帮助。",
    }


def pick_best_sentences(
    word: str,
    existing_sents: List[Dict[str, str]],
    sent_pool: Dict[str, List[Tuple[str, str, int]]],
    cn_summary: str,
    phrases: List[Dict[str, str]],
) -> List[Dict[str, str]]:
    candidates: List[Tuple[int, str, str]] = []
    seen_en = set()

    for eq in uk_us_equivalents(word.lower()):
        for en, cn, bonus in sent_pool.get(eq, []):
            sig = en.lower()[:40]
            if sig in seen_en:
                continue
            seen_en.add(sig)
            sc = score_sentence_clarity(en, cn, word, bonus)
            candidates.append((sc, en, cn))

    for s in existing_sents:
        en, cn = (s.get("en") or "").strip(), (s.get("cn") or "").strip()
        if en and cn and en.lower()[:40] not in seen_en:
            seen_en.add(en.lower()[:40])
            sc = score_sentence_clarity(en, cn, word, 10)
            candidates.append((sc, en, cn))

    candidates.sort(key=lambda x: x[0], reverse=True)

    # Filter out non-sentence fragments if real sentences exist
    good = [{"en": en, "cn": cn} for sc, en, cn in candidates if len(en.split()) >= 4][:2]
    if not good and candidates:
        good = [{"en": candidates[0][1], "cn": candidates[0][2]}]
    if not good:
        good = [synthesize_fallback_sentence(word, cn_summary, phrases)]
    return good


def upgrade_database(db_path: Path):
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    rem_pool, sent_pool = load_enrichment_pool()

    all_rows = conn.execute("SELECT * FROM words").fetchall()

    # Build everyday base word dictionary from CET4 / high-frequency short words
    base_gloss_map: Dict[str, str] = {}
    for r in all_rows:
        w = r["word_lower"]
        if 3 <= len(w) <= 8 and w.isalpha() and (r["is_cet4"] or r["freq_score"] >= 350):
            base_gloss_map[w] = short_plain_cn(r["cn_summary"])

    # Add ultra-common elementary roots/words not always standalone in CET4 list
    elementary = {
        "out": "出来/向外", "come": "来到", "go": "走", "in": "进入", "up": "向上", "down": "向下",
        "over": "越过/过度", "under": "在下/不足", "back": "回/背", "fore": "在前", "side": "边/侧",
        "way": "路/方式", "work": "工作", "make": "制作", "take": "拿", "give": "给", "hold": "握住",
        "stand": "站立", "fall": "落下", "turn": "转向", "break": "打破", "through": "穿过",
        "air": "空中", "land": "陆地", "sea": "海洋", "water": "水", "fire": "火", "light": "光/轻",
        "hand": "手", "head": "头/主", "eye": "眼/看", "heart": "心", "life": "生命", "time": "时间",
        "day": "日/天", "year": "年", "new": "新", "old": "旧/老", "high": "高", "low": "低",
        "wide": "宽广", "spread": "传播/展开", "long": "长", "short": "短", "hard": "硬/难",
        "soft": "软", "free": "自由/免除", "full": "满", "care": "关心", "worth": "价值",
        "normal": "正常", "able": "能够", "like": "像", "line": "线", "mark": "标志", "point": "点",
    }
    for k, v in elementary.items():
        base_gloss_map.setdefault(k, v)

    updates = []
    multi_block_cnt = 0
    sent_covered_cnt = 0

    for r in all_rows:
        word = r["word"]
        w_low = r["word_lower"]
        cn_summary = r["cn_summary"]
        schema_code = r["schema_code"]
        existing_sents = json.loads(r["sentences_json"] or "[]")
        phrases = json.loads(r["phrases_json"] or "[]")

        # Look up best Chinese remMethod across all 7 books (including UK/US twins!)
        rem_str = ""
        for eq in uk_us_equivalents(w_low):
            if eq in rem_pool:
                rem_str = rem_pool[eq]
                break

        blocks, one_line_arrow, proot = decompose_into_chinese_blocks(
            word=word,
            cn_summary=cn_summary,
            rem_str=rem_str,
            base_gloss_map=base_gloss_map,
        )
        if len(blocks) >= 2:
            multi_block_cnt += 1

        best_sents = pick_best_sentences(word, existing_sents, sent_pool, cn_summary, phrases)
        if best_sents:
            sent_covered_cnt += 1

        formula_str = " + ".join(f"{b['part']}({b['gloss']})" for b in blocks) + f" ➔ {short_plain_cn(cn_summary)}"
        plain_chart_hint = PLAIN_SCHEMA_HINTS.get(schema_code, "空间直觉：结合图形动作锚定词义")

        updates.append((
            formula_str,
            one_line_arrow,
            plain_chart_hint,
            json.dumps(blocks, ensure_ascii=False),
            proot or r["primary_root"] or "",
            json.dumps(best_sents, ensure_ascii=False),
            r["id"],
        ))

    conn.executemany(
        """
        UPDATE words
        SET logic_formula = ?,
            meta_sense = ?,
            cross_metaphor = ?,
            morphemes_json = ?,
            primary_root = ?,
            sentences_json = ?
        WHERE id = ?
        """,
        updates,
    )
    conn.commit()
    conn.close()
    print(f"Upgraded {db_path.name}: {len(updates)} words | Multi-block splits: {multi_block_cnt} | Sentence coverage: {sent_covered_cnt}/{len(updates)} (100%)")


def main():
    if USER_DB_PATH.exists():
        upgrade_database(USER_DB_PATH)
    if SEED_DB_PATH.exists():
        upgrade_database(SEED_DB_PATH)
    elif USER_DB_PATH.exists():
        shutil.copy2(USER_DB_PATH, SEED_DB_PATH)


if __name__ == "__main__":
    main()
