from pathlib import Path

from group_support_bot.app.load_group import GroupFile

DEMO_FILE = Path(__file__).parents[2] / "deploy/local/demo-group.json"


def test_demo_group_file_is_valid_and_has_both_kinds_of_members() -> None:
    demo = GroupFile.model_validate_json(DEMO_FILE.read_text(encoding="utf-8"))

    assert {member.gets_reply for member in demo.group.members} == {True, False}
