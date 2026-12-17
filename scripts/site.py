"""Render the offline ChronoRule shell against the pinned korayoner.dev stylesheet."""

import hashlib
import re
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "public"
PAGES = {
    "effects": "Separate changes to inputs and linked rules by replaying every combination.",
    "margins": "Find the smallest change in income that would move an economy into another band.",
    "index": "Explore which decisions change when records and rules are revised.",
    "replay": "Reconstruct a decision from a ledger at two knowledge dates.",
    "study": "Compare historical crop production estimates and their revisions.",
    "rules": "Write and test typed integer rules with explicit units.",
    "registry": "Resolve the rule history and inspect its dependencies.",
    "verify": "Replay counterexamples and inspect verification evidence.",
    "batch": "Evaluate many decisions using a shared policy and check each receipt.",
}
NOTES = {
    "effects": "Joint effects · CR-10",
    "margins": "Decision margins · CR-09",
    "index": "Revision dashboard · CR-16",
    "replay": '<span id="scope">Synthetic ledger</span> · CR1',
    "study": "USDA-NASS · CR-AGR-01",
    "rules": "Typed rules · CR2",
    "registry": "Registry · CR-05",
    "verify": "Verification · CR-06",
    "batch": "Batch replay · CR-07",
}
LINKS = [
    ("Dashboard", "index.html"),
    ("Replay", "replay.html"),
    ("Study", "study.html"),
    ("Rules", "rules.html"),
    ("Registry", "registry.html"),
    ("Verify", "verify.html"),
    ("Batch", "batch.html"),
    ("Margins", "margins.html"),
    ("Effects", "effects.html"),
]


AUTHOR_MARKUP = '<script type="application/ld+json">{"@context":"https://schema.org","@type":"WebPage","author":{"@type":"Person","@id":"https://korayoner.dev/#oner-koray","name":"Koray Öner","alternateName":"Koray Oner","url":"https://korayoner.dev/","sameAs":["https://orcid.org/0009-0005-8730-3577","https://ssrn.com/author=13261728","https://ideas.repec.org/f/pko1242.html","https://figshare.com/authors/Koray_ner/26062677","https://independent.academia.edu/Koray%C3%96ner3","https://github.com/onerkoray","https://www.linkedin.com/in/korayoner/","https://www.xing.com/profile/Koray_Oener015108","https://osf.io/7y3tn/","https://www.webofscience.com/wos/author/record/RJD-0222-2026","https://growkudos.com/profile/Koray_%C3%96ner","https://www.scienceopen.com/user?vid=db6f9024-218f-4037-983c-3adfa915a742"],"identifier":"https://orcid.org/0009-0005-8730-3577"}}</script>'


def regions(key):
    icon = (
        (ROOT / "assets/mark.svg")
        .read_text()
        .strip()
        .replace("<svg ", '<svg aria-hidden="true" ')
    )
    links = []
    for name, href in LINKS:
        current = (
            ' aria-current="page"' if href == key + ".html" else ""
        )
        links.append(f'<a href="{href}"{current}>{name}</a>')
    head = f'''<meta name="description" content="{escape(PAGES[key])}">
<meta name="author" content="Koray Öner">
{AUTHOR_MARKUP}
<meta name="color-scheme" content="dark light">
<meta name="theme-color" content="#0b0d10" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
<link rel="icon" href="assets/mark.svg" type="image/svg+xml">
<link rel="icon" href="favicon.ico" sizes="32x32">
<link rel="icon" href="favicon-96.png" sizes="96x96">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="korayoner.dev">
<meta property="og:title" content="ChronoRule · decision replay">
<meta property="og:description" content="{escape(PAGES[key])}">
<meta property="og:image" content="og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<script src="assets/theme.js"></script>
<link rel="stylesheet" href="kit.css">'''
    header = f"""<header class="top">
<a href="index.html" class="brand kd-brand" aria-label="ChronoRule">{icon}<span>ChronoRule</span><small>replay decisions as of a date</small></a>
<nav aria-label="Main">{"".join(links)}</nav>
<div class="navtools">
<span class="status" id="status">{"Local data" if key == "index" else "Loading engine"}</span>
<button type="button" class="icon" id="theme" aria-label="Switch theme"><svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><circle cx="10" cy="10" r="7.5" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M10 2.5a7.5 7.5 0 0 0 0 15Z" fill="currentColor"/></svg></button>
<a class="hub" href="https://oss.korayoner.dev/" aria-label="Open source directory" title="Open source directory"><svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="2" y="2" width="6" height="6" rx="1"/><rect x="12" y="2" width="6" height="6" rx="1"/><rect x="2" y="12" width="6" height="6" rx="1"/><rect x="12" y="12" width="6" height="6" rx="1"/></svg></a>
</div></header>"""
    foot = f"""<footer class="foot kd-foot">
<span class="kd-by">Built by <a href="https://korayoner.dev/hakkimda/">Koray Öner</a></span>
<span class="kd-grow">{NOTES[key]} · Processing stays on this device</span>
<a href="assets/notices.txt">MIT &amp; notices</a><a href="assets/rust-notices.txt">Rust</a>
<a href="kit-LICENSE.txt">Site kit</a><a href="https://oss.korayoner.dev/">Open source</a>
<details class="kd-family"><summary>More projects</summary><nav aria-label="Related projects">
<a href="https://asof.korayoner.dev/"><b>asof-contract</b><span>Temporal data contracts</span></a>
<a href="https://gird.korayoner.dev/"><b>GIRD</b><span>Indicator revisions</span></a>
<a href="https://agc.korayoner.dev/"><b>AGC</b><span>Global communications</span></a>
<a href="https://research.korayoner.dev/"><b>Research</b><span>Publications and datasets</span></a>
<a class="kd-home" href="https://oss.korayoner.dev/"><span>All open-source projects ↗</span></a></nav></details>
</footer>"""
    return {"head": head, "header": header, "foot": foot}


def check(write=False):
    if (
        hashlib.sha256((ROOT / "kit.css").read_bytes()).hexdigest()
        != "7fca25e9f31fc9b73e9e09e6e725d7adfdedb3b98eedc9e1f0b11595a4563e9b"
    ):
        raise ValueError(
            "Shared kit changed. Review the upstream stylesheet before updating."
        )
    for line in (ROOT.parent / "scripts/site-assets.sha256").read_text().splitlines():
        expected, name = line.split("  ", 1)
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("asset drift " + name)
    for key in PAGES:
        path = ROOT / (key + ".html")
        source = path.read_text()
        for region, body in regions(key).items():
            tag = f"<!-- cr:{region} -->"
            end = f"<!-- /cr:{region} -->"
            source, n = re.subn(
                re.escape(tag) + r".*?" + re.escape(end),
                lambda _, text=tag + "\n" + body + "\n" + end: text,
                source,
                flags=re.DOTALL,
            )
            if n != 1:
                raise ValueError((key, region))
        if write:
            path.write_bytes(source.encode())
        if path.read_bytes() != source.encode():
            raise ValueError("page drift " + key)
    print("PASS shared site kit and", len(PAGES), "offline pages")


if __name__ == "__main__":
    check("--write" in sys.argv)
