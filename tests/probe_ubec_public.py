#!/usr/bin/env python3
"""Inspect the public UBEC website's HTML discovery surface (no personal data)."""
from urllib.request import Request, urlopen
import re, html
u="https://ubec.gov.ng/"
with urlopen(Request(u,headers={"User-Agent":"Mozilla/5.0 EduAtlas-source-diagnostic","Accept":"text/html"}),timeout=25) as r:
    raw=r.read(1200000).decode("utf-8","replace")
    print("Final URL:",r.geturl(),"Content type:",r.headers.get("Content-Type"),"Bytes:",len(raw))
print("Opening snippet:",repr(raw[:900]))
print("News path counts:",raw.lower().count("/news"),"RSS:",raw.lower().count("application/rss"))
print("Relevant HTML hrefs:")
for x in re.findall(r"""href\s*=\s*["']([^"'<>]+)["']""",raw,re.I)[:70]:
    print("href",html.unescape(x)[:180])
print("Script references:")
for x in re.findall(r"""src\s*=\s*["']([^"'<>]+)["']""",raw,re.I)[:30]:
    print("src",html.unescape(x)[:180])
print("API words:",{k:raw.lower().count(k) for k in ["__next_data__","_next/static","/api/","news","article","latest"]})

from urllib.parse import urljoin
scripts = re.findall(r"""<script[^>]+src=["']([^"']+)["']""", raw, re.I)
for path in scripts[:3]:
    if path.startswith("/") and path.endswith(".js"):
        u=urljoin("https://ubec.gov.ng/",path)
        with urlopen(Request(u,headers={"User-Agent":"Mozilla/5.0","Accept":"application/javascript"}),timeout=25) as response:
            code=response.read(3500000).decode("utf-8","replace")
        print("PUBLIC APP BUNDLE:",u,"size",len(code))
        for word in ["api.ubec","/api/","axios.create","fetch(","/news","/articles","/posts","news/","baseURL","VITE_"]:
            matches=list(re.finditer(re.escape(word),code,re.I))
            print("word",word,"count",len(matches))
            for match in matches[:4]:
                print("context",repr(code[max(0,match.start()-100):match.end()+180]))
        hosts=sorted(set(re.findall(r"https?://[a-zA-Z0-9._:/?&=%-]{4,130}",code)))
        print("Candidate API hosts:",[h[:150] for h in hosts if "ubec" in h or "api" in h][:45])

        print("Likely publication API paths:")
        quoted = sorted(set(re.findall(r"""[`"'](/?[a-zA-Z0-9_/-]*(?:blog|news|media)[a-zA-Z0-9_/?=&-]*)[`"']""",code,re.I)))
        print(quoted[:100])
        for needle in ["blogs", "blog", "news"]:
            filtered=[]
            for m in re.finditer(re.escape(needle),code,re.I):
                snippet=code[max(0,m.start()-180):m.end()+210]
                if ("au(" in snippet or "iu(" in snippet or "ru." in snippet) and "api" not in snippet.lower()[:60]:
                    filtered.append(snippet)
            print("PUBLISHER_CALLS",needle,len(filtered))
            for x in filtered[:16]:
                print("CANDIDATE",repr(x))
