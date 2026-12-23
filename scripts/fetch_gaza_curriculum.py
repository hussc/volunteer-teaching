"""Download every learning-package PDF listed on https://www.moe.edu.ps/gaza/subjects.

Usage: python3 -I fetch_gaza_curriculum.py <output_dir>

Writes <output_dir>/<section>/<NN subject>.pdf and <output_dir>/manifest.tsv.
Re-running skips files already downloaded.
"""
import html
import os
import re
import subprocess
import sys
import urllib.parse

PAGE = "https://www.moe.edu.ps/gaza/subjects"
UA = "Mozilla/5.0"


def fetch(url):
    return subprocess.run(["curl", "-sL", "-m", "60", "-A", UA, url],
                          check=True, capture_output=True).stdout.decode("utf-8")


def parse(page):
    """Yield (section, index, subject, url) for every table row on the page."""
    body = re.sub(r"<script.*?</script>", "", page, flags=re.S)
    for table in re.finditer(r"<h\d[^>]*>(.*?)</h\d>\s*(?:<[^t][^>]*>\s*)*<table.*?</table>", body, flags=re.S):
        section = clean(table.group(1))
        section = section[section.rfind("الرزم التعليمية"):]  # first match swallows the grade dropdown
        for row in re.finditer(r"<tr.*?</tr>", table.group(0), flags=re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", row.group(0), flags=re.S)
            link = re.search(r'href="([^"]+)"', row.group(0))
            if len(cells) >= 2 and link:
                yield section, clean(cells[0]), clean(cells[1]), link.group(1).strip()


def clean(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def safe(name):
    return re.sub(r'[\\/:*?"<>|]', "-", name).strip()


def main(out):
    rows = list(parse(fetch(PAGE)))
    if not rows:
        sys.exit("No rows parsed: page layout changed?")
    os.makedirs(out, exist_ok=True)
    failed = 0
    with open(os.path.join(out, "manifest.tsv"), "w", encoding="utf-8") as manifest:
        manifest.write("section\tindex\tsubject\turl\tfile\tstatus\n")
        for section, idx, subject, url in rows:
            url = urllib.parse.quote(url, safe=":/%?=&")  # some hrefs carry raw Arabic/spaces
            section_dir = safe(section.replace("الرزم التعليمية", "").strip(" -–"))
            path = os.path.join(out, section_dir, f"{int(idx):02d} {safe(subject)}.pdf")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if os.path.exists(path) and os.path.getsize(path) > 0:
                status = "cached"
            else:
                tmp = path + ".part"
                ok = subprocess.run(["curl", "-sfL", "--retry", "3", "-m", "900", "-A", UA,
                                     "-o", tmp, url]).returncode == 0
                if ok and open(tmp, "rb").read(5) == b"%PDF-":
                    os.replace(tmp, path)
                    status = "ok"
                else:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                    status = "failed"
                    failed += 1
            print(status, section_dir, subject, flush=True)
            manifest.write("\t".join([section_dir, idx, subject, url,
                                      os.path.relpath(path, out), status]) + "\n")
    print(f"done: {len(rows)} rows, {failed} failed")


if __name__ == "__main__":
    main(sys.argv[1])
