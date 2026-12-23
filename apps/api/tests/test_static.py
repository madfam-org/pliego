"""Static surfaces: host-aware root, studio, engine modules, cache-busting stamps, robots, sitemap,
llms files, schemas, and traversal attempts."""

from __future__ import annotations

import gzip
import os
import re
from pathlib import Path

import pytest
from conftest import API, APP, LANDING

from apps.api.static_routes import AI_CRAWLERS, asset_token, safe_file

STAMP = re.compile(r"\?v=[0-9a-f]{10}")


def test_landing_root_serves_landing_html(client):
    resp = client.get("/", base_url=LANDING)
    assert resp.status_code == 200
    assert resp.headers["Content-Type"] == "text/html; charset=utf-8"
    html = resp.get_data(as_text=True)
    assert '<a href="/studio/">' in html  # page links are not assets: never stamped
    assert STAMP.search(html)


def test_app_root_redirects_to_studio(client):
    resp = client.get("/", base_url=APP)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/studio/")


def test_api_root_is_a_json_index(client):
    resp = client.get("/", base_url=API)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["service"] == "pliego-api"
    assert "POST /api/v1/documents" in body["endpoints"]
    assert "GET /health" in body["endpoints"]


def test_api_index_links_an_openapi_document_the_api_serves(client):
    """The index used to link apps/api/openapi.yaml on GitHub, a 404 (the file is openapi.json),
    and no host served the document. The link must be a path this API answers with the spec."""
    link = client.get("/", base_url=API).get_json()["openapi"]
    assert link == "/api/v1/openapi.json"
    for base in (API, APP, LANDING):
        resp = client.get(link, base_url=base)
        assert resp.status_code == 200, base
        assert resp.headers["Content-Type"] == "application/json"
        spec = resp.get_json()
        assert spec["openapi"].startswith("3.1") and "/api/v1/documents" in spec["paths"]
        assert "/api/v1/openapi.json" in spec["paths"]  # the document describes itself
        assert client.get(link, base_url=base, headers={"If-None-Match": resp.headers["ETag"]}).status_code == 304


def test_unknown_host_root_falls_back_to_landing_page(client):
    resp = client.get("/", base_url="http://localhost:8000")
    assert resp.status_code == 200 and b"<a href=" in resp.data


def test_studio(client):
    assert client.get("/studio", base_url=APP).status_code == 308
    resp = client.get("/studio/", base_url=APP)
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    # relative and absolute same-origin assets are stamped, resolved against /studio/
    assert re.search(r'href="studio\.css\?v=[0-9a-f]{10}"', html)
    assert re.search(r'src="\./studio\.js\?v=[0-9a-f]{10}"', html)
    assert re.search(r'src="/engine/index\.js\?v=[0-9a-f]{10}"', html)
    assert re.search(r'src="\.\./shared/lang-boot\.js\?v=[0-9a-f]{10}"', html)


