#!/usr/bin/env python3
"""
Frontline static site build.

Everything the public sees is generated into dist/. Nothing else in the repo is
deployed, so build.py, src/ and studio/ are never reachable from the live site.

    src/layout.html          document shell
    src/partials/*.html      shared header and footer
    src/pages/*.html         page bodies, one per page
    src/css, src/js, src/assets

                    |  python3 build.py
                    v

    dist/index.html
    dist/<page>/index.html   one directory per page, for clean URLs
    dist/css, dist/js, dist/assets

dist/ is committed so the host needs no build step of its own. It is generated
output: never hand-edit anything in it, the next build overwrites it.
"""

import hashlib
import os
import re
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src")
DIST = os.path.join(ROOT, "dist")

# Copied verbatim from src/ into dist/
STATIC_DIRS = ["css", "js", "assets", "downloads"]

SANITY_SNIPPET = """  <!-- Sanity CMS integration. Set window.SANITY_PROJECT_ID to enable. -->
  <script>window.SANITY_PROJECT_ID = "REPLACE_WITH_PROJECT_ID";</script>
  <script src="/js/sanity.js?v={{V_SANITY}}"></script>"""

PAGES = [
    {
        "src": "index.html",
        "out": "index.html",
        "path": "/",
        "title": "Frontline | Technology Leadership. Cybersecurity. Governance.",
        "description": (
            "Since 2002, Frontline has helped small businesses and nonprofits plan, secure, govern, "
            "and improve "
            "their technology environments, combining technology leadership, cybersecurity, GRC, "
            "engineering, and managed services so strategy moves into execution."
        ),
        "sanity": True,
    },
    {
        "src": "fractional-cio.html",
        "out": "fractional-cio/index.html",
        "path": "/fractional-cio/",
        "title": "Fractional CIO | Frontline",
        "description": (
            "Experienced technology leadership for organizations that need direction, structure, "
            "accountability, and long-term planning without adding a full-time CIO, backed by the "
            "engineering capability to execute the roadmap."
        ),
    },
    {
        "src": "governance-risk-compliance.html",
        "out": "governance-risk-compliance/index.html",
        "path": "/governance-risk-compliance/",
        "title": "Governance, Risk & Compliance | Frontline",
        "description": (
            "Practical GRC programs built around ongoing risk management, documentation, policies, "
            "evidence, remediation, and audit readiness. CMMC Level 2, DFARS 7012, NIST, HIPAA, "
            "and CIS "
            "readiness and alignment for small and midsized organizations."
        ),
    },
    {
        "src": "cybersecurity.html",
        "out": "cybersecurity/index.html",
        "path": "/cybersecurity/",
        "title": "Cybersecurity | Frontline",
        "description": (
            "Protect identities, endpoints, cloud applications, users, and business data through "
            "modern cybersecurity controls, 24/7 monitoring, awareness training, and hands-on "
            "remediation."
        ),
    },
    {
        "src": "managed-technology-services.html",
        "out": "managed-technology-services/index.html",
        "path": "/managed-technology-services/",
        "title": "Managed Technology Services | Frontline",
        "description": (
            "Engineering, support, infrastructure, cloud, cybersecurity, documentation, and ongoing "
            "technology management. Advisory-only, co-managed, fully managed, or defined projects."
        ),
    },
    {
        "src": "private-ai-ai-governance.html",
        "out": "private-ai-ai-governance/index.html",
        "path": "/private-ai-ai-governance/",
        "title": "Private AI & AI Governance | Frontline",
        "description": (
            "Secure AI access, practical AI governance, private organizational knowledge, and "
            "private AI architecture designed around business requirements and data sensitivity."
        ),
    },
    {
        "src": "contact.html",
        "out": "contact/index.html",
        "path": "/contact/",
        "title": "Contact | Frontline",
        "description": (
            "Start a conversation with Frontline about technology leadership, cybersecurity, "
            "governance, or managed technology services for your business or nonprofit."
        ),
    },
]


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return fh.read()


def asset_version(*parts):
    """Short content hash, appended to asset URLs as ?v=.

    Without it a CSS or JS change can sit behind a stale cached copy at the
    CDN and in visitors' browsers long after the deploy. The URL changes only
    when the file does, so caching stays aggressive and correctness is free.
    """
    with open(os.path.join(*parts), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:10]


def mark_current(html, path):
    """Add aria-current="page" to nav links pointing at the current page."""
    if path == "/":
        return html
    return html.replace('<a href="%s">' % path, '<a href="%s" aria-current="page">' % path)


def build():
    versions = {
        "{{V_CSS}}": asset_version(SRC, "css", "styles.css"),
        "{{V_APP}}": asset_version(SRC, "js", "app.js"),
        "{{V_SANITY}}": asset_version(SRC, "js", "sanity.js"),
    }

    layout = read(SRC, "layout.html")
    header = read(SRC, "partials", "header.html").rstrip("\n")
    footer = read(SRC, "partials", "footer.html").rstrip("\n")

    # Rebuild dist/ from scratch so deleted pages never linger on the live site.
    if os.path.isdir(DIST):
        shutil.rmtree(DIST)
    os.makedirs(DIST)

    for name in STATIC_DIRS:
        src_dir = os.path.join(SRC, name)
        if os.path.isdir(src_dir):
            shutil.copytree(src_dir, os.path.join(DIST, name))
            print("copied %s/" % name)

    for page in PAGES:
        body = read(SRC, "pages", page["src"]).rstrip("\n")

        html = layout
        html = html.replace("{{HEADER}}", mark_current(header, page["path"]))
        html = html.replace("{{FOOTER}}", mark_current(footer, page["path"]))
        html = html.replace("{{BODY}}", body)
        html = html.replace("{{TITLE}}", page["title"])
        html = html.replace("{{DESCRIPTION}}", page["description"])
        html = html.replace("{{PATH}}", page["path"])
        html = html.replace("{{SANITY}}", SANITY_SNIPPET if page.get("sanity") else "")

        for token, digest in versions.items():
            html = html.replace(token, digest)

        leftover = re.findall(r"\{\{[A-Z_]+\}\}", html)
        if leftover:
            raise SystemExit("Unreplaced placeholders in %s: %s" % (page["out"], leftover))

        dest = os.path.join(DIST, page["out"])
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w", encoding="utf-8") as fh:
            fh.write(html)
        print("built  dist/%-44s %6d bytes" % (page["out"], len(html)))


if __name__ == "__main__":
    build()
