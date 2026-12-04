"""Relational index over the original, immutable per-run evidence."""
import json
from data import body

SCHEMA = """
CREATE TABLE IF NOT EXISTS media_family(name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS media_platform(name TEXT PRIMARY KEY, family TEXT NOT NULL REFERENCES media_family);
CREATE TABLE IF NOT EXISTS post_entity(platform TEXT REFERENCES media_platform, post TEXT, PRIMARY KEY(platform,post));
CREATE TABLE IF NOT EXISTS comment_entity(platform TEXT, post TEXT, comment TEXT, parent TEXT,
 PRIMARY KEY(platform,post,comment), FOREIGN KEY(platform,post) REFERENCES post_entity);
CREATE TABLE IF NOT EXISTS query_group(id INTEGER PRIMARY KEY,report INTEGER REFERENCES reports,slot INTEGER,name TEXT NOT NULL,UNIQUE(report,slot));
CREATE TABLE IF NOT EXISTS query_alias(id INTEGER PRIMARY KEY,group_id INTEGER REFERENCES query_group,term TEXT,UNIQUE(group_id,term));
CREATE TABLE IF NOT EXISTS query_hit(run INTEGER REFERENCES runs,alias INTEGER REFERENCES query_alias,platform TEXT,post TEXT,
 PRIMARY KEY(run,alias,platform,post), FOREIGN KEY(platform,post) REFERENCES post_entity);
CREATE INDEX IF NOT EXISTS query_hit_post ON query_hit(platform,post);
CREATE TABLE IF NOT EXISTS hit_index_version(version INTEGER PRIMARY KEY);
"""

def index(c,run,row):
    from reports import matches
    platform,post=row['platform'],str(row['id'])
    family='国内社媒' if platform in ('小红书','抖音') else '其他平台'
    c.execute('INSERT OR IGNORE INTO media_family VALUES(?)',(family,))
    c.execute('INSERT OR IGNORE INTO media_platform VALUES(?,?)',(platform,family))
    c.execute('INSERT OR IGNORE INTO post_entity VALUES(?,?)',(platform,post))
    for item in row.get('comment_sample') or []:
        if item.get('id'):
            c.execute('INSERT INTO comment_entity VALUES(?,?,?,?) ON CONFLICT(platform,post,comment) DO UPDATE SET parent=coalesce(excluded.parent,parent)',(platform,post,str(item['id']),item.get('parent')))
    task=c.execute('SELECT p.report,r.keyword,b.plan FROM parts p JOIN runs r ON r.id=p.run JOIN reports b ON b.id=p.report WHERE p.run=?',(run,)).fetchone()
    if not task:return
    report,term,raw=task
    plan=json.loads(raw)
    groups=plan.get('groups') or [dict(name='关键词',any=plan['terms'])]
    for slot,g in enumerate(groups):
        if term not in [a.strip() for a in g['any']]:continue
        text=body(row)
        if not matches(term,text) or any(not matches(t,text) for t in g.get('all',[])) or any(matches(t,text) for t in g.get('exclude',[])):continue
        c.execute('INSERT OR IGNORE INTO query_group(report,slot,name) VALUES(?,?,?)',(report,slot,g['name']))
        gid=c.execute('SELECT id FROM query_group WHERE report=? AND slot=?',(report,slot)).fetchone()[0]
        c.execute('INSERT OR IGNORE INTO query_alias(group_id,term) VALUES(?,?)',(gid,term))
        c.execute('INSERT OR IGNORE INTO query_hit SELECT ?,id,?,? FROM query_alias WHERE group_id=? AND term=?',(run,platform,post,gid,term))

def initialize(db):
    with db.connect() as c:
        c.executescript(SCHEMA)
        c.execute('BEGIN IMMEDIATE')
        if c.execute('SELECT 1 FROM hit_index_version WHERE version=1').fetchone():return
        for run,payload in c.execute('SELECT run,payload FROM hits'):
            index(c,run,json.loads(payload))
        c.execute('INSERT INTO hit_index_version VALUES(1)')

def relations(db,report):
    with db.connect() as c:
        return c.execute('SELECT h.run,g.name,a.term,h.platform,h.post FROM query_hit h JOIN query_alias a ON a.id=h.alias JOIN query_group g ON g.id=a.group_id WHERE g.report=? ORDER BY h.run,g.slot,h.post',(report,)).fetchall()
