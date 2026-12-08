import html
import json
import re
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sources = json.loads((BASE / "sources.json").read_text(encoding="utf-8"))["sources"]
items = []

def clean(value):
    value = html.unescape(re.sub(r"<[^>]+>", " ", value or ""))
    return re.sub(r"\\s+", " ", value).strip()

def parse_date(raw):
    if not raw:
        return datetime.now(timezone.utc)
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(timezone.utc)
        except Exception:
            return datetime.now(timezone.utc)

for src in sources:
    try:
        req = urllib.request.Request(src["url"], headers={"User-Agent": "TechRadarFeed/2.0"})
        raw = urllib.request.urlopen(req, timeout=25).read()
        root = ET.fromstring(raw)
        entries = root.findall(".//item")
        if not entries:
            entries = root.findall(".//{http://www.w3.org/2005/Atom}entry")
        for entry in entries[:12]:
            def val(tag, ns=None):
                node = entry.find(tag) if ns is None else entry.find("{" + ns + "}" + tag)
                return node.text.strip() if node is not None and node.text else ""
            title = clean(val("title"))
            link = val("link")
            if not link:
                node = entry.find("{http://www.w3.org/2005/Atom}link")
                link = node.attrib.get("href", "") if node is not None else ""
            desc = clean(val("description") or val("summary", "http://www.w3.org/2005/Atom") or val("content", "http://www.w3.org/2005/Atom"))
            date_raw = val("pubDate") or val("published", "http://www.w3.org/2005/Atom") or val("updated", "http://www.w3.org/2005/Atom")
            dt = parse_date(date_raw)
            if (datetime.now(timezone.utc) - dt).total_seconds() > 30 * 86400:
                continue
            if title and link:
                items.append({
                    "title": title,
                    "summary": desc[:900] or "Consulta la publicación original para conocer los detalles.",
                    "why": "",
                    "url": link,
                    "date": dt.astimezone().strftime("%d/%m/%Y"),
                    "published_at": dt.isoformat(),
                    "source": src["name"],
                    "category": src["category"],
                    "type": "RSS"
                })
    except Exception as exc:
        print("No se pudo leer", src["name"], ":", exc)

# Deduplicate by normalized title, then build a balanced candidate pool.
seen = set()
unique = []
for item in items:
    key = re.sub(r"[^a-z0-9]", "", item["title"].lower())
    if key not in seen:
        seen.add(key)
        unique.append(item)
unique.sort(key=lambda item: item["published_at"], reverse=True)

# Interleave categories so one prolific RSS source cannot occupy the whole Gemini input.
buckets = {category: [] for category in ("ai", "android", "mix", "ios", "iosmix")}
for item in unique:
    buckets.setdefault(item["category"], []).append(item)
balanced = []
source_counts = {}
while len(balanced) < 75:
    added = False
    for category in ("ai", "android", "ios", "iosmix", "mix"):
        for candidate in buckets.get(category, []):
            if candidate in balanced:
                continue
            source = candidate["source"]
            if source_counts.get(source, 0) >= 8:
                continue
            balanced.append(candidate)
            source_counts[source] = source_counts.get(source, 0) + 1
            added = True
            break
        if len(balanced) >= 75:
            break
    if not added:
        break
unique = balanced
print("Candidatas recopiladas:", len(unique), "| por categoría:", {k: sum(1 for x in unique if x["category"] == k) for k in buckets})

def enrich_with_gemini(candidates):
    api_key = __import__("os").environ.get("GEMINI_API_KEY")
    if not api_key:
        print("GEMINI_API_KEY no está configurada; se publicarán extractos RSS sin análisis.")
        return candidates[:10]

    compact = [{
        "id": index,
        "title": item["title"],
        "source": item["source"],
        "date": item["date"],
        "category_hint": item["category"],
        "rss_excerpt": item["summary"][:650],
        "url": item["url"]
    } for index, item in enumerate(candidates)]

    prompt = (
        "Eres el editor de TECH RADAR, un radar tecnológico en español. "
        "Analiza exclusivamente la información proporcionada; no inventes datos, fechas, cifras, "
        "funciones ni consecuencias. Selecciona hasta 10 noticias relevantes para desarrolladores y personas "
        "interesadas en IA, Android e iOS. Reparte la selección entre las áreas disponibles: intenta incluir "
        "noticias de IA general, Android, IA + Android, iOS e IA + iOS cuando haya candidatas válidas; evita "
        "que una sola fuente o categoría monopolice el resultado (máximo 3 por categoría y 2 por fuente, "
        "salvo que no existan alternativas relevantes). No descartes noticias válidas de Apple o de IA solo "
        "por ser menos numerosas. Descarta duplicados, publicidad vacía y temas sin valor. Conserva investigación. "
        "Asigna exactamente una categoría: ai (IA general), android (desarrollo Android), mix (IA + Android), "
        "ios (desarrollo iOS) o iosmix (IA + iOS). Devuelve SOLO JSON válido con esta estructura: "
        '{"items":[{"id":0,"include":true,"category":"ai","summary":"Resumen claro en español, 2-3 frases.",'
        '"what_happened":"Qué ha ocurrido, en español.","why":"Por qué importa para el sector o los usuarios.",'
        '"who_affected":"A quién afecta o quién puede aprovecharlo.","practical":"Aplicación práctica o implicación para desarrolladores.",'
        '"type":"Lanzamiento, investigación, tutorial, documentación o actualidad"}]}. '
        "No incluyas noticias para las que el extracto no permita explicar con rigor lo ocurrido. "
        "No traduzcas nombres propios ni nombres oficiales de productos. Noticias:\\n"
        + json.dumps(compact, ensure_ascii=False)
    )
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}
    }
    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=100) as response:
            result = json.loads(response.read().decode("utf-8"))
        text = result["candidates"][0]["content"]["parts"][0]["text"].strip()
        text = re.sub(r"^\`\`\`(?:json)?\\s*|\\s*\`\`\`$", "", text)
        generated = json.loads(text)
        by_id = {int(row["id"]): row for row in generated.get("items", []) if "id" in row}
        enriched = []
        for index, original in enumerate(candidates):
            row = by_id.get(index)
            if not row or not row.get("include"):
                continue
            item = dict(original)
            # Keep the dedicated source lanes intact; Gemini may refine only the broad Google Developers lane.
            item["category"] = original["category"] if original["category"] in {"ai", "android", "ios", "iosmix"} else (row.get("category") if row.get("category") in {"ai", "android", "mix", "ios", "iosmix"} else original["category"])
            for field in ("summary", "what_happened", "why", "who_affected", "practical", "type"):
                value = row.get(field)
                if isinstance(value, str) and value.strip():
                    item[field] = value.strip()
            item["ai_enriched"] = True
            enriched.append(item)
        if not enriched:
            raise ValueError("Gemini no devolvió noticias válidas")
        enriched.sort(key=lambda item: item.get("published_at", ""), reverse=True)
        print("Noticias seleccionadas y analizadas por Gemini:", len(enriched))
        return enriched[:10]
    except Exception as exc:
        print("Error al analizar con Gemini; se usarán extractos RSS:", exc)
        return candidates[:10]

final_items = enrich_with_gemini(unique)
output = {
    "updated_at": datetime.now().astimezone().strftime("%d/%m/%Y %H:%M"),
    "items": final_items
}
(BASE / "feed.json").write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
print("Noticias publicadas:", len(final_items))
