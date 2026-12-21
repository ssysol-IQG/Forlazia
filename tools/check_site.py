"""Validate Forlazia's static release locally, without network access."""
import json
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://forlazia.com/"
REDIRECTS = {"gameplay.html": "aether.html", "heroes.html": "peoples.html"}
errors = []
references = []
ids = {}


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

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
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
    if len(doc.canonical) != 1 or not doc.canonical[0].startswith(BASE) or (
        local_path(doc.canonical[0], name) != REDIRECTS.get(name, name)
    ):
        errors.append(f"{name}: incorrect canonical destination")
    if name in REDIRECTS:
        if doc.refresh != [REDIRECTS[name]]:
            errors.append(f"{name}: incorrect legacy redirect")
    elif doc.headings != 1 or doc.refresh:
        errors.append(f"{name}: expected one h1 and no redirect")

for css in ROOT.glob("css/*.css"):
    for url in re.findall(r"""url\(['"]?([^'")]+)""", css.read_text()):
        references.append((str(css.relative_to(ROOT)), url))

for source, url in references:
    target = local_path(url, source)
    if target is None:
        continue
    fragment = urlsplit(url).fragment
    if target not in public or (fragment and fragment not in ids.get(target, set())):
        errors.append(f"{source}: broken link or unpublished asset {url}")

urls = [n.text for n in ElementTree.parse(ROOT / "sitemap.xml").iterfind(".//{*}loc")]
if any(not url.startswith(BASE) for url in urls) or sorted(
    local_path(url, "") for url in urls
) != sorted(pages - REDIRECTS.keys()):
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
