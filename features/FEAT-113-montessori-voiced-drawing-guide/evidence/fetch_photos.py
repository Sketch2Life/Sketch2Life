"""FEAT-113: one openly licensed photo candidate per drawing step, from Wikimedia Commons."""
import json, pathlib, re, time, urllib.parse, urllib.request

OUT = pathlib.Path(__file__).resolve().parents[1] / "assets" / "generated" / "photos"
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Sketch2LifeEducationApp/1.0 (educational drawing guide)"}
QUERIES = {
    "airplane": ["airliner fuselage", "airplane wing", "airplane wing seen from window", "airplane vertical stabilizer tail", "airplane horizontal stabilizer tail", "airplane passenger windows", "airliner cockpit windows"],
    "bicycle": ["bicycle rear wheel", "bicycle frame", "bicycle handlebar fork", "bicycle front wheel", "bicycle saddle", "bicycle pedal", "bicycle basket"],
    "boat": ["sailboat hull", "sailboat mast", "sailboat mainsail", "sailboat jib sail", "sailboat flag", "boat porthole", "sea waves boat"],
    "car": ["sedan car side view", "car wheel tire", "car axle wheel hub", "car windows", "car door handle", "car headlight", "road asphalt"],
    "cat": ["domestic cat sitting full body", "cat head portrait", "cat ears", "cat eyes nose close up", "cat mouth", "cat whiskers", "cat paws", "cat tail"],
    "chef": ["chef jacket", "chef cooking in kitchen", "chef hat toque", "chef cooking kitchen", "chef neckerchief", "chef jacket buttons", "ladle kitchen"],
    "chicken": ["hen standing", "chicken head", "chicken back feathers", "rooster tail feathers", "rooster comb beak", "chicken feet", "chicken wing"],
    "dog": ["dog standing full body", "dog head muzzle", "dog ears", "dog eyes nose", "dog front paws", "dog hind legs", "dog tail wagging"],
    "doctor": ["doctor white coat", "doctor examining patient", "doctor working hospital", "doctor consultation", "white coat collar", "stethoscope", "doctor white coat pocket"],
    "elephant": ["african elephant standing", "elephant head", "elephant trunk", "elephant tusks", "elephant ear", "elephant front legs", "elephant hind legs", "elephant tail"],
    "firefighter": ["firefighter turnout gear", "firefighter helmet", "firefighter helmet close", "firefighter working", "firefighter reflective stripes", "fire hose", "fire hose water spray"],
    "fish": ["goldfish", "fish tail fin", "fish gills", "fish eye mouth", "fish dorsal fin", "fish pelvic anal fin", "fish scales close up"],
    "police": ["police officer uniform", "police officer on duty", "police cap", "police officer patrol", "police badge", "police uniform tie", "police uniform pocket"],
    "teacher": ["teacher classroom", "teacher teaching", "teacher classroom blackboard", "teacher explaining lesson", "teacher classroom students", "teacher reading book"],
    "train": ["steam locomotive front", "locomotive cab roof", "locomotive cab window", "steam locomotive chimney", "locomotive wheels", "locomotive driving wheel rod", "steam locomotive smoke", "railway track"],
}
OK_LICENSE = re.compile(r"^(cc0|public domain|pd|cc[- ]by(?:[- ]sa)?[- ]\d)", re.I)
BAD_TITLE = re.compile(r"\.(svg|gif|tif|tiff|webp|png)$|logo|icon|diagram|drawing|map|stamp|coat of arms|illustration|poster|wikimedia", re.I)


def api(params):
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    for _ in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
        except Exception:
            time.sleep(3)
    return {}


def strip(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def candidates(query):
    data = api({
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 14,
        "gsrsearch": f"filetype:bitmap {query}", "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime",
        "iiurlwidth": 720,
    })
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    for page in pages:
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        license_short = strip(meta.get("LicenseShortName", {}).get("value"))
        if BAD_TITLE.search(page["title"]) or info.get("mime") != "image/jpeg":
            continue
        if not OK_LICENSE.match(license_short) or info.get("width", 0) < 700:
            continue
        yield {
            "title": page["title"], "thumb": info["thumburl"], "page": info["descriptionurl"],
            "license": license_short, "license_url": strip(meta.get("LicenseUrl", {}).get("value")),
            "author": strip(meta.get("Artist", {}).get("value"))[:120] or "unknown",
        }


def main():
    provenance = {}
    for subject, queries in QUERIES.items():
        used = set()
        for index, query in enumerate(queries):
            chosen = next((c for c in candidates(query) if c["title"] not in used), None)
            key = f"{subject}-{index}"
            if not chosen:
                print("NONE", key, query)
                continue
            used.add(chosen["title"])
            target = OUT / f"{key}.jpg"
            req = urllib.request.Request(chosen["thumb"], headers=UA)
            for _ in range(4):
                try:
                    target.write_bytes(urllib.request.urlopen(req, timeout=60).read())
                    break
                except Exception:
                    time.sleep(4)
            provenance[key] = {"query": query, **chosen, "file": target.name, "bytes": target.stat().st_size if target.exists() else 0}
            print("ok", key, chosen["license"], chosen["title"][:60])
            time.sleep(0.4)
    (OUT.parent / "photos_provenance.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=1), "utf-8")
    print("total", len(provenance))


main()
