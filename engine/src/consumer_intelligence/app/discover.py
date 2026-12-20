"""Only explicitly selected hits enter the local workflow."""

from .. import crawler, feeds, monitor, searxng


def enqueue(db, project, results):
    project = project.strip()
    if (
        not 1 <= len(project) <= 120
        or not isinstance(results, list)
        or not 1 <= len(results) <= 30
    ):
        raise ValueError("填写项目名并选择 1–30 条结果")
    monitor.schema(db)
    with db:
        db.execute("BEGIN IMMEDIATE")
        queued = 0
        leads = {}
        registered = set()
        for (post,) in db.execute(
            "SELECT post FROM crawler_job WHERE project=? AND kind='detail'", (project,)
        ):
            registered.add(crawler.identity(post)[:2])
        for raw in results:
            row = searxng.normalize(raw) if isinstance(raw, dict) else None
            if not row:
                raise ValueError("请重新搜索后选择有效链接")
            source, key = row["source"], row["external_id"]
            if (source, key) in registered:
                continue
            dest = project + " · 网页线索" if source == "网页线索" else project
            if db.execute(
                """SELECT 1 FROM platform p JOIN item i ON i.platform_id=p.id
                JOIN revision r ON r.item_id=i.id JOIN observation o ON o.revision_id=r.id
                JOIN sample s ON s.id=o.sample_id JOIN project j ON j.id=s.project_id
                WHERE p.name=? AND i.external_id IN (?,?) AND j.name IN (?,?) LIMIT 1""",
                (source, key, key.removeprefix("post:"), project, dest),
            ).fetchone():
                continue
            if source == "网页线索":
                leads.setdefault(key, row)
                continue
            job = crawler.job(project, row["url"], "detail")
            db.execute(
                "INSERT INTO crawler_job VALUES(?,?,?)",
                (project, job["post_url"], "detail"),
            )
            db.execute(
                "INSERT OR IGNORE INTO task(id,name) VALUES(?,?)",
                (monitor.digest(monitor.task_key(job)), monitor.job_name(job)),
            )
            registered.add((source, key))
            queued += 1
        if leads:
            rows = list(leads.values())
            feeds.ingest_rows(
                db, project + " · 网页线索", rows, {k: k for k in rows[0]}
            )
        return dict(
            queued=queued, leads=len(leads), skipped=len(results) - queued - len(leads)
        )
