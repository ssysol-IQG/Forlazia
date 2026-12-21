"""Validate Forlazia's static release locally, without network access."""
import json
import re
import subprocess
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://forlazia.com/"
REDIRECTS = {"gameplay.html": "aether.html", "heroes.html": "peoples.html"}
NEWSLETTER_URL = "https://preview.mailerlite.io/forms/2277674/185138759985006531/share"
errors = []
references = []
ids = {}


def canonical(name):
    return BASE if name == "index.html" else BASE + Path(name).stem


def local_path(url, source):
    link = urlsplit(urljoin(BASE + source, url))
    if link.hostname not in ("forlazia.com", "www.forlazia.com"):
        return None
    path = link.path.lstrip("/") or "index.html"
    if not Path(path).suffix:
        path += ".html"
    return path


class Document(HTMLParser):
    def __init__(self, name):
        super().__init__()
        self.name = name
        ids[name] = set()
        self.canonical = []
        self.refresh = []
        self.headings = 0
        self.signups = []
        self.meta = {}

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "meta":
            key = data.get("name") or data.get("property")
            if key:
                if key in self.meta:
                    errors.append(f"{self.name}: duplicate {key}")
                self.meta[key] = data.get("content", "")
        if tag == "a" and "data-newsletter" in data:
            self.signups.append(data.get("href"))
        if tag == "h1":
            self.headings += 1
        if tag == "link" and data.get("rel") == "canonical":
            self.canonical.append(data.get("href", ""))
        if tag == "meta" and data.get("http-equiv", "").lower() == "refresh":
            self.refresh.append(data.get("content", "").split("url=")[-1])
        if "id" in data:
            if data["id"] in ids[self.name]:
                errors.append(f"{self.name}: duplicate id {data['id']}")
            ids[self.name].add(data["id"])
        for key in ("href", "src", "action"):
            if key in data:
                references.append((self.name, data[key]))


config = json.loads((ROOT / "wrangler.jsonc").read_text())
if config["name"] != "forlazia" or config["assets"] != {"directory": "."} or "main" in config:
    errors.append("Expected the forlazia static Worker with root assets")

# Require literal allowlist entries so a new file never becomes public by glob.
rules = [s for s in (ROOT / ".assetsignore").read_text().splitlines()
         if s and not s.startswith("#")]
if rules[:1] != ["*"]:
    errors.append("The first assets rule must deny everything")
public = set()
allowed = re.compile(
    r"(?:[a-z0-9-]+\.html|partials/(?:header|footer)\.html|css/[\w-]+\.css|"
    r"js/[\w-]+\.js|assets/(?:icons/)?[\w-]+\.(?:ico|svg|jpg|png|webp)|"
    r"robots\.txt|sitemap\.xml|\.well-known/security\.txt)"
)
parents = set()
for rule in rules[1:]:
    name = rule[2:]
    if rule.startswith("!/") and name in {
        ".well-known/", "assets/", "assets/icons/", "js/", "css/", "partials/"
    }:
        parents.add(name)
        continue
    if not rule.startswith("!/") or not allowed.fullmatch(name):
        errors.append(f"Invalid public file rule {rule}")
        continue
    path = ROOT / name
    if not path.is_file() or path.resolve() != path:
        errors.append(f"Missing or symlinked public file {name}")
    for parent in Path(name).parents:
        if parent != Path(".") and str(parent) + "/" not in parents:
            errors.append(f"Missing parent exception for {name}")
    public.add(name)

required = {"index.html", "robots.txt", "sitemap.xml", ".well-known/security.txt",
            "partials/header.html", "partials/footer.html", *REDIRECTS}
for name in sorted(required - public):
    errors.append(f"Missing public file rule for {name}")

routes = [line.split() for line in (ROOT / "_redirects").read_text().splitlines()
          if line.strip() and not line.startswith("#")]
for old, new in REDIRECTS.items():
    for source in (old, Path(old).stem):
        if ["/" + source, "/" + Path(new).stem, "301"] not in routes:
            errors.append(f"Missing permanent redirect for {source}")

