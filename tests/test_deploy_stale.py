"""Tests unitaires de deploy_stale.py — aucun appel réseau (api mockée)."""
import base64
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import deploy_stale as ds

REPO = "owner/repo"
B64 = base64.b64encode(b"fake-yaml").decode()


def fake_api(responses):
    """Faux ds.api séquentiel : consomme les réponses dans l'ordre (method, url_fragment, status, body)."""
    queue = list(responses)
    def _api(method, url, pat, body=None):
        for i, (m, frag, status, payload) in enumerate(queue):
            if m == method and frag in url:
                queue.pop(i)
                return status, payload
        return 404, {}
    return _api


class TestDeployToRepo(unittest.TestCase):
    def test_deja_present_sans_force(self):
        api = fake_api([("GET", "contents/", 200, {"sha": "abc"})])
        with patch.object(ds, "api", api):
            status, info = ds.deploy_to_repo(REPO, "pat", B64, force=False)
        self.assertEqual(status, "exists")

    def test_deploy_direct_sur_main(self):
        api = fake_api([
            ("GET", "contents/", 404, {}),
            ("PUT", "contents/", 201, {}),
        ])
        with patch.object(ds, "api", api):
            status, _ = ds.deploy_to_repo(REPO, "pat", B64, force=False)
        self.assertEqual(status, "deployed")

    def test_main_protege_cree_branche_et_pr(self):
        api = fake_api([
            ("GET", "contents/", 404, {}),
            ("PUT", "contents/", 403, {}),                 # main protégé
            ("GET", "git/ref/heads/main", 200, {"object": {"sha": "m"}}),
            ("POST", "git/refs", 201, {}),
            ("PUT", "contents/", 201, {}),                 # 2e PUT (branche) — fake naïf, ok
            ("POST", "pulls", 201, {"html_url": "http://x/pr/1"}),
        ])
        with patch.object(ds, "api", api):
            status, info = ds.deploy_to_repo(REPO, "pat", B64, force=False)
        self.assertEqual(status, "pr")
        self.assertEqual(info, "http://x/pr/1")

    def test_erreur_si_main_injoignable(self):
        api = fake_api([
            ("GET", "contents/", 404, {}),
            ("PUT", "contents/", 403, {}),
            ("GET", "git/ref/heads/main", 500, {}),
        ])
        with patch.object(ds, "api", api):
            status, info = ds.deploy_to_repo(REPO, "pat", B64, force=False)
        self.assertEqual(status, "error")
        self.assertIn("HTTP 500", info)


class TestGetPat(unittest.TestCase):
    def test_lecture_pat(self):
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as f:
            f.write('GITHUB_PAT=\'ghp_test\'\n')
            path = f.name
        try:
            with patch.object(ds, "ENV_PAT", path):
                self.assertEqual(ds.get_pat(), "ghp_test")
        finally:
            os.unlink(path)

    def test_pat_absent(self):
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as f:
            f.write("AUTRE=1\n")
            path = f.name
        try:
            with patch.object(ds, "ENV_PAT", path):
                with self.assertRaises(SystemExit):
                    ds.get_pat()
        finally:
            os.unlink(path)


class TestSendTelegram(unittest.TestCase):
    def test_env_absent_renvoie_false_sans_crash(self):
        with patch.object(ds, "ENV_TG", "/chemin/inexistant.env"):
            self.assertFalse(ds.send_telegram("test"))


class TestStaleTemplate(unittest.TestCase):
    """Le template stale.yml doit rester épinglé en SHA et documenté."""

    def setUp(self):
        self.content = Path(ds.STALE_YML).read_text(encoding="utf-8")

    def test_action_epinglee_en_sha40(self):
        m = re.search(r"uses:\s*actions/stale@([0-9a-f]{40})", self.content)
        self.assertIsNotNone(m, "actions/stale doit être épinglé en SHA-40")

    def test_parametres_cles_presents(self):
        for key in ("days-before-stale: 60", "days-before-close: 14",
                    "days-before-pr-stale: 90", "days-before-pr-close: 30",
                    "stale-issue-label: 'stale'", "exempt-issue-labels: 'pinned,security'",
                    "workflow_dispatch", "cron: '30 3 * * *'"):
            self.assertIn(key, self.content, f"paramètre manquant: {key}")

    def test_deux_exemplaires_identiques(self):
        # le template racine et la copie déployée dans .github/workflows doivent matcher
        wf = Path(ds.HERE) / ".github" / "workflows" / "stale.yml"
        self.assertEqual(wf.read_text(encoding="utf-8"), self.content)


if __name__ == "__main__":
    unittest.main()
