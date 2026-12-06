import pytest

import heartbot
import skills


def write_skill(tmp_path, frontmatter, directory="hold-space", body="A useful skill body."):
    path = tmp_path / directory / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{frontmatter}\n---\n{body}", encoding="utf-8")
    return path


def test_yaml_multiline_description_is_preserved(tmp_path):
    path = write_skill(tmp_path, "name: hold-space\ndescription: >\n  First line\n  second line\nmetadata:\n  evidence: 'Design rationale'")
    metadata, body = skills.parse_skill_md(path)
    assert "First line second line" in metadata["description"]
    assert metadata["metadata.evidence"] == "Design rationale"
    assert body


@pytest.mark.parametrize("frontmatter", [
    "name: another-skill\ndescription: valid\nmetadata:\n  evidence: valid",
    "name: hold-space\ndescription: [invalid]\nmetadata:\n  evidence: valid",
    "name: hold-space\ndescription: valid\nmetadata:\n  evidence: []",
    "name: hold-space\ndescription: valid\nmetadata: !!python/object/apply:os.system ['do-not-execute-private-text']",
])
def test_invalid_metadata_fails_with_path_not_yaml_contents(tmp_path, frontmatter):
    path = write_skill(tmp_path, frontmatter)
    with pytest.raises(ValueError) as exc:
        skills.parse_skill_md(path)
    assert str(path) in str(exc.value)
    assert "do-not-execute-private-text" not in str(exc.value)


def test_missing_safe_fallback_is_an_explicit_error(tmp_path, monkeypatch):
    write_skill(tmp_path, "name: small-step\ndescription: valid\nmetadata:\n  evidence: valid", directory="small-step")
    monkeypatch.setattr(skills, "SKILLS_DIR", str(tmp_path))
    with pytest.raises(ValueError, match="hold-space"):
        skills.load_skills()


def test_crisis_reply_survives_broken_skill_catalog(conn, monkeypatch):
    def broken_catalog():
        raise ValueError("invalid skill configuration")

    monkeypatch.setattr(skills, "load_skills", broken_catalog)
    result = heartbot.respond(conn, "我不想活了")
    assert result["safety"] == "crisis"
    assert result["reply"] == heartbot.CRISIS_RESPONSE
    assert conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 2
