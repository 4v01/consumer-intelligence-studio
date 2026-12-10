"""Optional date-bounded public index discovery. Only original platform URLs survive."""
import json,os
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from collector import PLATFORMS,identity
def discover(platform,term,start,end):
    token=os.getenv("BRAVE_SEARCH_API_KEY")
    if not token:return [],""
    domain=PLATFORMS[platform][0]
    args=urlencode(dict(q=f"site:{domain} {term}",freshness=f"{start}to{end}",count=20))
    req=Request("https://api.search.brave.com/res/v1/web/search?"+args,headers={"Accept":"application/json","X-Subscription-Token":token})
    try:
        with urlopen(req,timeout=12) as resp:items=json.load(resp).get("web",{}).get("results",[])
        urls=list(dict.fromkeys(r['url'] for r in items if identity(platform,r.get('url',''))))
        return urls,f"日期索引候选 {len(urls)}；"
    except (OSError,ValueError,KeyError):
        return [],"日期索引不可用；"
