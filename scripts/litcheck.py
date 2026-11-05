"""Check arXiv references: metadata, venue hints, OpenAlex citations, first-page affiliations.

    uv run python scripts/litcheck.py 2506.13131 2507.19457
    uv run python scripts/litcheck.py --ids-file ids.txt --out lit.tsv

This is the check behind docs/READING_LIST.md. Needs curl. Affiliations are read from the
first PDF page with pdftotext when it is installed; otherwise that column is empty. OpenAlex
citation counts undercount preprints, so use them for relative ranking only. Downloaded PDFs
are parsed with pdftotext and deleted; nothing is executed from them.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

NS = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
VENUE = re.compile(r"accept|ICLR|NeurIPS|ICML|\bACL\b|EMNLP|NAACL|TMLR|COLM|AAAI|ICSE|"
                   r"oral|spotlight|workshop|Findings|technical report", re.I)
UA = "mini-evolve-litcheck/0.1"


def curl(url, out=None, timeout=60):
    cmd = ["curl", "-sS", "-L", "--max-time", str(timeout), "-A", UA, url]
    if out:
        r = subprocess.run(cmd + ["-o", out], capture_output=True, timeout=timeout + 10)
        return r.returncode == 0
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 10).stdout


def arxiv_meta(ids):
    """Title, authors, date and the comment/journal fields (where venues are announced)."""
    meta = {}
    for i in range(0, len(ids), 50):
        batch = ids[i:i + 50]
        xml = curl("https://export.arxiv.org/api/query?id_list=" + ",".join(batch)
                   + "&max_results=60")
        try:
            root = ET.fromstring(xml)
        except ET.ParseError:
            continue
        for e in root.findall("a:entry", NS):
            aid = re.sub(r"v\d+$", "", e.findtext("a:id", "", NS).rsplit("/", 1)[-1])
            comment = (e.findtext("x:comment", "", NS) or "") + " " + \
                      (e.findtext("x:journal_ref", "", NS) or "")
            meta[aid] = {
                "title": re.sub(r"\s+", " ", e.findtext("a:title", "", NS)).strip(),
                "authors": "; ".join(a.findtext("a:name", "", NS)
                                     for a in e.findall("a:author", NS)),
                "published": e.findtext("a:published", "", NS)[:10],
                "comment": re.sub(r"\s+", " ", comment).strip(),
            }
        if i + 50 < len(ids):
            time.sleep(3)                      # arXiv asks for a pause between API calls
    return meta


def openalex(aid):
    """(citation count, venue) from OpenAlex via the arXiv DOI; venue blank if only arXiv."""
    raw = curl(f"https://api.openalex.org/works/https://doi.org/10.48550/arXiv.{aid}"
               "?select=cited_by_count,primary_location")
    try:
        d = json.loads(raw)
    except json.JSONDecodeError:
        return None, ""
    src = ((d.get("primary_location") or {}).get("source") or {}).get("display_name") or ""
    return d.get("cited_by_count"), "" if "arxiv" in src.lower() else src


def first_page(aid):
    """Text before the abstract on page 1: title, authors, affiliations."""
    if not shutil.which("pdftotext"):
        return ""
    fd, path = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)
    try:
        if not curl(f"https://arxiv.org/pdf/{aid}", out=path):
            return ""
        txt = subprocess.run(["pdftotext", "-l", "1", "-layout", path, "-"],
                             capture_output=True, text=True, timeout=60).stdout
    except (subprocess.SubprocessError, OSError):
        return ""
    finally:
        os.unlink(path)
    txt = re.sub(r"\s+", " ", txt)
    cut = txt.find("Abstract")
    return (txt[:cut] if cut > 200 else txt)[:500].strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ids", nargs="*", help="arXiv IDs such as 2506.13131")
    ap.add_argument("--ids-file", help="file with one arXiv ID per line")
    ap.add_argument("--out", help="write a TSV here instead of stdout")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    ids = list(args.ids)
    if args.ids_file:
        ids += [ln.strip() for ln in open(args.ids_file) if ln.strip()]
    ids = sorted(set(ids))
    if not ids:
        sys.exit("no arXiv IDs given")

    meta = arxiv_meta(ids)

    def row(aid):
        cites, venue = openalex(aid)
        m = meta.get(aid, {})
        hint = " | ".join(x for x in (venue, m.get("comment", "")) if x)
        hint = hint if VENUE.search(hint) else venue
        return [aid, m.get("title", "?"), m.get("published", ""), str(cites or ""),
                hint[:120], first_page(aid), m.get("authors", "")[:200]]

    with ThreadPoolExecutor(args.workers) as ex:
        rows = list(ex.map(row, ids))
    header = ["arxiv", "title", "published", "openalex_cites", "venue_hint",
              "first_page", "authors"]
    out = open(args.out, "w") if args.out else sys.stdout
    with out:
        out.write("\t".join(header) + "\n")
        for r in rows:
            out.write("\t".join(c.replace("\t", " ") for c in r) + "\n")


if __name__ == "__main__":
    main()
