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
