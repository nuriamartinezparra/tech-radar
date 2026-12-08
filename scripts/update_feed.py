import json, re, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]
sources=json.loads((BASE/"sources.json").read_text(encoding="utf-8"))["sources"]
items=[]
def clean(s):
    return re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",s or "")).strip()
for src in sources:
    try:
        req=urllib.request.Request(src["url"],headers={"User-Agent":"TechRadarFeed/1.0"})
        raw=urllib.request.urlopen(req,timeout=20).read()
        root=ET.fromstring(raw)
        entries=root.findall(".//item")
        if not entries:
            entries=root.findall(".//{http://www.w3.org/2005/Atom}entry")
        for e in entries[:12]:
            def val(tag, ns=None):
                n=e.find(tag) if ns is None else e.find("{"+ns+"}"+tag)
                return n.text.strip() if n is not None and n.text else ""
            title=clean(val("title"))
            link=val("link")
            if not link:
                n=e.find("{http://www.w3.org/2005/Atom}link")
                link=n.attrib.get("href","") if n is not None else ""
            desc=clean(val("description") or val("summary","http://www.w3.org/2005/Atom") or val("content","http://www.w3.org/2005/Atom"))
            date_raw=val("pubDate") or val("published","http://www.w3.org/2005/Atom") or val("updated","http://www.w3.org/2005/Atom")
            try:
                dt=parsedate_to_datetime(date_raw) if date_raw else datetime.now(timezone.utc)
                if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
                if (datetime.now(timezone.utc)-dt).total_seconds()>14*86400: continue
                date=dt.astimezone().strftime("%d/%m/%Y")
            except Exception:
                date=date_raw[:16]
            if title and link:
                items.append({"title":title,"summary":desc[:650] or "Consulta la publicación original para conocer los detalles.","why":"Revisa la fuente original para valorar su impacto en tus proyectos y herramientas.","url":link,"date":date,"source":src["name"],"category":src["category"],"type":"RSS"})
    except Exception as ex:
        print("No se pudo leer",src["name"],":",ex)
# Deduplicate by normalized title; newest feeds are processed first.
seen=set(); unique=[]
for x in items:
    key=re.sub(r"[^a-z0-9]","",x["title"].lower())
    if key not in seen:
        seen.add(key); unique.append(x)
unique=unique[:80]
out={"updated_at":datetime.now().astimezone().strftime("%d/%m/%Y %H:%M"),"items":unique}
(BASE/"feed.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print("Noticias recopiladas:",len(unique))
