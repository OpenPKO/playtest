import unittest

from restart_scope import restart_scope

ROOT = "/srv/tales"

CONFIG = {
    "services": {
        "group": {
            "volumes": [
                {"type": "volume", "source": "group-log"},
                {"type": "bind", "source": ROOT + "/templates/group"},
                {"type": "bind", "source": ROOT + "/content/GroupServer/ChaNameFilter.txt"},
            ],
        },
        "game00": {
            "volumes": [
                {"type": "bind", "source": ROOT + "/templates/game00"},
                {"type": "bind", "source": ROOT + "/content/GameServer/resource"},
            ],
        },
        "signup": {
            "labels": {"org.openpko.restart": "alone"},
            "build": {"context": ROOT + "/web/signup", "dockerfile": "Dockerfile"},
        },
        "caddy": {
            "labels": {"org.openpko.restart": "alone"},
            "volumes": [{"type": "bind", "source": ROOT + "/web/caddy"}],
        },
    },
}

HASHES = {"group": "g", "game00": "a", "signup": "s", "caddy": "c"}


def scope(paths, expected=None, running=None):
    return restart_scope(CONFIG, expected or HASHES, running or HASHES, paths, ROOT)


class RestartScopeTest(unittest.TestCase):
    def test_paths_no_service_uses_restart_nothing(self):
        self.assertEqual(scope(["README.md", "scripts/deploy.sh", "openpko-version", "client/texture/sea.bmp"]), "none")

    def test_same_commit_restarts_nothing(self):
        self.assertEqual(scope([]), "none")

    def test_signup_code_restarts_only_signup(self):
        self.assertEqual(scope(["web/signup/signup.py"]), "alone signup")

    def test_caddyfile_restarts_only_caddy(self):
        self.assertEqual(scope(["web/caddy/Caddyfile"]), "alone caddy")

    def test_signup_config_change_restarts_only_signup(self):
        self.assertEqual(scope(["compose.yaml"], expected={**HASHES, "signup": "s2"}), "alone signup")

    def test_compose_change_that_changes_no_service_restarts_nothing(self):
        self.assertEqual(scope(["compose.yaml"]), "none")

    def test_game_config_change_restarts_all(self):
        self.assertEqual(scope(["compose.yaml"], expected={**HASHES, "game00": "a2", "signup": "s2"}), "all")

    def test_content_restarts_all(self):
        self.assertEqual(scope(["content/GameServer/resource/x.txt"]), "all")

    def test_bind_mounted_file_restarts_all(self):
        self.assertEqual(scope(["content/GroupServer/ChaNameFilter.txt"]), "all")

    def test_path_that_only_starts_like_a_mount_restarts_nothing(self):
        self.assertEqual(scope(["templates/game00-old/x", "web/signup2/x"]), "none")

    def test_signup_and_game_restarts_all(self):
        self.assertEqual(scope(["web/signup/signup.py", "templates/game00/GameServer00.cfg.template"]), "all")

    def test_missing_container_counts_as_changed(self):
        running = {name: h for name, h in HASHES.items() if name != "caddy"}
        self.assertEqual(scope([], running=running), "alone caddy")
        running = {name: h for name, h in HASHES.items() if name != "game00"}
        self.assertEqual(scope([], running=running), "all")


if __name__ == "__main__":
    unittest.main()