def test_cache_busting_stamps(client, tree):
    html = client.get("/", base_url=LANDING).get_data(as_text=True)
    css = tree / "apps" / "web" / "assets" / "site.css"
    token = asset_token("/assets/site.css", css)
    assert f'href="/assets/site.css?v={token}"' in html
    assert re.search(r'href="/favicon\.svg\?v=[0-9a-f]{10}"', html)
    # external, data:, missing files and URLs that already carry a query are left alone
    assert 'href="https://plausible.madfam.io"' in html
    assert 'src="data:image/png;base64,AAAA"' in html
    assert 'src="/assets/missing.png"' in html
    assert 'src="/assets/app.js?v=keep"' in html
    # the token follows (mtime, size): a "deploy" changes it
    st = css.stat()
    css.write_text("body{margin:1px}\n", encoding="utf-8")
    os.utime(css, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    html2 = client.get("/", base_url=LANDING).get_data(as_text=True)
    assert f'href="/assets/site.css?v={token}"' not in html2
    assert f'href="/assets/site.css?v={asset_token("/assets/site.css", css)}"' in html2


def test_html_etag_and_304(client):
    first = client.get("/", base_url=LANDING)
    etag = first.headers["ETag"]
    again = client.get("/", base_url=LANDING, headers={"If-None-Match": etag})
    assert again.status_code == 304


@pytest.mark.parametrize("path,base,status", [
    ("/", LANDING, 200), ("/studio/", APP, 200), ("/studio/", LANDING, 200), ("/no-such-page", LANDING, 404),
])
def test_pages_ask_the_edge_to_pass_them_as_built(tree, client, path, base, status):
    """The edge added its analytics script to every page; no-transform stops that, and also the edge's
    compression, so the page is gzipped here."""
    (tree / "apps" / "web" / "404.html").write_text("<!doctype html><title>Nothing here</title>", encoding="utf-8")
    plain = client.get(path, base_url=base)
    zipped = client.get(path, base_url=base, headers={"Accept-Encoding": "gzip, br"})
    for resp in (plain, zipped):
        assert resp.status_code == status
        assert resp.headers["Cache-Control"] == "no-cache, no-transform"
        assert "Accept-Encoding" in resp.headers["Vary"]
    assert "Content-Encoding" not in plain.headers
    assert zipped.headers["Content-Encoding"] == "gzip"
    assert gzip.decompress(zipped.data) == plain.data
    refused = client.get(path, base_url=base, headers={"Accept-Encoding": "gzip;q=0, br"})
    assert "Content-Encoding" not in refused.headers


def test_a_gzipped_page_revalidates(client):
    gz = {"Accept-Encoding": "gzip"}
    etag = client.get("/", base_url=LANDING, headers=gz).headers["ETag"]
    assert etag != client.get("/", base_url=LANDING).headers["ETag"]
    again = client.get("/", base_url=LANDING, headers={**gz, "If-None-Match": etag})
    assert again.status_code == 304
    assert again.data == b""


def test_only_pages_carry_no_transform(client):
    for path in ("/engine/index.js", "/assets/site.css", "/robots.txt"):
        assert client.get(path, base_url=LANDING).headers["Cache-Control"] == "no-cache", path


@pytest.mark.parametrize("path,ctype", [
    ("/engine/index.js", "text/javascript; charset=utf-8"),
    ("/engine/physics/xpbd.js", "text/javascript; charset=utf-8"),
    ("/assets/app.js", "text/javascript; charset=utf-8"),
    ("/assets/site.css", "text/css; charset=utf-8"),
    ("/studio/studio.js", "text/javascript; charset=utf-8"),
    ("/favicon.svg", "image/svg+xml; charset=utf-8"),
    ("/shared/lang-boot.js", "text/javascript; charset=utf-8"),
    ("/studio/demo/page-turn.fold", "application/json"),
])
def test_static_files_and_types(client, path, ctype):
    resp = client.get(path, base_url=APP)
    assert resp.status_code == 200, path
    assert resp.headers["Content-Type"] == ctype
    assert resp.headers.get("ETag")
    assert "no-cache" in resp.headers["Cache-Control"]
    assert client.get(path, base_url=APP,
                      headers={"If-None-Match": resp.headers["ETag"]}).status_code == 304


@pytest.mark.parametrize("path", [
    "/engine/../../../../etc/passwd",
    "/engine/%2e%2e/%2e%2e/%2e%2e/secret.txt",
    "/assets/../../../secret.txt",
    "/assets/..%2f..%2f..%2fsecret.txt",
    "/studio/../index.html",
    "/engine//etc/passwd",
    "/assets/.hidden.txt",
    "/.hidden.txt",
    "/notes.py",
    "/secret.txt",
    "/engine/index.js%00.png",
    "/schemas/../llms.txt",
    "/schemas/..%2fllms.txt",
    "/engine/physics",
    "/scripts/make-og.mjs",
    "/test/csp-lint.test.mjs",
    "/dev-server.mjs",
    "/shared/../../../secret.txt",
])
def test_traversal_and_unsafe_paths_are_404(client, path):
    resp = client.get(path, base_url=LANDING, follow_redirects=True)  # // is merged, then 404
    assert resp.status_code == 404, path
    assert b"not served" not in resp.data and b"SECRET" not in resp.data


def test_safe_file_rejects_symlink_escape(tree):
    outside = tree / "secret.txt"
    link = tree / "packages" / "engine" / "src" / "escape.js"
    link.symlink_to(outside)
    assert safe_file(tree / "packages" / "engine" / "src", "escape.js") is None
    assert safe_file(tree / "packages" / "engine" / "src", "index.js") is not None


def test_robots_per_host(client):
    landing = client.get("/robots.txt", base_url=LANDING)
    assert landing.headers["Content-Type"] == "text/plain; charset=utf-8"
    text = landing.get_data(as_text=True)
    assert "User-agent: *\nAllow: /" in text
    for bot in ("GPTBot", "ClaudeBot", "PerplexityBot", "Google-Extended", "CCBot"):
        assert bot in AI_CRAWLERS and f"User-agent: {bot}\nAllow: /" in text
    assert "Sitemap: https://pliego.madfam.io/sitemap.xml" in text
    assert "Disallow" not in text
    for base in (APP, API, "http://localhost:8000"):
        assert client.get("/robots.txt", base_url=base).get_data(as_text=True) == \
            "User-agent: *\nDisallow: /\n"


def test_sitemap_landing_only(client):
    resp = client.get("/sitemap.xml", base_url=LANDING)
    assert resp.status_code == 200
    assert resp.headers["Content-Type"].startswith("application/xml")
    body = resp.get_data(as_text=True)
    assert "<loc>https://pliego.madfam.io/</loc>" in body
    assert "pliego-app" not in body and "localhost" not in body
    assert client.get("/sitemap.xml", base_url=APP).status_code == 404
    assert client.get("/sitemap.xml", base_url=API).status_code == 404


@pytest.mark.parametrize("path,needle", [("/llms.txt", b"# Pliego"),
                                         ("/llms-full.txt", b"# Pliego (full)")])
def test_llms_files(client, path, needle):
    for base in (LANDING, APP, API):
        resp = client.get(path, base_url=base)
        assert resp.status_code == 200
        assert resp.headers["Content-Type"] == "text/plain; charset=utf-8"
        assert resp.data.startswith(needle)
    html = client.get("/", base_url=LANDING).get_data(as_text=True)
    assert re.search(r'href="/llms\.txt\?v=[0-9a-f]{10}"', html)


def test_llms_missing_is_404_not_empty(make_app, tree):
    (tree / "llms.txt").unlink()
    c = make_app().test_client()
    assert c.get("/llms.txt").status_code == 404  # never the apps/web copy
    # and the landing page does not stamp a link to a file the route will not serve
    assert 'href="/llms.txt"' in c.get("/", base_url=LANDING).get_data(as_text=True)


def test_schema_served(client):
    resp = client.get("/schemas/sheet-document.schema.json", base_url=API)
    assert resp.status_code == 200
    assert resp.headers["Content-Type"] == "application/schema+json"
    assert client.get("/schemas/nothing.schema.json").status_code == 404
    assert client.get("/schemas/sheet-document.json").status_code == 404


def test_missing_web_tree_is_404_not_500(make_app, tree):
    (tree / "apps" / "web" / "index.html").unlink()
    assert make_app().test_client().get("/", base_url=LANDING).status_code == 404


REPO = Path(__file__).resolve().parents[3]
MD_LINK = re.compile(r"\]\(([^)\s]+)\)")


@pytest.mark.parametrize("name", ["llms.txt", "llms-full.txt"])
def test_repo_llms_links_resolve_off_the_site_root(name):
    """The repository's llms files are served at the root of all three hosts, so a relative link
    such as ``[AGENTS.md](AGENTS.md)`` resolves to https://pliego.madfam.io/AGENTS.md, a 404.
    Every Markdown link must be absolute (https) or a site path the routes serve."""
    text = (REPO / name).read_text(encoding="utf-8")
    links = MD_LINK.findall(text)
    relative = [u for u in links if not u.startswith(("https://", "/llms", "/studio/", "#"))]
    print(f"{name}: links={len(links)} relative={len(relative)}")
    assert relative == [], f"{name} links that 404 when served from a host root: {relative}"


@pytest.mark.parametrize("base", [LANDING, APP, API])
def test_security_txt_on_every_host(client, base):
    """RFC 9116 at /.well-known/security.txt on all three hosts (V3 P3-3): the SECURITY.md contact,
    an Expires in the future and less than a year ahead, and the three canonical URLs."""
    import datetime as dt

    resp = client.get("/.well-known/security.txt", base_url=base)
    assert resp.status_code == 200
    assert resp.mimetype == "text/plain"
    fields: dict[str, list[str]] = {}
    for line in resp.get_data(as_text=True).splitlines():
        key, _, value = line.partition(": ")
        fields.setdefault(key, []).append(value)
    assert fields["Contact"] == ["https://github.com/madfam-org/pliego/security/advisories/new"]
    assert "https://github.com/madfam-org/pliego/security/advisories/new" in \
        (REPO / "SECURITY.md").read_text(encoding="utf-8")
    expires = dt.datetime.fromisoformat(fields["Expires"][0].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    assert now < expires < now + dt.timedelta(days=366), "renew SECURITY_TXT_EXPIRES (static_routes.py)"
    assert fields["Canonical"] == [f"https://{h}/.well-known/security.txt" for h in
                                   ("pliego.madfam.io", "pliego-app.madfam.io", "pliego-api.madfam.io")]
    assert fields["Policy"] == ["https://github.com/madfam-org/pliego/blob/main/SECURITY.md"]


def test_docs_do_not_link_the_api_host_at_api_v1(client):
    """The API host's index is its root; GET /api/v1/ answers 404 (llms.txt linked it, V3/H5)."""
    assert client.get("/api/v1/", base_url=API).status_code == 404
    assert client.get("/", base_url=API).get_json()["service"] == "pliego-api"
    dead = re.compile(r"https://pliego-api\.madfam\.io/api/v1/?(?![\w/.-])")
    for name in ("llms.txt", "llms-full.txt", "README.md", "docs/HONEST_STATUS.md"):
        hits = dead.findall((REPO / name).read_text(encoding="utf-8"))
        assert hits == [], f"{name} links the API host at /api/v1/ (404): use https://pliego-api.madfam.io/"


def test_unknown_page_gets_the_site_404(make_app, tree):
    """Landing and app hosts answer with apps/web/404.html; the API host and /api/ do not."""
    page = tree / "apps" / "web" / "404.html"
    page.write_text('<link rel="stylesheet" href="/assets/site.css"><h1>Lost</h1>', encoding="utf-8")
    c = make_app().test_client()
    for host in (LANDING, APP):
        resp = c.get("/deep/nowhere", base_url=host)
        assert resp.status_code == 404
        assert resp.mimetype == "text/html"
        assert "<h1>Lost</h1>" in resp.get_data(as_text=True)
        assert re.search(r'href="/assets/site\.css\?v=[0-9a-f]{10}"', resp.get_data(as_text=True))
    assert "Lost" not in c.get("/deep/nowhere", base_url=API).get_data(as_text=True)
    assert c.get("/api/v1/nowhere", base_url=LANDING).mimetype == "application/json"
    page.unlink()
    assert c.get("/deep/nowhere", base_url=LANDING).status_code == 404  # still a 404 without it


def test_the_local_archive_companion_is_not_served(make_app, tree):
    """The image copies all of apps/web; the companion pilot in it is a local preview only."""
    folder = tree / "apps" / "web" / "companion"
    folder.mkdir()
    (folder / "index.html").write_text("<h1>Companion</h1>", encoding="utf-8")
    c = make_app().test_client()
    for host in (LANDING, APP):
        for path in ("/companion", "/companion/", "/companion/index.html"):
            assert c.get(path, base_url=host).status_code == 404
