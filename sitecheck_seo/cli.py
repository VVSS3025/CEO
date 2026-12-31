import argparse
import json
import sys
from .audit import audit_url

def main(argv=None):
    parser = argparse.ArgumentParser(description="Audit explicitly supplied URLs for technical SEO issues.")
    parser.add_argument("urls", nargs="+", help="One or more HTTP(S) URLs")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON")
    parser.add_argument("--timeout", type=float, default=15, help="Network timeout in seconds")
    parser.add_argument("--strict", action="store_true", help="Exit 1 on warnings or errors; useful in CI")
    args = parser.parse_args(argv)
    if not 0 < args.timeout <= 120:
        parser.error("--timeout must be greater than zero and at most 120")
    reports = []
    failed = False
    for url in args.urls:
        try:
            report = audit_url(url, args.timeout)
        except (ValueError, OSError) as exc:
            report = {"url": url, "findings": [{"code": "request_failed", "severity": "error", "message": str(exc)}]}
            failed = True
        reports.append(report)
        failed |= any(f["severity"] == "error" or (args.strict and f["severity"] == "warning") for f in report["findings"])
    if args.json:
        print(json.dumps(reports, indent=2, ensure_ascii=False))
    else:
        for report in reports:
            print(f'\n{report["url"]} — HTTP {report.get("status", "unavailable")}')
            for f in report["findings"]:
                print(f'  [{f["severity"].upper()}] {f["code"]}: {f["message"]}')
            if not report["findings"]:
                print("  No findings from implemented checks.")
    return int(failed)

if __name__ == "__main__":
    sys.exit(main())
