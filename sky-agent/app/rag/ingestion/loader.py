"""Load Chinese policy Markdown with stable source identifiers."""

from pathlib import Path

from app.rag.schemas import KnowledgeDocument


def load_markdown_documents(directory: Path) -> list[KnowledgeDocument]:
    documents: list[KnowledgeDocument] = []
    for path in sorted(directory.glob("*.md")):
        # 稳定的文件顺序便于重复导入；原文完整保留，交给后续步骤切分。
        content = path.read_text(encoding="utf-8")
        # 优先用一级标题；没有标题时从文件名生成。
        title = next(
            (
                line.removeprefix("# ").strip()
                for line in content.splitlines()
                if line.startswith("# ")
            ),
            path.stem.replace("-", " ").title(),
        )
        # 文件名生成文档 ID 和分类，source 保留可追溯的来源路径。
        documents.append(
            KnowledgeDocument(
                document_id=path.stem,
                title=title,
                category=path.stem.removesuffix("-policy").replace("-", "_"),
                source=str(path),
                content=content,
            )
        )
    return documents
