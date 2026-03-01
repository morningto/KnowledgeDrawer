"""Publisher: copy generated HTML to an Obsidian vault and create a .md note."""

from __future__ import annotations

import shutil
from pathlib import Path


class Publisher:
    def __init__(self, vault_path: str | Path) -> None:
        self.vault = Path(vault_path).expanduser().resolve()
        if not self.vault.exists():
            raise FileNotFoundError(f"Obsidian vault not found: {self.vault}")

    def publish(
        self,
        html_dir: str | Path,
        overwrite: bool = False,
    ) -> Path:
        """
        Copy the HTML directory into the vault and create a linking .md note.

        html_dir: path to the topic folder (e.g. /tmp/kd_output/transformer/)
        Returns the path of the created .md note.
        """
        src = Path(html_dir).resolve()
        if not src.exists():
            raise FileNotFoundError(f"HTML directory not found: {src}")

        topic_name = src.name  # slug used as folder name
        kb_root = self.vault / "技术知识库"
        kb_root.mkdir(exist_ok=True)

        dest = kb_root / topic_name

        if dest.exists():
            if not overwrite:
                raise FileExistsError(
                    f"Destination already exists: {dest}\n"
                    "Use --overwrite to replace it."
                )
            shutil.rmtree(dest)

        shutil.copytree(src, dest)

        # Create / overwrite the .md note in vault root
        note_path = self.vault / f"{topic_name}.md"
        rel_html = f"技术知识库/{topic_name}/index.html"
        note_content = (
            f"## {topic_name}\n\n"
            f"![[{rel_html}]]\n\n"
            f"[在浏览器中打开]({rel_html})\n"
        )
        note_path.write_text(note_content, encoding="utf-8")

        return note_path
