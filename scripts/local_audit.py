"""Run existing visual crawler without GitHub Actions or a Cloudflare connection."""
import argparse
import asyncio
import base64
import json
import sys
import time
import uuid
from pathlib import Path

class Evidence:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=False)
        self.pages = []
        self.file_evidence = []
        self.terminal = None
        self.sequence = 0

    async def emit(self, client, crawl_id, event_type, **payload):
        self.sequence += 1
        event = dict(payload, crawl_id=crawl_id, type=event_type,
                     timestamp=int(time.time()*1000))
        image = event.pop("image", None)
        if image and event_type == "screenshot":
            name = f"evidence-{self.sequence:06d}.jpg"
            (self.directory / name).write_bytes(base64.b64decode(image, validate=True))
            event["evidence"] = name
            if str(event.get("mode", "")).startswith("file_"):
                self.file_evidence.append({k: event.get(k) for k in ("url","page","device","mode","evidence")})
        if event_type == "frame":
            return
        with (self.directory / "events.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
        if event_type == "page_done":
            self.pages.append(event)
        if event_type in ("completed", "failed"):
            self.terminal = event_type

    def finish(self):
        workflows = [{"url": page.get("url"), "result": page.get("checks", {}).get("file_audit", {}).get("workflow")} for page in self.pages]
        workflows = [item for item in workflows if item["result"] is not None]
        result = {
            "file_workflows": workflows,
            "file_evidence": self.file_evidence,
            "execution": self.terminal or "interrupted",
            "pages": self.pages,
            "functional_verification": "NOT_TESTED",
            "note": "Crawler completion is not proof that website functions work."
        }
        temp = self.directory / "report.tmp"
        temp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.directory / "report.json")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--max-pages", type=int, choices=range(1,101), default=20)
    parser.add_argument("--devices", default="Desktop,Tablet,Mobile")
    parser.add_argument("--screenshot-mode", choices=("viewport","full_page","both"), default="both")
    parser.add_argument("--authorized", action="store_true", required=True)
    parser.add_argument("--file-contracts", type=Path)
    parser.add_argument("--authorize-file-tests", action="store_true")
    args = parser.parse_args()
    if args.file_contracts and not args.authorize_file_tests:
        parser.error("File workflows require explicit authorization")
    import visual_crawler
    evidence = Evidence(args.output)
    run_id = uuid.uuid4().hex
    original_emit, original_argv = visual_crawler.emit, sys.argv
    visual_crawler.emit = evidence.emit
    sys.argv = [original_argv[0], "--crawl-id", run_id, "--url", args.url,
                "--max-pages", str(args.max_pages), "--devices", args.devices,
                "--screenshot-mode", args.screenshot_mode]
    if args.file_contracts:
        sys.argv.extend(["--file-contracts", str(args.file_contracts), "--authorize-file-tests"])
    try:
        asyncio.run(visual_crawler.main())
    except BaseException:
        evidence.terminal = "failed"
        raise
    finally:
        visual_crawler.emit, sys.argv = original_emit, original_argv
        evidence.finish()
    return 0 if evidence.terminal == "completed" and evidence.pages and all(
        not page.get("error") and isinstance(page.get("status"), int)
        and 200 <= page["status"] < 400 for page in evidence.pages) else 1

if __name__ == "__main__":
    raise SystemExit(main())