titles = set()
descriptions = set()
pages = {p.name for p in ROOT.glob("*.html")}
for name in sorted(pages):
    if name not in public:
        errors.append(f"{name} missing from allowlist")
    html = (ROOT / name).read_text()
    if name not in REDIRECTS:
        for part in ("header", "footer"):
            marker = f'id="{part}-placeholder"'
            if marker not in html:
                errors.append(f"{name}: missing {part} placeholder")
            html += (ROOT / f"partials/{part}.html").read_text()
    doc = Document(name)
    doc.feed(html)
    expected = canonical(REDIRECTS.get(name, name))
    if doc.canonical != [expected]:
        errors.append(f"{name}: expected canonical {expected}")
    if name in REDIRECTS:
        if doc.refresh != [urlsplit(expected).path]:
            errors.append(f"{name}: incorrect legacy redirect")
        continue
    # Each page has a footer signup. Featured sections also work without JS.
    featured = name in {"index.html", "news.html", "contact.html"}
    if doc.signups != [NEWSLETTER_URL] * (2 if featured else 1):
        errors.append(f"{name}: missing signup or incorrect MailerLite fallback")
    if featured and "newsletter" not in ids[name]:
        errors.append(f"{name}: missing newsletter anchor")
    if ["/" + name, urlsplit(expected).path, "301"] not in routes:
        errors.append(f"{name}: missing permanent redirect from .html")
    if doc.headings != 1 or doc.refresh:
        errors.append(f"{name}: expected one h1 and no redirect")

    found = re.findall(r"<title>(.*?)</title>", html, re.S)
    title = unescape(found[0]).strip() if len(found) == 1 else ""
    description = doc.meta.get("description", "").strip()
    if not title or not description or title in titles or description in descriptions:
        errors.append(f"{name}: expected unique title and description")
    titles.add(title)
    descriptions.add(description)
    image = doc.meta.get("og:image", "")
    if not image.startswith(BASE + "assets/") or local_path(image, name) not in public:
        errors.append(f"{name}: missing public share image")
    for key, value in {"og:url": expected, "og:title": title, "og:description": description,
                       "twitter:title": title, "twitter:description": description,
                       "twitter:image": image, "twitter:card": "summary_large_image"}.items():
        if doc.meta.get(key) != value:
            errors.append(f"{name}: inconsistent {key}")
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    schema = json.loads(blocks[0]) if len(blocks) == 1 else {}
    if any(schema.get(k) != v for k, v in {
        "url": expected, "name": title, "description": description, "image": image
    }.items()):
        errors.append(f"{name}: inconsistent structured data")

for css in ROOT.glob("css/*.css"):
    for url in re.findall(r"""url\(['"]?([^'")]+)""", css.read_text()):
        references.append((str(css.relative_to(ROOT)), url))

for source, url in references:
    target = local_path(url, source)
    if target is None:
        continue
    if urlsplit(url).path.endswith(".html") or target in REDIRECTS:
        errors.append(f"{source}: use the final URL instead of {url}")
    fragment = urlsplit(url).fragment
    if target not in public or (fragment and fragment not in ids.get(target, set())):
        errors.append(f"{source}: broken link or unpublished asset {url}")

urls = [n.text for n in ElementTree.parse(ROOT / "sitemap.xml").iterfind(".//{*}loc")]
if sorted(urls) != sorted(canonical(p) for p in pages - REDIRECTS.keys()):
    errors.append("Sitemap must list each primary page exactly once")
if "Sitemap: " + BASE + "sitemap.xml" not in (ROOT / "robots.txt").read_text().splitlines():
    errors.append("Missing sitemap declaration in robots.txt")

for script in sorted(ROOT.glob("js/**/*.js")):
    subprocess.run(["node", "--check", str(script)], check=True)
    if str(script.relative_to(ROOT)) not in public:
        errors.append(f"Unpublished script {script.name}")
if errors:
    raise SystemExit("\n".join(errors))
print(f"Passed: {len(public)} public files, {len(urls)} sitemap URLs, "
      f"{len(REDIRECTS)} legacy redirects, links, anchors and JavaScript syntax")
