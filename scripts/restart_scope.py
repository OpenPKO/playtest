"""Decide which services a deploy restarts.

Reads the paths that changed since the last deploy on stdin, one per line, and prints one line:

- `none`: nothing to restart.
- `alone SERVICE...`: only these services changed, and each has the label `org.openpko.restart: alone` in
  compose.yaml. They restart on their own, and players stay connected.
- `all`: a game service changed. The whole stack restarts after a notice to players.

A service changed when its compose config hash differs from the hash of its container (or it has no container), or
when a changed path lies in one of its bind mounts or in its build context.

Run it from the folder of compose.yaml, with the same environment as `docker compose up`.
"""

import json
import os
import subprocess
import sys


def changed_services(config, expected_hashes, running_hashes, changed_paths, root):
    changed = set()
    for name, service in config["services"].items():
        if expected_hashes.get(name) != running_hashes.get(name):
            changed.add(name)
            continue
        sources = [v["source"] for v in service.get("volumes", []) if v.get("type") == "bind"]
        if "build" in service:
            sources.append(service["build"]["context"])
        for source in sources:
            prefix = os.path.relpath(source, root).replace(os.sep, "/")
            if any(path == prefix or path.startswith(prefix + "/") for path in changed_paths):
                changed.add(name)
                break
    return changed


def restart_scope(config, expected_hashes, running_hashes, changed_paths, root):
    changed = changed_services(config, expected_hashes, running_hashes, changed_paths, root)
    if not changed:
        return "none"
    if all(config["services"][name].get("labels", {}).get("org.openpko.restart") == "alone" for name in changed):
        return "alone " + " ".join(sorted(changed))
    return "all"


def parse_hashes(text):
    return dict(line.split(" ", 1) for line in text.splitlines() if line.strip())


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def main():
    changed_paths = [line for line in sys.stdin.read().splitlines() if line]
    config = json.loads(run("docker", "compose", "config", "--format", "json"))
    expected = parse_hashes(run("docker", "compose", "config", "--hash", "*"))
    containers = run("docker", "compose", "ps", "--all", "--quiet").split()
    running = {}
    if containers:
        running = parse_hashes(run(
            "docker", "inspect", "--format",
            '{{index .Config.Labels "com.docker.compose.service"}} '
            '{{index .Config.Labels "com.docker.compose.config-hash"}}',
            *containers))
    print(restart_scope(config, expected, running, changed_paths, os.getcwd()))


if __name__ == "__main__":
    main()
