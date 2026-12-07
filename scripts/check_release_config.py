#!/usr/bin/env python3
"""Static checks on the release configuration. Runs in GitHub Actions.

It never talks to a store. It catches the mistakes that otherwise surface
only on a paid Mac runner, or after an upload:

* codemagic.yaml is valid YAML and has the expected workflows and steps
* no workflow triggers automatically (releases are started by hand)
* the bundle ID / package name agree across codemagic.yaml, the Appfiles,
  the Xcode project and build.gradle.kts
* nothing that looks like a secret value is committed
* release notes fit Google Play's 500 character limit
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
errors: list[str] = []


def fail(msg: str) -> None:
    errors.append(msg)


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


# 1. codemagic.yaml structure -------------------------------------------------
config = yaml.safe_load(read("codemagic.yaml"))
workflows = config.get("workflows") or {}
for name in ("ios-release", "android-release", "ios-sanity"):
    if name not in workflows:
        fail(f"codemagic.yaml: workflow '{name}' is missing")

for name, wf in workflows.items():
    events = (wf.get("triggering") or {}).get("events")
    if events:
        fail(f"codemagic.yaml: '{name}' triggers on {events}; releases must be manual")
    if not wf.get("scripts"):
        fail(f"codemagic.yaml: '{name}' has no scripts")
    env = wf.get("environment") or {}
    for tool in ("flutter", "xcode"):
        if env.get(tool) in ("stable", "latest"):
            fail(f"codemagic.yaml: '{name}' uses {tool}: {env[tool]}; pin a version")


def step_names(wf_name: str) -> str:
    return " | ".join(s.get("name", "") for s in workflows.get(wf_name, {}).get("scripts", []))


if "TestFlight" not in step_names("ios-release"):
    fail("codemagic.yaml: ios-release has no TestFlight upload step")
if "Google Play" not in step_names("android-release"):
    fail("codemagic.yaml: android-release has no Google Play upload step")
for wf_name in ("ios-release", "android-release"):
    if "Next build number" not in step_names(wf_name):
        fail(f"codemagic.yaml: {wf_name} does not fetch the build number from the store")

# 2. Identifiers agree --------------------------------------------------------
ids = {
    "codemagic ios-release BUNDLE_ID": workflows.get("ios-release", {}).get("environment", {}).get("vars", {}).get("BUNDLE_ID"),
    "codemagic android-release PACKAGE_NAME": workflows.get("android-release", {}).get("environment", {}).get("vars", {}).get("PACKAGE_NAME"),
}
m = re.search(r'ENV\.fetch\("BUNDLE_ID",\s*"([^"]+)"\)', read("ios/fastlane/Appfile"))
ids["ios/fastlane/Appfile"] = m and m.group(1)
m = re.search(r'ENV\.fetch\("PACKAGE_NAME",\s*"([^"]+)"\)', read("android/fastlane/Appfile"))
ids["android/fastlane/Appfile"] = m and m.group(1)
m = re.search(r'applicationId\s*=\s*"([^"]+)"', read("android/app/build.gradle.kts"))
ids["android/app/build.gradle.kts"] = m and m.group(1)
runner_ids = set(re.findall(r"PRODUCT_BUNDLE_IDENTIFIER = ([^;]+);", read("ios/Runner.xcodeproj/project.pbxproj")))
runner_ids = {i for i in runner_ids if not i.endswith("RunnerTests")}
ids["ios/Runner.xcodeproj"] = runner_ids.pop() if len(runner_ids) == 1 else f"ambiguous {sorted(runner_ids)}"

if len(set(ids.values())) != 1:
    fail("bundle ID / package name differ:\n    " + "\n    ".join(f"{k}: {v}" for k, v in ids.items()))

# 3. No committed secrets -----------------------------------------------------
SECRET_PATTERNS = {
    "private key block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "Google service account": re.compile(r'"type"\s*:\s*"service_account"'),
    "Google API key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "inline password": re.compile(r"(?m)^\s*(store|key)Password=(?!CHANGE_ME)\S+"),
}
SKIP_DIRS = {".git", ".dart_tool", "build", ".gradle", "Pods"}
FORBIDDEN_FILES = (".jks", ".keystore", ".p8", ".p12", ".mobileprovision")
for path in ROOT.rglob("*"):
    if any(part in SKIP_DIRS for part in path.parts) or not path.is_file():
        continue
    rel = path.relative_to(ROOT).as_posix()
    if path.suffix in FORBIDDEN_FILES or path.name == "key.properties":
        fail(f"{rel}: signing material must not be committed")
        continue
    if rel == "scripts/check_release_config.py" or path.stat().st_size > 1_000_000:
        continue
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        continue
    for label, pattern in SECRET_PATTERNS.items():
        if pattern.search(text):
            fail(f"{rel}: looks like a committed secret ({label})")

# 4. Release notes ------------------------------------------------------------
for notes in (ROOT / "release_notes").glob("*.txt"):
    length = len(notes.read_text(encoding="utf-8").strip())
    if length == 0:
        fail(f"{notes.relative_to(ROOT).as_posix()}: empty release notes")
    if length > 500:
        fail(f"{notes.relative_to(ROOT).as_posix()}: {length} chars, Google Play allows 500")

if errors:
    print("Release config check FAILED:")
    for e in errors:
        print(f"  - {e}")
    sys.exit(1)
print(f"Release config OK ({len(workflows)} workflows, id {next(iter(ids.values()))})")
