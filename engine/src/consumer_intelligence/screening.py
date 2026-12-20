"""Explainable source screening. Flags require review and never assert employment."""

import re
import unicodedata

from functools import lru_cache

GROUPS = {
    "合作披露": (
        "品牌合作",
        "商业合作",
        "赞助内容",
        "受邀体验",
        "品牌邀约",
        "感谢品牌方",
        "广告合作",
        "有偿推广",
        "品牌赠送",
        "品牌寄送",
        "合作推广",
        "付费推广",
        "#广告",
        "报备笔记",
    ),
    "销售招揽": (
        "欢迎到店",
        "欢迎进店",
        "到店找我",
        "来店找我",
        "到柜找我",
        "私信下单",
        "私信拿价",
        "私信询价",
        "私我下单",
        "找我下单",
        "找我拿货",
        "可代购",
        "支持邮寄",
        "可邮寄",
        "欢迎咨询",
        "欢迎私信",
        "联系我们",
        "预约到店",
        "加我微信",
        "专柜直发",
        "本店现货",
        "本柜现货",
        "本店有售",
        "本店在售",
        "来店试戴",
    ),
    "自述从业": (
        "作为柜姐",
        "我是柜姐",
        "作为柜哥",
        "我是柜哥",
        "我是导购",
        "作为导购",
        "我们门店",
        "我们专柜",
        "店员日常",
        "柜姐日常",
        "柜哥日常",
        "导购日常",
        "我们柜台",
    ),
    "创作署名": (
        "美术设计:",
        "美术指导:",
        "布景设计:",
        "做的美术",
        "商业摄影:",
        "广告拍摄",
        "为品牌拍摄",
        "视觉策划:",
        "视觉设计:",
        "商业拍摄",
    ),
    "活动话题": (
        "#用soinlove说爱",
        "#soinlove七夕",
        "#soinlove双十一",
        "#soinlove情人节",
        "#soinlove520",
    ),
    "产品描述": (
        "主题",
        "搭配",
        "设计",
        "系列",
        "工艺",
        "肌理",
        "镶嵌",
        "层次感",
        "开口设计",
        "材质",
        "质感",
    ),
    "推介表达": (
        "适合喜欢",
        "专属仪式感",
        "送礼首选",
        "不容错过",
        "值得入手",
        "完美诠释",
        "必入款",
        "限定发售",
        "新品上市",
        "全新上市",
    ),
}
LEXICON = [(phrase, group) for group, phrases in GROUPS.items() for phrase in phrases]
@lru_cache(maxsize=1)
def matcher():
    try:
        from ahocorasick_rs import AhoCorasick
    except ImportError:
        return None
    return AhoCorasick([word for word, _ in LEXICON])


def __getattr__(name):
    if name == "ENGINE":
        return matcher()
    raise AttributeError(name)


TAG = re.compile(r"#[^#\s]+")
PROMOTIONAL = re.compile(
    "推广|广告|营销|品牌方|商业合作|导购|商家|员工|软广|创作合作|品牌自营|商务合作"
)


def screen(headline, content, *, engine=...):
    if engine is ...:
        engine = matcher()
    text = unicodedata.normalize("NFKC", headline + "\n" + content).lower()
    if not TAG.sub("", text).strip():
        return "信息不足", "仅话题或无文字"
    if engine is None:
        indexes = [i for i, (word, _) in enumerate(LEXICON) if word in text]
    else:
        indexes = sorted(
            {i for i, _, _ in engine.find_matches_as_indexes(text, overlapping=True)}
        )
    matches = {}
    for i in indexes:
        word, group = LEXICON[i]
        matches.setdefault(group, []).append(word)
    for group in ("合作披露", "销售招揽", "自述从业", "创作署名", "活动话题"):
        if group in matches:
            return group, "、".join(matches[group][:3])
    if len(matches.get("产品描述", [])) >= 2 and matches.get("推介表达"):
        return "疑似推介", "、".join(matches["产品描述"][:2] + matches["推介表达"][:2])
    return "未见线索", ""


def annotate(frame):
    flags = [screen(row.headline, row.content) for row in frame.itertuples()]
    frame["source_signal"] = [x for x, _ in flags]
    frame["source_evidence"] = [x for _, x in flags]
    frame["source_hold"] = [bool(x) for _, x in flags]
    if "content_type" in frame:
        model = frame.content_type.str.contains(PROMOTIONAL, na=False)
        frame.loc[model & ~frame.source_hold, "source_signal"] = "模型标记推广"
        frame.loc[model, "source_hold"] = True
    frame["auto_isolate"] = False
    if "account_signal" in frame:
        account = frame.account_signal.isin(["品牌同名", "疑似门店销售"])
        frame.loc[account, "source_signal"] = frame.loc[account, "account_signal"]
        frame.loc[account, "source_evidence"] = frame.loc[
            account, "account_signal"
        ].map({"品牌同名": "昵称与目标品牌同名", "疑似门店销售": "昵称同时包含品牌与门店、地址或岗位词"})
        frame.loc[account, "source_hold"] = True
        frame.loc[account, "auto_isolate"] = True
    return frame
