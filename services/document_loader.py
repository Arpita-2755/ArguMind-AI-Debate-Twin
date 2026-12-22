from pathlib import Path

from schemas.evidence import SourceDocument, SourceType


SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf"}


class DocumentLoader:

    @staticmethod
    def _read_pdf(path: Path) -> str:

        from pypdf import PdfReader

        reader = PdfReader(str(path))

        return "\n\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

    @classmethod
    def load_file(
        cls,
        path: Path,
        root: Path | None = None,
    ) -> SourceDocument | None:

        suffix = path.suffix.lower()

        if suffix not in SUPPORTED_EXTENSIONS:
            return None

        if suffix == ".pdf":
            text = cls._read_pdf(path)
        else:
            text = path.read_text(encoding="utf-8", errors="replace")

        if not text.strip():
            return None

        source = (
            path.relative_to(root).as_posix()
            if root is not None
            else path.name
        )

        return SourceDocument(
            source=source,
            title=path.stem.replace("_", " ").replace("-", " "),
            source_type=SourceType.FILE,
            text=text,
        )

    @classmethod
    def load_folder(cls, folder: Path) -> list[SourceDocument]:

        folder = Path(folder)

        if not folder.exists():
            return []

        documents = []

        for path in sorted(folder.rglob("*")):

            if not path.is_file():
                continue

            document = cls.load_file(path, root=folder)

            if document is not None:
                documents.append(document)

        return documents
