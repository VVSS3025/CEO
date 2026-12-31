"""HTML and HTTP diagnostics: deliberately heuristic, not ranking predictions."""
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

MAX_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    message: str


class Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.description = []
        self.canonicals = []
        self.robots = []
        self.h1_count = 0
        self.images = 0
        self.missing_alt = 0
        self.lang = ""
        self.viewport = False
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        a = {key: value or "" for key, value in attrs}
        if tag == "title":
            self.in_title = True
        elif tag == "html":
            self.lang = a.get("lang", "")
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "img":
            self.images += 1
            if "alt" not in a:
                self.missing_alt += 1
        elif tag == "meta":
            name = a.get("name", "").lower()
            if name == "description":
                self.description.append(a.get("content", ""))
            elif name == "robots" or name == "googlebot":
                self.robots.append(a.get("content", ""))
            elif name == "viewport":
                self.viewport = bool(a.get("content", "").strip())
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonicals.append(a.get("href", ""))

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)


def audit_html(html, url, *, status=200, robots_header="", truncated=False):
    doc = Document()
    doc.feed(html)
    doc.close()
    findings = []

    def add(code, message, severity="warning"):
        findings.append(Finding(code, severity, message))

    title = " ".join(" ".join(doc.title_parts).split())
    if status >= 400:
        add("http_error", f"HTTP status {status}.", "error")
    if urlsplit(url).scheme != "https":
        add("http_only", "Final URL is not HTTPS.")
    if not title:
        add("title_missing", "No non-empty title found.")
    elif len(title) > 65:
        add("title_long", "Title exceeds 65 characters; review search display.", "info")
    if not any(x.strip() for x in doc.description):
        add("description_missing", "No non-empty meta description found.")
    elif len(doc.description) > 1:
        add("description_multiple", "Multiple meta descriptions found.")
    elif len(doc.description[0]) > 160:
        add("description_long", "Description exceeds 160 characters; review display.", "info")
    if not doc.canonicals:
        add("canonical_missing", "No canonical link found.", "info")
    elif len(doc.canonicals) > 1:
        add("canonical_multiple", "Multiple canonical links found.")
    elif not doc.canonicals[0].strip():
        add("canonical_empty", "Canonical URL is empty.")
    else:
        target = urljoin(url, doc.canonicals[0])
        if urlsplit(target).scheme not in {"http", "https"} or not urlsplit(target).hostname:
            add("canonical_invalid", "Canonical is not an HTTP(S) URL.")
        elif target != url:
            add("canonical_other", f"Canonical points to {target}; confirm intent.", "info")
    directives = " ".join(doc.robots + [robots_header]).lower()
    tokens = directives.replace(",", " ").replace(":", " ").split()
    if "noindex" in tokens or "none" in tokens:
        add("noindex", "A robots directive may prevent indexing; review intent.", "info")
    if doc.h1_count == 0:
        add("h1_missing", "No H1 heading found.")
    elif doc.h1_count > 1:
        add("h1_multiple", f"{doc.h1_count} H1 headings found; review structure.", "info")
    if doc.missing_alt:
        add("alt_missing", f"{doc.missing_alt} of {doc.images} images lack an alt attribute.")
    if not doc.lang.strip():
        add("lang_missing", "HTML language is not declared.")
    if not doc.viewport:
        add("viewport_missing", "No viewport meta declaration found.")
    if truncated:
        add("body_truncated", "Only the first 2 MiB were parsed; findings may be incomplete.", "info")
    return {"url": url, "status": status, "title": title, "h1_count": doc.h1_count,
            "images": doc.images, "findings": [asdict(f) for f in findings]}


def audit_url(url, timeout=15):
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Provide an HTTP(S) URL without embedded credentials.")
    req = Request(url, headers={"User-Agent": "SitecheckSEO/0.1 (manual technical audit)", "Accept": "text/html, application/xhtml+xml"})
    try:
        response = urlopen(req, timeout=timeout)
    except HTTPError as exc:
        response = exc
    except URLError as exc:
        raise ValueError(f"Network error: {exc.reason}") from exc
    with response as res:
        kind = res.headers.get_content_type()
        if kind not in {"text/html", "application/xhtml+xml"}:
            raise ValueError(f"Unsupported response type: {kind} (HTTP {res.status})")
        raw = res.read(MAX_BYTES + 1)
        try:
            html = raw[:MAX_BYTES].decode(res.headers.get_content_charset() or "utf-8", errors="replace")
        except LookupError:
            html = raw[:MAX_BYTES].decode("utf-8", errors="replace")
        result = audit_html(html, res.geturl(), status=res.status,
                            robots_header=", ".join(res.headers.get_all("X-Robots-Tag", [])),
                            truncated=len(raw) > MAX_BYTES)
        result["requested_url"] = url
        return result
