"""Check the current main version and dispatch only missing stable tag builds."""

import argparse
import datetime as dt
import json
import re
import subprocess
import time

REPO = "Ichinose520122/3x-ui"
WORKFLOWS = ("release.yml", "docker.yml")


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True, encoding="utf-8").strip()


def api(path):
    return json.loads(gh("api", f"repos/{REPO}/{path}"))


def tag_commit(tag):
    refs = api(f"git/matching-refs/tags/{tag}")
    for ref in refs:
        if ref["ref"] == f"refs/tags/{tag}":
            obj = ref["object"]
            if obj["type"] == "tag":  # annotated tag
                return api(f"git/tags/{obj['sha']}")["object"]["sha"]
            return obj["sha"]
    return None


def missing_builds(tag, sha):
    # A main build on the same commit produces dev-latest, not a stable package.
    # A failed or cancelled build is an explicit result and needs human review.
    missing = []
    for workflow in WORKFLOWS:
        runs = api(f"actions/workflows/{workflow}/runs?head_sha={sha}&branch={tag}&per_page=1")
        if runs["total_count"] == 0:
            missing.append(workflow)
    if missing:
        latest = api("releases/latest")["tag_name"]
        if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", latest):
            raise ValueError("Unrecognized latest release tag")
        if tuple(map(int, latest[1:].split("."))) > tuple(map(int, tag[1:].split("."))):
            return []
        if latest == tag and "release.yml" in missing:
            missing.remove("release.yml")
    return missing


def ensure_release(*, dispatch=False, create_tag=None, expected_tag=None):
    main = api("commits/main")
    sha = main["sha"]
    version = gh("api", "-H", "Accept: application/vnd.github.raw+json",
                 f"repos/{REPO}/contents/internal/config/version?ref={sha}")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Expected a stable version in internal/config/version")
    tag = f"v{version}"
    if expected_tag and expected_tag != tag:
        print(f"Ignoring {expected_tag}, main expects {tag}.")
        return
    if create_tag and create_tag != tag:
        raise ValueError(f"main expects {tag}, refusing to create {create_tag}")
    target = tag_commit(tag)
    if target is None and create_tag:
        # Local maintainer command only. No ref update, force push or tag deletion.
        gh("api", f"repos/{REPO}/git/refs", "-f", f"ref=refs/tags/{tag}", "-f", f"sha={sha}")
        target = tag_commit(tag)
        if target != sha:
            raise RuntimeError("Could not verify newly created tag")
    if target != sha:
        if create_tag:
            raise ValueError(f"Existing {tag} does not point at main")
        print(f"No matching tag for main at {sha}.")
        return
    # Do not replay historical builds after GitHub expires their run records.
    stamp = dt.datetime.fromisoformat(main["commit"]["committer"]["date"].replace("Z", "+00:00"))
    if not create_tag and dt.datetime.now(dt.timezone.utc) - stamp > dt.timedelta(days=2):
        print(f"Skipping historical version {tag}.")
        return
    missing = missing_builds(tag, sha)
    print(f"{tag} at {sha}, missing builds: {', '.join(missing) or 'none'}", flush=True)
    if not missing or not (dispatch or create_tag):
        return
    # Allow delayed push runs to appear, then recheck both refs and each workflow.
    time.sleep(45 if create_tag else 90)
    if api("commits/main")["sha"] != sha or tag_commit(tag) != sha:
        raise RuntimeError("Release refs changed while waiting")
    for workflow in missing_builds(tag, sha):
        if workflow in missing:
            print(gh("workflow", "run", workflow, "--repo", REPO, "--ref", tag))
    for _ in range(3):
        time.sleep(10)
        pending = missing_builds(tag, sha)
        if not pending:
            return
    raise RuntimeError(f"No run registered for {tag}: {pending}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dispatch", action="store_true", help="start missing builds for an existing tag")
    mode.add_argument("--create-tag", metavar="vX.Y.Z", help="tag the current main version and ensure both builds")
    parser.add_argument("--expected-tag", help="ignore unrelated tag events")
    ensure_release(**vars(parser.parse_args()))
