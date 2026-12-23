"""Weekly network audit. Separate from offline UI and pytest runs."""

import csv
import io
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import urldefrag

from mlcourse.sources import REFERENCES


def check(url):
    import requests
    from bs4 import BeautifulSoup

    row = dict(
        url=url,
        date=datetime.now().isoformat(timespec="seconds"),
        status="",
        final="",
        title="",
        redirects="",
        anchors=set(),
        pages=None,
        error="",
    )
    try:
        with requests.get(url, timeout=(6, 15), stream=True) as response:
            row.update(
                status=response.status_code,
                final=response.url,
                redirects=" → ".join(str(s.status_code) for s in response.history),
            )
            if not response.ok:
                return row
            data = bytearray()
            for chunk in response.iter_content(64 * 1024):
                data.extend(chunk)
                if len(data) > 32 * 1024 * 1024:
                    raise ValueError("Document over 32 MiB")
            if data[:4] == b"%PDF":
                import pypdf

                document = pypdf.PdfReader(io.BytesIO(data))
                row.update(
                    pages=len(document.pages), title=document.metadata.title if document.metadata else "PDF"
                )
            else:
                tree = BeautifulSoup(bytes(data), "html.parser")
                row.update(
                    title=tree.title.get_text(strip=True) if tree.title else "",
                    anchors={node["id"] for node in tree.select("[id]")},
                )
    except Exception as exc:
        row["error"] = type(exc).__name__
    return row


def verify():
    dest = Path("artifacts/links")
    dest.mkdir(exist_ok=True, parents=True)
    links = [
        (key, role, *urldefrag(ref[role])) for key, ref in REFERENCES.items() for role in ("url", "general")
    ]
    urls = sorted({x[2] for x in links})
    with ThreadPoolExecutor(5) as pool:
        results = dict(zip(urls, pool.map(check, urls)))
    # A browser can have a different certificate store. Do not waive TLS checks.
    ambiguous = [r for r in results.values() if r["error"] or r["status"] in (403, 429)]
    if ambiguous:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            p = browser.new_page()
            for row in ambiguous:
                try:
                    response = p.goto(row["url"], wait_until="domcontentloaded", timeout=16000)
                    row.update(
                        status=response.status,
                        final=p.url,
                        title=p.title(),
                        anchors=set(p.locator("[id]").evaluate_all("els=>els.map(e=>e.id)")),
                        error="Chromium after " + (row["error"] or str(row["status"])),
                    )
                except Exception:
                    pass
            browser.close()
    failed = set()
    with (dest / "sources.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(
            [
                "key",
                "section",
                "role",
                "url",
                "date",
                "status",
                "final",
                "redirects",
                "title",
                "fragment",
                "note",
            ]
        )
        for key, role, url, fragment in links:
            r = results[url]
            ok = not fragment or (fragment in r["anchors"])
            if fragment.startswith("page="):
                ok = 1 <= int(fragment[5:]) <= (r["pages"] or 0)
            unreadable = r["error"] and not r["error"].startswith("Chromium after ")
            if r["status"] != 200 or not ok or unreadable:
                failed.add((url, r["status"], fragment))
            writer.writerow(
                [
                    key,
                    REFERENCES[key]["section"],
                    role,
                    REFERENCES[key][role],
                    r["date"],
                    r["status"],
                    r["final"],
                    r["redirects"],
                    r["title"],
                    ok,
                    r["error"],
                ]
            )
    print(len(urls), "documents,", len(links), "references, review:", sorted(failed))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    verify()
