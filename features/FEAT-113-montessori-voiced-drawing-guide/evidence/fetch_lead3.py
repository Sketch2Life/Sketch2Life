"""FEAT-113: the lead photo of each subject's Wikipedia article, with its Commons licence."""
import json, pathlib, re, time, urllib.parse, urllib.request

OUT = pathlib.Path(__file__).resolve().parents[1] / "assets" / "generated" / "lead"
OUT.mkdir(parents=True, exist_ok=True)
PF = OUT.parent / "lead_provenance.json"
UA = {"User-Agent": "Sketch2LifeEducationApp/1.0 (educational drawing guide)"}
ARTICLES = {
    "cat": "Cat", "dog": "Dog", "chicken": "Chicken", "fish": "Goldfish", "elephant": "African bush elephant",
    "car": "Car", "bicycle": "Bicycle", "boat": "Yacht", "train": "Steam locomotive", "airplane": "Airliner",
    "doctor": "General practitioner", "teacher": "Teacher", "chef": "Chef's uniform", "firefighter": "Firefighter", "police": "Police officer",
    "rabbit": "Domestic rabbit", "duck": "Mallard", "bus": "Bus", "truck": "Truck", "astronaut": "Astronaut", "farmer": "Farmer",
}


def get(url):
    for _ in range(5):
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read()
            if data.strip():
                return data
        except Exception:
            pass
        time.sleep(8)
    raise RuntimeError("no answer: " + url[:80])


def strip(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def first_page(url):
    return next(iter(json.loads(get(url))["query"]["pages"].values()))


def one(subject, article):
    q = urllib.parse.urlencode({"action": "query", "format": "json", "titles": article, "prop": "pageimages", "piprop": "name"})
    name = first_page("https://en.wikipedia.org/w/api.php?" + q).get("pageimage")
    if not name:
        return None
    q = urllib.parse.urlencode({"action": "query", "format": "json", "titles": "File:" + name, "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 800})
    info = first_page("https://commons.wikimedia.org/w/api.php?" + q)["imageinfo"][0]
    meta = info["extmetadata"]
    target = OUT / f"{subject}.jpg"
    target.write_bytes(get(info["thumburl"]))
    return {
        "article": article, "title": "File:" + name, "page": info["descriptionurl"],
        "license": strip(meta.get("LicenseShortName", {}).get("value")),
        "license_url": strip(meta.get("LicenseUrl", {}).get("value")),
        "author": strip(meta.get("Artist", {}).get("value"))[:120], "file": target.name, "bytes": target.stat().st_size,
    }


prov = json.loads(PF.read_text("utf-8")) if PF.exists() else {}
for subject, article in ARTICLES.items():
    if subject in prov:
        continue
    time.sleep(3)
    try:
        record = one(subject, article)
    except Exception as error:
        print("FAIL", subject, error)
        continue
    if record:
        prov[subject] = record
        PF.write_text(json.dumps(prov, ensure_ascii=False, indent=1), "utf-8")
        print("ok", subject, record["license"], record["title"][:50])
print("have", len(prov))
