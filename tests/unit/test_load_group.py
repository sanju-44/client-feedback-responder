from pathlib import Path

import pytest

from group_support_bot.app.load_group import GroupFile, with_plain_phone_numbers
from group_support_bot.app.load_known_issues import KnownIssueFile
from group_support_bot.shared.contracts import ChannelName, GroupMember
from tests.unit.fakes import GROUP

GROUP_FILES = Path(__file__).parents[2] / "deploy/local"


@pytest.mark.parametrize("name", ["demo-group.json", "whatsapp-group.example.json"])
def test_group_file_is_valid(name: str) -> None:
    GroupFile.model_validate_json((GROUP_FILES / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("written", "stored"),
    [("+91 98765-43210", "919876543210"), ("919876543210", "919876543210"), ("IN.42", "IN.42")],
)
def test_phone_number_is_stored_as_whatsapp_reports_it(written: str, stored: str) -> None:
    member = GroupMember(member_id=written, name="Asha", gets_reply=True)
    group = GROUP.model_copy(update={"channel": ChannelName.WHATSAPP, "members": (member,)})

    assert with_plain_phone_numbers(group).members[0].member_id == stored


def test_demo_known_issues_belong_to_the_demo_group_and_have_unique_ids() -> None:
    demo = GroupFile.model_validate_json(
        (GROUP_FILES / "demo-group.json").read_text(encoding="utf-8")
    )
    issue_file = KnownIssueFile.model_validate_json(
        (GROUP_FILES / "demo-known-issues.json").read_text(encoding="utf-8")
    )

    assert issue_file.tenant_id == demo.group.tenant_id
    ids = [known_issue.known_issue_id for known_issue in issue_file.known_issues]
    assert len(ids) == len(set(ids))
