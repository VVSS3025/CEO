# Sitecheck SEO

A small, dependency-free Python command-line utility for repeatable technical SEO checks. It is designed for web developers and small agencies that want a transparent checklist before and after a site launch.

## Quick start

Requires Python 3.10 or later. Run directly from a checkout:

```bash
python -m sitecheck_seo https://example.com
python -m sitecheck_seo https://example.com https://example.org --json
python -m sitecheck_seo https://example.com --strict
```

Optional installation: `python -m pip install .`, then use `sitecheck-seo` instead.

## Checks

- HTTP status, HTTPS and final redirect URL
- Title and description presence and approximate display-length hints
- Canonical URL presence, duplicates and unexpected targets
- Meta and HTTP robots index directives
- H1 structure, missing image alt attributes, language and viewport

Reports distinguish errors, warnings and informational findings. With `--strict`, warnings also produce exit status 1; otherwise only errors do. JSON output supports integration into local scripts and CI.

## Scope and limitations

This is an early release, not a crawler or a search ranking predictor. It retrieves only the URLs explicitly provided (and HTTP redirects). It does not execute JavaScript, check robots.txt or sitemaps, simulate search engines, test Core Web Vitals or validate accessibility comprehensively. Title and description length hints are heuristics, not search-engine requirements; multiple H1s and alternative canonicals may be intentional. The first 2 MiB of each response are parsed. Requests are sequential; audit only sites you are permitted to test. No report is sent to a third-party service. The network request itself is visible to the destination server.

## Development

```bash
python -m unittest discover -s tests -v
```

No runtime dependencies. Contributions and reproducible bug reports are welcome. Planned improvements include sitemap validation, HTML report export, and optional controlled crawling.

## License

MIT.
