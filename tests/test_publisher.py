"""Tests for the publisher module."""

from __future__ import annotations

import pytest
import shutil
from pathlib import Path

from knowledgedrawer.publisher import Publisher


@pytest.fixture
def fake_vault(tmp_path):
    """Create a temporary directory simulating an Obsidian vault."""
    vault = tmp_path / "my_vault"
    vault.mkdir()
    return vault


@pytest.fixture
def fake_html_dir(tmp_path):
    """Create a fake topic HTML directory with an index.html."""
    topic_dir = tmp_path / "transformer_架构"
    topic_dir.mkdir()
    (topic_dir / "index.html").write_text("<html><body>Index</body></html>", encoding="utf-8")
    (topic_dir / "principles.html").write_text("<html><body>Principles</body></html>", encoding="utf-8")
    return topic_dir


class TestPublisher:
    def test_raises_on_missing_vault(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            Publisher(str(tmp_path / "nonexistent_vault"))

    def test_publish_creates_knowledge_base_dir(self, fake_vault, fake_html_dir):
        pub = Publisher(fake_vault)
        pub.publish(fake_html_dir)

        assert (fake_vault / "技术知识库").exists()

    def test_publish_copies_html_files(self, fake_vault, fake_html_dir):
        pub = Publisher(fake_vault)
        pub.publish(fake_html_dir)

        topic_name = fake_html_dir.name
        dest = fake_vault / "技术知识库" / topic_name
        assert (dest / "index.html").exists()
        assert (dest / "principles.html").exists()

    def test_publish_creates_md_note(self, fake_vault, fake_html_dir):
        pub = Publisher(fake_vault)
        note_path = pub.publish(fake_html_dir)

        assert note_path.exists()
        assert note_path.suffix == ".md"
        content = note_path.read_text(encoding="utf-8")
        assert "index.html" in content
        assert "![[" in content

    def test_publish_raises_on_existing_without_overwrite(self, fake_vault, fake_html_dir):
        pub = Publisher(fake_vault)
        pub.publish(fake_html_dir)

        with pytest.raises(FileExistsError):
            pub.publish(fake_html_dir, overwrite=False)

    def test_publish_overwrites_when_flag_set(self, fake_vault, fake_html_dir):
        pub = Publisher(fake_vault)
        pub.publish(fake_html_dir)

        # Modify the HTML and re-publish
        (fake_html_dir / "index.html").write_text("<html><body>Updated</body></html>", encoding="utf-8")
        pub.publish(fake_html_dir, overwrite=True)

        topic_name = fake_html_dir.name
        dest = fake_vault / "技术知识库" / topic_name / "index.html"
        assert "Updated" in dest.read_text(encoding="utf-8")

    def test_publish_returns_note_path(self, fake_vault, fake_html_dir):
        pub = Publisher(fake_vault)
        note = pub.publish(fake_html_dir)

        assert isinstance(note, Path)
        assert note.parent == fake_vault
