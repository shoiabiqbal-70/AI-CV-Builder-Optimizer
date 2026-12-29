"""Reads a job post from a web address that the user typed.

The server opens the page, so the address must not lead it into a private network. Every address,
including the target of each redirect, is looked up and checked first. The request then goes to the
exact IP address that was checked, so the name cannot point somewhere else a moment later.
"""

import asyncio
import ipaddress
import json
import re
import socket
from html import unescape
from html.parser import HTMLParser

import httpx2 as httpx

from app.config import Settings
from app.errors import BadInput
from app.guardrails import check_job_text
from app.schemas import JobPost

_PASTE = "Copy the text of the job post and paste it instead."
_SKIPPED = {"script", "style", "noscript", "template", "svg", "nav", "footer", "aside", "select", "button", "iframe"}
_NEW_LINE = {"p", "div", "li", "ul", "ol", "br", "tr", "table", "section", "article", "main", "header", "h1", "h2", "h3", "h4", "h5", "h6", "dt", "dd"}
_NO_END_TAG = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def _unreadable(reason: str) -> BadInput:
    """One kind of error for every page we cannot use, always with a way forward."""
    return BadInput(f"{reason} {_PASTE}", code="page_unreadable")


# ---------------------------------------------------------------- opening the page


async def public_address(host: str, port: int) -> str:
    """Return an IP address of this host, or raise BadInput if any of its addresses is not public."""
    try:
        # Only IPv4: several IPv6 forms can hide a private IPv4 address inside them.
        found = await asyncio.get_running_loop().getaddrinfo(host, port, family=socket.AF_INET, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        raise _unreadable("We could not find this website. Check the link.") from None
    addresses = [str(entry[4][0]) for entry in found]
    if not addresses or any(not (ip := ipaddress.ip_address(a)).is_global or ip.is_multicast for a in addresses):
        raise BadInput("This link does not lead to a public website.", code="bad_link")
    return addresses[0]


def check_link(link: str) -> httpx.URL:
    """Accept only an ordinary web address."""
    link = link.strip()
    try:
        url = httpx.URL(link if re.match(r"[a-z][a-z0-9+.-]*:", link, re.IGNORECASE) else f"https://{link}")
    except (httpx.InvalidURL, ValueError):
        raise BadInput("This is not a web address. It should look like https://example.com/jobs/123.", code="bad_link") from None
    # A port other than the normal one, or a name and password, has no place in a link to a job post.
    if url.scheme not in ("http", "https") or not url.host or url.port is not None or url.userinfo:
        raise BadInput("This is not a web address we can open. It should look like https://example.com/jobs/123.", code="bad_link")
    return url


async def _get(client: httpx.AsyncClient, url: httpx.URL, settings: Settings) -> tuple[str, str]:
    """Return (HTML, "") for a page, or ("", new address) for a redirect."""
    host = url.raw_host.decode("ascii")
    address = await public_address(host, 443 if url.scheme == "https" else 80)
    # The connection goes to the checked address. The certificate is still checked against the name.
    pinned = url.copy_with(host=address, fragment=None)
    async with client.stream("GET", pinned, headers={"Host": host}, extensions={"sni_hostname": host}) as response:
        if response.is_redirect:
            return "", response.headers.get("location", "")
        if response.status_code != 200:
            raise _unreadable("This website did not let us read the page. Many job sites need you to sign in.")
        if response.headers.get("content-type", "text/html").split(";")[0].strip().lower() not in ("text/html", "application/xhtml+xml", "text/plain"):
            raise _unreadable("This link is not a web page. If it is a file, download it and upload it here.")
        content = bytearray()
        async for piece in response.aiter_bytes():
            content += piece
            if len(content) > settings.max_job_page_bytes:
                raise _unreadable("This page is too large.")
        declared = re.search(rb"""<meta[^>]+charset=["']?([\w-]+)""", bytes(content[:4096]), re.IGNORECASE)
        charset = response.charset_encoding or (declared[1].decode("ascii") if declared else "utf-8")
    try:
        return content.decode(charset, "replace"), ""
    except LookupError:  # an unknown character set
        return content.decode("utf-8", "replace"), ""


async def fetch_page(link: str, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> str:
    """Open the page, following a few redirects. Each new address is checked like the first one."""
    url = check_link(link)
    # trust_env=False: a proxy set on the server would open the address for us, without our checks.
    client = httpx.AsyncClient(timeout=settings.job_page_timeout_seconds, transport=transport, trust_env=False, follow_redirects=False)
    client.headers.update({"User-Agent": "Mozilla/5.0 (compatible; job-post-reader/1.0)", "Accept": "text/html", "Accept-Language": "en,*;q=0.5"})
    try:
        async with asyncio.timeout(settings.job_page_timeout_seconds), client:
            for _ in range(settings.max_job_page_redirects + 1):
                html, target = await _get(client, url, settings)
                if not target:
                    return html
                url = check_link(str(url.join(target)))
    except (httpx.HTTPError, httpx.InvalidURL, TimeoutError):
        raise _unreadable("This website did not answer.") from None
    raise _unreadable("This link leads from page to page without an end.")


# ---------------------------------------------------------------- finding the job post in it


class _PageText(HTMLParser):
    """Collects the visible text, the text inside <main>, the title and the data written for search engines."""

    def __init__(self) -> None:
        """Start outside every element."""
        super().__init__(convert_charrefs=True)
        self.everything: list[str] = []
        self.main: list[str] = []
        self.title: list[str] = []
        self.data: list[str] = []
        self.skipping, self.depth = "", 0  # the element being left out, and how many of its kind are open
        self.in_main = 0
        self.headings: list[int] = []  # where each <h1> starts in `everything`
        self.inside = ""  # "title" or "data"

    def _add(self, text: str) -> None:
        self.everything.append(text)
        if self.in_main:
            self.main.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Decide whether the text that follows is wanted."""
        values = {name: value or "" for name, value in attrs}
        if self.skipping:
            self.depth += tag == self.skipping
            return
        if tag == "script" and values.get("type", "").strip().lower() == "application/ld+json":
            self.inside = "data"
            self.data.append("")
            return
        style = values.get("style", "").replace(" ", "").lower()
        hidden = "hidden" in values or "display:none" in style or "visibility:hidden" in style
        if tag in _SKIPPED or (hidden and tag not in _NO_END_TAG):
            self.skipping, self.depth = tag, 1
            return
        if tag == "title" and not self.title:
            self.inside = "title"
        self.in_main += tag == "main"
        if tag == "h1":
            self.headings.append(len(self.everything))
        if tag in _NEW_LINE:
            self._add("\n- " if tag == "li" else "\n")

    def handle_endtag(self, tag: str) -> None:
        """Leave an element."""
        if self.skipping:
            self.depth -= tag == self.skipping
            if not self.depth:
                self.skipping = ""
            return
        if tag in ("title", "script"):
            self.inside = ""
        if tag == "main":
            self.in_main = max(0, self.in_main - 1)
        if tag in _NEW_LINE:
            self._add("\n")

    def handle_data(self, data: str) -> None:
        """Keep the text in the right place."""
        if self.inside == "data":
            self.data[-1] += data
        elif self.inside == "title":
            self.title.append(data)
        elif not self.skipping:
            self._add(re.sub(r"\s+", " ", data))


def _read(html: str) -> _PageText:
    """Run the parser over a page or a piece of one."""
    page = _PageText()
    page.feed(html)
    page.close()
    return page


def _tidy(pieces: list[str]) -> str:
    """Join the pieces, without empty bullets or rows of blank lines."""
    lines = [re.sub(r"[ \t\xa0]+", " ", line).strip() for line in "".join(pieces).split("\n")]
    text = "\n".join("" if line == "-" else line for line in lines)
    text = re.sub(r"^- *\n+(?=\S)", "- ", text, flags=re.MULTILINE)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _job_postings(value: object) -> list[dict]:
    """Find every schema.org JobPosting in the data, however deep it is."""
    if isinstance(value, list):
        return [job for item in value for job in _job_postings(item)]
    if not isinstance(value, dict):
        return []
    kind = value.get("@type")
    if "JobPosting" in (kind if isinstance(kind, list) else [kind]):
        return [value]
    return [job for item in value.values() for job in _job_postings(item)]


def _from_data(blocks: list[str]) -> tuple[str, str]:
    """Most job sites describe the post for search engines. That text has no menus or adverts in it."""
    jobs = []
    for block in blocks:
        try:
            jobs += _job_postings(json.loads(block, strict=False))
        except (ValueError, RecursionError):
            continue  # broken data: the visible text is still there
    if len(jobs) != 1:
        return "", ""  # none, or a page that lists many jobs
    job, parts = jobs[0], []
    title = _tidy([unescape(str(job.get("title") or ""))])
    company = job.get("hiringOrganization")
    name = company.get("name") if isinstance(company, dict) else company
    if isinstance(name, str) and name.strip():
        parts.append(f"Company: {unescape(name).strip()}")
    for key, heading in (("description", ""), ("responsibilities", "Responsibilities"), ("qualifications", "Qualifications"), ("skills", "Skills"), ("experienceRequirements", "Experience")):
        value = job.get(key)
        value = "\n".join(v for v in value if isinstance(v, str)) if isinstance(value, list) else value
        if isinstance(value, str) and value.strip():
            # Some sites write the HTML as plain text, "&lt;p&gt;", so it has to be read twice.
            text = _tidy(_read(unescape(value) if "&lt;" in value else value).everything)
            if text and not any(text in part for part in parts):
                parts.append(f"{heading}\n{text}".strip())
    return title, "\n\n".join([title, *parts]).strip()


def _from_heading(page: _PageText) -> str:
    """The text from the heading that repeats the page's title. Menus and notices usually stand above it."""
    title = set(re.findall(r"\w+", "".join(page.title).lower()))
    best, start = 1, None  # one shared word is often only the name of the website
    for position in page.headings:
        heading = _tidy(page.everything[position : position + 12]).split("\n")[0]
        shared = len(title & set(re.findall(r"\w+", heading.lower())))
        if shared > best:
            best, start = shared, position
    return "" if start is None else _tidy(page.everything[start:])


def job_from_html(html: str, link: str, settings: Settings) -> JobPost:
    """Return the job post in this page, or raise BadInput if there is none."""
    page = _read(html)
    title, from_data = _from_data(page.data)
    for text in (from_data, _from_heading(page), _tidy(page.main), _tidy(page.everything)):
        shortened = len(text) > settings.max_job_chars
        try:
            text = check_job_text(text[: settings.max_job_chars], settings)
        except BadInput:
            continue  # too little text here, so look at the next place
        return JobPost(title=(title or _tidy(page.title).replace("\n", " "))[:200], text=text, link=link, shortened=shortened)
    raise _unreadable("We could not find a job post on this page. Some sites show it only after you sign in.")


async def read_job_page(link: str, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> JobPost:
    """Open the link and return the job post. Reading the HTML runs in a worker thread."""
    html = await fetch_page(link, settings, transport)
    return await asyncio.to_thread(job_from_html, html, link.strip(), settings)
