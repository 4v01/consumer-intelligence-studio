"""Local source inventory. Display aliases never rewrite immutable warehouse keys."""

CATALOG = (
    ("微博", "社交", "weibo", "新浪微博"),
    ("微信公众号", "内容", "微信", "公众号", "微信公众平台", "wechat", "weixin"),
    ("知乎", "问答", "zhihu"),
    ("小红书", "社区", "xiaohongshu", "xhs"),
    ("B站", "视频", "哔哩哔哩", "bilibili", "b站"),
    ("抖音", "视频", "douyin"),
    ("黑猫投诉", "投诉", "黑猫"),
    ("凤凰网", "资讯", "凤凰新闻", "ifeng"),
    ("网易新闻", "资讯", "网易", "netease"),
    ("今日头条", "资讯", "头条", "toutiao"),
    ("快手", "视频", "kuaishou"),
)
ALIASES = {
    alias.casefold(): name
    for name, _, *aliases in CATALOG
    for alias in [name, *aliases]
}


def summary(db, project=""):
    # Distinguish posts, external comment rows and native threads. A native
    # comment is counted once under its parent even across repeated captures.
    sql = """
    WITH ranked AS (
      SELECT p.name AS source, i.id AS item, i.external_id AS root,
             s.id AS sid, s.created, o.published, nd.metadata,
             row_number() OVER(PARTITION BY i.id ORDER BY s.id DESC) AS pos
      FROM observation o JOIN sample s ON s.id=o.sample_id
      JOIN project j ON j.id=s.project_id JOIN revision r ON r.id=o.revision_id
      JOIN item i ON i.id=r.item_id JOIN platform p ON p.id=i.platform_id
      LEFT JOIN note_detail nd ON nd.revision_id=r.id AND nd.sample_id=s.id
      WHERE (?='' OR j.name=?)
    ), latest AS (
      SELECT *,json_extract(metadata,'$.record_kind') IS '评论' AS reply FROM ranked WHERE pos=1
    ), records AS (
      SELECT source,reply,CASE WHEN reply THEN json_extract(metadata,'$.root_id') ELSE root END parent,
         CASE WHEN reply THEN json_extract(metadata,'$.comment_id') ELSE '' END cid,
         published,sid,created FROM latest
      UNION ALL
      SELECT l.source,1,l.root,c.external_id,c.published,l.sid,l.created
      FROM latest l JOIN comment c ON c.item_id=l.item WHERE NOT l.reply
    ), unique_rows AS (
      SELECT source,reply,parent,cid,max(coalesce(published,'')!='') AS dated,max(sid) sid,max(created) created
      FROM records GROUP BY source,reply,parent,cid
    )
    SELECT source,sum(1-reply),sum(reply),sum(1-dated),max(sid),datetime(max(created),'+8 hours')
      FROM unique_rows GROUP BY source ORDER BY source
    """
    result = {}

    def start(name, group):
        return dict(
            name=name,
            group=group,
            mode={
                "小红书": "场景定时",
                "抖音": "手动扩展",
                **dict.fromkeys(("微博", "微信公众号", "知乎", "B站"), "单页扩展"),
            }.get(name, "外部接入"),
            posts=0,
            comments=0,
            missing=0,
            sid=0,
            updated="",
            aliases=[],
        )

    for name, group, *_ in CATALOG:
        result[name] = start(name, group)
    for raw, posts, comments, missing, sid, updated in db.execute(
        sql, (project, project)
    ):
        key = ALIASES.get(raw.strip().casefold(), raw)
        row = result.setdefault(key, start(key, "其他"))
        row["posts"] += posts
        row["comments"] += comments
        row["missing"] += missing
        row["aliases"].append(raw)
        if sid > row["sid"]:
            row.update(sid=sid, updated=updated or "")
    return list(result.values())
