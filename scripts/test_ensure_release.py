import datetime as dt
import unittest
from unittest.mock import patch

import ensure_release as guard


class CheckRelease(unittest.TestCase):
    def setUp(self):
        self.tag = "v3.12.3"
        self.sha = "a" * 40
        self.latest = "v3.12.2"
        self.runs = set()
        self.ref = self.sha
        self.sent = []
        self.when = dt.datetime.now(dt.timezone.utc)
        for target, handler in [(guard, ("api", self.api)), (guard, ("gh", self.gh)),
                                (guard.time, ("sleep", lambda _: None))]:
            mock = patch.object(target, *handler)
            mock.start()
            self.addCleanup(mock.stop)

    def gh(self, *args):
        if args[:2] == ("api", "-H"):
            self.assertTrue(args[-1].endswith(f"version?ref={self.sha}"))
            return self.tag[1:]
        if args[0] == "api":
            self.assertEqual(args[1:], (f"repos/{guard.REPO}/git/refs", "-f",
                                        f"ref=refs/tags/{self.tag}", "-f", f"sha={self.sha}"))
            self.assertIsNone(self.ref)
            self.ref = self.sha
            return ""
        self.assertEqual(args[:2], ("workflow", "run"))
        self.assertEqual(args[3:], ("--repo", guard.REPO, "--ref", self.tag))
        self.sent.append(args[2])
        self.runs.add(args[2])
        return args[2]

    def api(self, path):
        if path == "commits/main":
            return {"sha": self.sha, "commit": {"committer": {"date": self.when.isoformat()}}}
        if path == f"git/matching-refs/tags/{self.tag}":
            if self.ref is None:
                return []
            return [{"ref": f"refs/tags/{self.tag}", "object": {"type": "commit", "sha": self.ref}}]
        if path == "releases/latest":
            return {"tag_name": self.latest}
        for name in guard.WORKFLOWS:
            if path == f"actions/workflows/{name}/runs?head_sha={self.sha}&branch={self.tag}&per_page=1":
                return {"total_count": int(name in self.runs)}
        self.fail(path)

    def test_duplicate_checks(self):
        guard.ensure_release(dispatch=True)
        guard.ensure_release(dispatch=True)
        self.assertEqual(self.sent, ["release.yml", "docker.yml"])

    def test_do_not_rerun_existing_jobs(self):
        self.runs.add("docker.yml")
        guard.ensure_release(dispatch=True)
        self.assertEqual(self.sent, ["release.yml"])

    def test_already_published(self):
        self.latest = self.tag
        guard.ensure_release(dispatch=True)
        self.assertEqual(self.sent, ["docker.yml"])

    def test_late_push(self):
        with patch.object(guard.time, "sleep", lambda _: self.runs.update(guard.WORKFLOWS)):
            guard.ensure_release(dispatch=True)
        self.assertEqual(self.sent, [])

    def test_changed_ref(self):
        with patch.object(guard.time, "sleep", lambda _: setattr(self, "ref", "b" * 40)):
            with self.assertRaises(RuntimeError):
                guard.ensure_release(dispatch=True)
        self.assertEqual(self.sent, [])

    def test_ignored_versions_and_dry_run(self):
        guard.ensure_release()
        guard.ensure_release(dispatch=True, expected_tag="v1.0.0")
        self.ref = None
        guard.ensure_release(dispatch=True)
        self.ref = self.sha
        self.latest = "v3.12.10"
        guard.ensure_release(dispatch=True)
        self.latest = "v3.12.2"
        self.when -= dt.timedelta(days=3)
        guard.ensure_release(dispatch=True)
        self.assertEqual(self.sent, [])

    def test_tag_creation_is_explicit_and_never_moves_tags(self):
        self.ref = "b" * 40
        with self.assertRaises(ValueError):
            guard.ensure_release(create_tag=self.tag)
        self.ref = None
        with self.assertRaises(ValueError):
            guard.ensure_release(create_tag="v3.13.0")
        guard.ensure_release(create_tag=self.tag)
        self.assertEqual(self.sent, ["release.yml", "docker.yml"])
