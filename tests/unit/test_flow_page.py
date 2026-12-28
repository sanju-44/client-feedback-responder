"""docs/how-it-works.html shows the flow of a message. These tests fail when it stops being true."""

import ast
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from group_support_bot.app.load_known_issues import KnownIssueFile
from group_support_bot.domain.lookup_rules import NO_MATCH
from group_support_bot.modules.intake import api as intake
from group_support_bot.pipeline.message_flow import FlowResult, process_next_message
from group_support_bot.shared.contracts import ChannelName, Group
from group_support_bot.shared.settings import get_settings
from support_tools.settings import ToolServerSettings
from tests.unit.fakes import PNG_IMAGE, FakeModel, FakeSource, FakeStore, incoming_message

ROOT = Path(__file__).parents[2]
PAGE = (ROOT / "docs/how-it-works.html").read_text(encoding="utf-8")
# Everything that decides what happens to a message, and what runs where. A new file is found too.
DESCRIBED_FILES = (
    "src/group_support_bot/app/routes/*.py",
    "src/group_support_bot/app/worker.py",
    "src/group_support_bot/pipeline/*.py",
    "src/group_support_bot/modules/*/*.py",
    "src/group_support_bot/domain/*.py",
    "src/group_support_bot/adapters/**/*.py",
    "src/group_support_bot/shared/contracts.py",
    "src/group_support_bot/shared/settings.py",
    "src/support_tools/**/*.py",
    "deploy/local/demo-*.json",
    "deploy/local/docker-compose*.yml",
    "deploy/local/tools-role.sql",
)
_WITH_DOCSTRING = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
_BYTES_PER_MB = 1024 * 1024


def json_block(block_id: str) -> Any:
    """The JSON in one of the page's data blocks."""
    block = re.search(
        rf'<script type="application/json" id="{block_id}">(.*?)</script>', PAGE, re.DOTALL
    )
    assert block, f"the page has no block {block_id!r}"
    return json.loads(block[1])


def fingerprint(file: Path) -> str:
    """Changes with what a file does. In Python, comments, docstrings and layout do not count."""
    content = file.read_text(encoding="utf-8")
    if file.suffix == ".py":
        tree = ast.parse(content)
        for node in ast.walk(tree):
            if isinstance(node, _WITH_DOCSTRING) and ast.get_docstring(node) is not None:
                node.body = node.body[1:]
        content = ast.dump(tree)
    return hashlib.sha256(content.encode()).hexdigest()[:12]


def test_page_was_compared_with_the_current_code() -> None:
    current = {
        file.relative_to(ROOT).as_posix(): fingerprint(file)
        for pattern in DESCRIBED_FILES
        for file in sorted(ROOT.glob(pattern))
        if file.name != "__init__.py"
    }
    compared = json_block("compared")

    changed = sorted(name for name in current if compared.get(name) != current[name])
    removed = sorted(compared.keys() - current.keys())

    lines = [f'  "{name}": "{current[name]}",' for name in changed]
    assert not changed and not removed, "\n".join(
        [
            "The code has changed since docs/how-it-works.html was last compared with it.",
            "1. Read each change below, and update the page's steps, texts and examples to match.",
            "2. Only then put these lines into its block `compared`:",
            *lines,
            *(f"  remove {name}" for name in removed),
        ]
    )


def test_page_shows_the_default_of_every_setting_it_names() -> None:
    default_by_name = {
        f"{prefix}{name}".upper(): field.default
        for prefix, fields in (
            ("SUPPORT_", type(get_settings()).model_fields),
            ("TOOLS_", ToolServerSettings.model_fields),
        )
        for name, field in fields.items()
    }
    shown = re.findall(r'data-setting="(\w+)">([^<]*)<', PAGE)
    assert shown

    for name, text in shown:
        default = default_by_name[name]
        if name.endswith("_BYTES"):
            assert text == f"{default / _BYTES_PER_MB:g} MB", name
        else:
            assert text == (default if isinstance(default, str) else f"{default:,}"), name


async def test_page_examples_end_as_the_flow_ends_them() -> None:
    """The model's choices are given by the page. Everything else is the real flow."""
    demo_group = json.loads((ROOT / "deploy/local/demo-group.json").read_text(encoding="utf-8"))
    demo_issues = (ROOT / "deploy/local/demo-known-issues.json").read_text(encoding="utf-8")
    known_issues = KnownIssueFile.model_validate_json(demo_issues).known_issues
    number_by_id = {issue.known_issue_id: str(n) for n, issue in enumerate(known_issues, start=1)}
    group = Group.model_validate(demo_group["group"])
    store = FakeStore(group)
    settings = get_settings()

    for example in json_block("examples"):
        saved = await intake.accept_message(
            ChannelName.SIMULATOR,
            group.channel_group_id,
            incoming_message(
                example["text"],
                sender_id=example["sender_id"],
                channel_message_id=example["id"],
                reply_to_message_id=example["answers"] and f"msg_{example['answers']}",
                image=PNG_IMAGE if example["has_photo"] else None,
            ),
            store,
            settings.message_max_characters,
            settings.image_max_bytes,
        )
        model = FakeModel(
            example["label"],
            number_by_id.get(example["match"], NO_MATCH),
            description=example.get("photo_shows", ""),
        )
        result = await process_next_message(store, model, FakeSource(known_issues), settings)
        outcome = store.outcomes[saved.message_id]

        assert result is FlowResult.FINISHED
        assert saved.sender_name == example["sender_name"]
        assert outcome.label == example["label"], example["id"]
        assert outcome.needs_person == example["needs_person"], example["id"]
        assert outcome.reply_text == example["reply"], example["id"]
        assert f'id="{example["end"]}"' in PAGE, example["id"]
