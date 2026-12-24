import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web/signup"))

from gm_commands import GROUPS

GAME = ROOT / "content/GameServer"
SIGNUP_GM_LEVEL = 10
STATUS_COMMANDS = {"game_status", "ping_game"}
BROKEN = {"&pet", "&relive"}


def allowed():
    engine = re.findall(r"^lvl_(\w+)=(\d+)", (GAME / "cmd.cfg").read_text("latin-1"), re.M)
    script = re.findall(
        r"""^cmd\.list\[['"](\w+)['"]\]\s*=\s*\{\s*gm\s*=\s*(\d+)""",
        (GAME / "addons/chathandler.lua").read_text("latin-1"),
        re.M,
    )
    commands = {("$$ " if name in STATUS_COMMANDS else "&") + name: int(level) for name, level in engine}
    commands.update({"/" + name: int(level) for name, level in script})
    return {name for name, level in commands.items() if level <= SIGNUP_GM_LEVEL}


class GmCommandsTest(unittest.TestCase):
    def test_page_lists_the_commands_that_a_signup_gm_can_use(self):
        listed = [syntax.split(" <")[0] for _, _, commands in GROUPS for syntax, _ in commands]
        self.assertEqual(len(listed), len(set(listed)))
        self.assertEqual(set(listed), allowed() - BROKEN)


if __name__ == "__main__":
    unittest.main()
