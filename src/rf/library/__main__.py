"""Only discover, lookup and fetch contact external services. zotero reads Desktop locally."""
import argparse
import sys
from pathlib import Path

from . import catalog, documents, exports, history, providers, reconcile


def main():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="action", required=True)
    for name in ("init", "report", "verify"):
        commands.add_parser(name)
    cmd = commands.add_parser("fetch")
    cmd.add_argument("--limit", type=int, required=True)
    cmd.add_argument("--retry-interrupted", action="store_true")
    cmd = commands.add_parser("discover")
    cmd.add_argument("query")
    cmd.add_argument("--limit", type=int, required=True)
    cmd.add_argument("--pages", type=int, default=1)
    cmd.add_argument("--reviewer", default="local")
    cmd = commands.add_parser("reconcile")
    for name in ("manifest", "left", "right"):
        cmd.add_argument(name, type=Path)
    cmd.add_argument("--stage", required=True, choices=["title_abstract", "full_text"])
    cmd.add_argument("--criteria", required=True)
    cmd = commands.add_parser("impact")
    cmd.add_argument("claims", type=Path)
    cmd.add_argument("links", type=Path)
    for name in ("decide", "relate"):
        cmd = commands.add_parser(name)
        if name == "decide":
            cmd.add_argument("observation")
            cmd.add_argument("decision", choices=["retain", "replace", "reject"])
        else:
            cmd.add_argument("source")
            cmd.add_argument("target")
            cmd.add_argument("relation", choices=history.RELATIONS)
        cmd.add_argument("--reviewer", required=True)
        cmd.add_argument("--reason", required=True)
    cmd = commands.add_parser("import")
    cmd.add_argument("csv", type=Path)
    commands.add_parser("zotero-check", help="Check the linked project collection without reading items")
    cmd = commands.add_parser("zotero-link", help="Link the top-level project collection locally")
    cmd.add_argument("collection", help="Personal collection key")
    cmd = commands.add_parser("zotero", help="Stage a read-only metadata snapshot")
    cmd.add_argument("collection", nargs="?", help="Optional collection key, defaults to the linked project")
    cmd = commands.add_parser("lookup")
    cmd.add_argument("provider", choices=["crossref", "openalex", "unpaywall"])
    cmd.add_argument("--limit", type=int, required=True)
    cmd.add_argument("--refresh", action="store_true")
    cmd = commands.add_parser("attach")
    cmd.add_argument("report")
    cmd.add_argument("filename", type=Path)
    cmd.add_argument("--edition", required=True)
    cmd.add_argument("--category", choices=["Public", "Institutional"], required=True)
    cmd.add_argument("--basis", required=True, help="Basis for storing and extracting this document locally")
    cmd = commands.add_parser("confirm")
    cmd.add_argument("digest")
    cmd.add_argument("--note", required=True)
    cmd = commands.add_parser("find")
    cmd.add_argument("phrase")
    args = p.parse_args()
    root = catalog.ROOT
    if hasattr(args, "limit") and not 1 <= args.limit <= 100:
        p.error("Choose a request cap from 1 to 100")
    if args.action == "init":
        catalog.initialise(root)
    if args.action == "reconcile":
        result = reconcile.compare(args.manifest, args.left, args.right, args.criteria, args.stage)
        print("Private comparison:", reconcile.save(root, result).name)
        print("Eligible pairs:", result["eligible"], "Issues:", len(result["issues"]))
        return
    if args.action in ("zotero-link", "zotero-check"):
        from .zotero import PROJECT, check_project
        _, count = check_project(root, getattr(args, "collection", None))
        print(f"Connected to Zotero Desktop | {PROJECT} | Items: {count}")
        return
    if args.action == "zotero":
        from .zotero import snapshot
        print("Review before importing:", snapshot(root, args.collection).name)
        return
    with catalog.connect(root) as db:
        if args.action == "impact":
            result = reconcile.impact(db, args.claims, args.links)
            print("Private claim review:", reconcile.save(root, result, "impact").name)
            return
        if args.action == "discover":
            print("Candidate files under Metadata:", providers.discover(
                root, args.query, args.limit, pages=args.pages, reviewer=args.reviewer))
            return
        if args.action == "import":
            print("New report identifiers:", catalog.ingest(db, args.csv))
        elif args.action == "decide":
            history.decide(db, args.observation, args.decision, args.reviewer, args.reason)
        elif args.action == "relate":
            history.relate(db, args.source, args.target, args.relation, args.reviewer, args.reason)
        elif args.action == "lookup":
            providers.lookup(db, args.provider, args.limit, args.refresh)
        elif args.action == "attach":
            path = args.filename.resolve(strict=True)
            if path.parent != (root/"Inbox").resolve() or path.suffix.lower() != ".pdf":
                p.error("Place one permitted PDF in the private Inbox")
            if path.stat().st_size > providers.MAX_PDF:
                p.error("Document exceeds limit")
            documents.store(db, root, args.report, path.read_bytes(), "manual", args.category,
                            args.edition, args.basis)
        elif args.action == "confirm":
            documents.confirm(db, root, args.digest, args.note)
        elif args.action == "fetch":
            documents.fetch(db, root, args.limit, args.retry_interrupted)
        elif args.action == "verify":
            print("Verified file and page counts:", documents.verify(db, root))
        elif args.action == "find":
            hits = db.execute("""SELECT d.report_id, p.page, d.state FROM pages p JOIN documents d
                 ON d.digest=p.digest WHERE contains(lower(body),lower(?))
                 ORDER BY d.report_id,p.page LIMIT 100""", [args.phrase]).fetchall()
            for key, page, state in hits:
                print(key, page, state)
            return
        print("Catalogue editions:", exports.report(db, root))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
