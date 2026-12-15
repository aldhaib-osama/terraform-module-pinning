"""Offline check of Terraform module sources for pinning.

Reads .tf files and reports module blocks whose source is not pinned to an
exact version or commit: registry modules without a version constraint, git
sources without a ref, and plain http sources. It never runs Terraform and
never downloads anything; it reads files you point it at.

This is an educational review aid, not a supply-chain security guarantee.
"""
import argparse
import json
import os
import re
import sys

MODULE_START = re.compile(r'^\s*module\s+"([^"]+)"\s*\{')
SOURCE = re.compile(r'^\s*source\s*=\s*"([^"]+)"', re.MULTILINE)
VERSION = re.compile(r'^\s*version\s*=\s*"([^"]+)"', re.MULTILINE)
EXACT_VERSION = re.compile(r'^\s*=?\s*\d+\.\d+\.\d+\s*$')


def split_blocks(text):
    """Yield (name, body) for each module block, tracking brace depth."""
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        match = MODULE_START.match(lines[index])
        if not match:
            index += 1
            continue
        name = match.group(1)
        depth = lines[index].count("{") - lines[index].count("}")
        body = []
        index += 1
        while index < len(lines) and depth > 0:
            depth += lines[index].count("{") - lines[index].count("}")
            body.append(lines[index])
            index += 1
        yield name, "\n".join(body)


def classify(source, version):
    """Return (finding_type, severity, detail) or None for a pinned source."""
    source = source.strip()
    if source.startswith("git::") or source.startswith("git@"):
        if "?ref=" in source:
            return None
        return ("unpinned-git-source", "high",
                "git module source without an explicit ref")
    if source.startswith(("http://", "https://")):
        return ("unpinned-http-source", "high",
                "module fetched over plain URL with no version")
    if source.startswith(("./", "../", "/")):
        return ("local-path-source", "low",
                "local path source, reviewed with the repository")
    if version is None:
        return ("unpinned-registry-module", "medium",
                "registry module with no version constraint")
    if not EXACT_VERSION.match(version.strip()):
        return ("floating-version-constraint", "low",
                "version constraint %s allows more than one release" % version.strip())
    return None


def audit_file(path):
    findings = []
    with open(path, encoding="utf-8", errors="ignore") as handle:
        text = handle.read()
    for name, body in split_blocks(text):
        source_match = SOURCE.search(body)
        version_match = VERSION.search(body)
        source = source_match.group(1) if source_match else None
        version = version_match.group(1) if version_match else None
        if source is None:
            findings.append({
                "type": "missing-source",
                "severity": "high",
                "file": path,
                "module": name,
                "detail": "module block with no source",
            })
            continue
        result = classify(source, version)
        if result:
            finding_type, severity, detail = result
            findings.append({
                "type": finding_type,
                "severity": severity,
                "file": path,
                "module": name,
                "detail": "%s (%s)" % (detail, source),
            })
    return findings


def iter_tf_files(root):
    if os.path.isfile(root):
        yield root
        return
    for directory, subdirectories, filenames in os.walk(root):
        subdirectories[:] = [d for d in subdirectories
                             if d not in {".git", ".terraform", "node_modules"}]
        for filename in sorted(filenames):
            if filename.endswith(".tf"):
                yield os.path.join(directory, filename)


def scan(root):
    findings = []
    files = 0
    for path in iter_tf_files(root):
        files += 1
        findings.extend(audit_file(path))
    return {"files_scanned": files, "findings": findings}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", help="directory or .tf file to scan")
    args = parser.parse_args(argv)
    if not os.path.exists(args.path):
        sys.stderr.write("error: %s does not exist\n" % args.path)
        return 2
    report = scan(args.path)
    json.dump(report, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 1 if any(f["severity"] == "high" for f in report["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())
