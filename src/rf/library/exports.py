"""Local views only. Never export page text, PDF attachments or institutional sessions."""
import csv
import re
from html import escape
from urllib.parse import quote, urlsplit

STYLE = """
body{background:#f4f6f4;color:#163347;margin:5% auto;font:16px/1.55 'Segoe UI',sans-serif;width:92%;max-width:1200px}
h1{font:600 36px Georgia;margin:12px 0}small{color:#12655a;font-weight:600;letter-spacing:2px}
section{display:flex;flex-wrap:wrap;gap:12px;margin:32px 0}article{flex:1 1 140px;background:white;padding:18px;border-top:3px solid #16746b}
strong{font-size:28px;display:block}table{width:100%;border-collapse:collapse;background:white}
th,td{text-align:left;border-bottom:1px solid #dde5e5;padding:14px;vertical-align:top;overflow-wrap:anywhere}
td:nth-child(2){width:44%}a{color:#09685c}p{max-width:84ch}section+p{color:#46606d}
"""


def safe_csv(v):
    s = str(v) if v is not None else ""
    return "'"+s if s.lstrip().startswith(("=", "+", "-", "@")) else s


def line(v):
    return " ".join(v.split())


def report(db, root):
    rows = db.execute("""SELECT r.id,r.doi,r.title,r.authors,r.pubyear,r.citation,r.version,r.url,
        CASE WHEN EXISTS(SELECT 1 FROM holds h WHERE h.report_id=r.id)
             THEN 'Check metadata'
        WHEN EXISTS(SELECT 1 FROM documents d WHERE d.report_id=r.id AND d.state='confirmed')
             THEN 'Confirmed'
        WHEN EXISTS(SELECT 1 FROM documents d WHERE d.report_id=r.id) THEN 'Check PDF'
        WHEN EXISTS(SELECT 1 FROM locations l WHERE l.report_id=r.id) THEN 'Public lead'
        WHEN r.doi IS NULL THEN 'Manual lookup'
        WHEN EXISTS(SELECT 1 FROM lookups u WHERE u.report_id=r.id AND u.provider IN ('openalex','unpaywall')
                    AND status='ok') THEN 'Library lookup'
        ELSE 'Pending' END AS stage
        FROM reports r ORDER BY stage,r.id""").fetchall()
    dest = root/"Exports"
    html = ['<!doctype html><html lang="en"><meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">',
            '<title>Private research library</title><style>'+STYLE+'</style>',
            '<body><small>PRIVATE LIBRARY &nbsp; / &nbsp; LOCAL SNAPSHOT</small><h1>Literature access</h1>',
            '<p>Each record represents an edition. A public lead still needs a rights and identity check. '
            'Confirmation records a human edition check. It says nothing about the reliability of a claim.</p><section>']
    for name, n in (("Editions", len(rows)), ("Public leads", sum(r[-1]=="Public lead" for r in rows)),
                    ("Check PDF", sum(r[-1]=="Check PDF" for r in rows)),
                    ("Library or manual", sum(r[-1] in ("Library lookup","Manual lookup") for r in rows)),
                    ("Confirmed", sum(r[-1]=="Confirmed" for r in rows))):
        html.append(f"<article>{name}<strong>{n}</strong></article>")
    html.append('</section><p>Use Ctrl+F to find a record. See queue.csv for open tasks, locations.csv for access '
                'options and documents.csv for file checks.</p>')
    if not rows:
        html.append("<h2>Ready for the first authorised batch</h2><p>No papers have been imported.</p>")
    html.append("<table><tr><th>ID</th><th>Publication</th><th>Edition</th><th>Status</th><th>Source</th></tr>")
    ris = []
    queue = []
    titles = {}
    similar = []
    for key, doi, title, authors, year, citation, version, url, state in rows:
        link = "https://doi.org/"+quote(doi, safe="/") if doi else url
        anchor = ""
        if link.startswith("https://") and urlsplit(link).hostname:
            anchor = '<a rel="noreferrer" href="'+escape(link)+'">Open</a>'
        label = title or citation or doi
        norm = " ".join(re.findall(r"\w+", title.casefold()))
        if len(norm) >= 16:
            if norm in titles:
                similar.append((titles[norm], key, title))
            else:
                titles[norm] = key
        html.append("<tr>"+"".join(f"<td>{escape(s)}</td>" for s in (key,label,version,state))
                    +f"<td>{anchor}</td></tr>")
        if state != "Confirmed":
            queue.append((key,state,label,doi,version,link))
        if title and state != "Check metadata":
            ris += ["TY  - GEN", "ID  - "+key, "TI  - "+line(title)]
            ris.extend("AU  - "+line(a) for a in authors.split("|") if a.strip())
            if year:
                ris.append("PY  - "+line(year))
            if doi:
                ris.append("DO  - "+line(doi))
            if link:
                ris.append("UR  - "+line(link))
            ris.extend(["ER  - ", ""])
    html.append("</table></body></html>")
    (root/"Library.html").write_text("\n".join(html), encoding="utf-8")
    (dest/"zotero.ris").write_text("\n".join(ris), encoding="utf-8")
    tables = {"queue": (["report_id","task","title_or_citation","doi","version","link"], queue),
              "possible_versions": (["first_id","other_id","title"], similar)}
    for name, fields in {"locations": "report_id,provider,version,licence,direct,url",
                         "field_history": "obs_id,report_id,external_id,provider,source_hash,source_row,field,observed_value,previous_value,conflicts,decision,reviewer,reason,observed,decided",
                         "unresolved": "obs_id,report_id,external_id,provider,conflicts,original_fields,prior_fields,observed",
                         "relations": "source_id,target_id,relation,reviewer,reason,recorded",
                         "current_relations": "source_id,target_id,relation,reviewer,reason,recorded",
                         "retrievals": "run_id,external_id,source_hash",
                         "editions": "work_id,id,doi,title,version",
                         "documents": "report_id,digest,category,edition,pages,sparse,state,source",
                         "lookups": "report_id,provider,status,checked",
                         "citations": "report_id,identifier,provider",
                         "events": "report_id,action,detail,logged",
                         "aliases": "external_id,report_id,source_hash"}.items():
        tables[name] = (fields.split(","), db.execute(f"SELECT {fields} FROM {name} ORDER BY 1,2").fetchall())
    for name, (header, records) in tables.items():
        with (dest/(name+".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            out = csv.writer(f)
            out.writerow(header)
            out.writerows([safe_csv(x) for x in r] for r in records)
    return len(rows)
