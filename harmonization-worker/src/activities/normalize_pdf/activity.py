"""Normalize PDF activity implementation."""

import logging
import shutil
from pathlib import Path

from temporalio import activity

from activities.common.models import FileEntry, Manifest
from activities.normalize_pdf.models import (
    NormalizePdfInput,
    NormalizePdfOutput,
)

logger = logging.getLogger(__name__)


def _normalize_pdf_impl(manifest_path: str) -> str:
    """Core implementation for normalizing PDF files.

    Args:
        manifest_path: Path to the manifest file on the shared volume.

    Returns:
        Path to the updated manifest file.
    """
    logger.info(f"Starting normalize PDF with manifest: {manifest_path}")

    # Read the manifest file
    manifest_file = Path(manifest_path)
    if not manifest_file.exists():
        raise FileNotFoundError(f"Manifest file not found: {manifest_path}")

    manifest = Manifest.model_validate_json(manifest_file.read_text())
    logger.info(f"Loaded manifest for conversion {manifest.conversion_id} with {len(manifest.files)} files")

    # Separate PDF and non-PDF files
    updated_files: list[FileEntry] = []

    for file_entry in manifest.files:
        source_path = Path(file_entry.path)

        # Check if it's a PDF file
        if file_entry.content_type == "application/pdf" or file_entry.filename.lower().endswith(".pdf"):
            # Convert PDF to MD (simulated - just copy with new extension)
            md_filename = Path(file_entry.filename).stem + ".md"
            md_path = source_path.parent / md_filename

            # Simulate conversion by copying file with .md extension
            if source_path.exists():
                shutil.copy2(source_path, md_path)
                logger.info(f"Converted {file_entry.filename} -> {md_filename}")

                # Add converted MD file to manifest
                updated_files.append(
                    FileEntry(
                        filename=md_filename,
                        path=str(md_path),
                        content_type="text/markdown",
                        size=md_path.stat().st_size,
                    )
                )
            else:
                logger.warning(f"PDF file not found, skipping: {source_path}")
        else:
            # Non-PDF file - keep as is
            logger.info(f"Keeping non-PDF file: {file_entry.filename}")
            updated_files.append(file_entry)

    # Create updated manifest
    updated_manifest = Manifest(
        conversion_id=manifest.conversion_id,
        created_at=manifest.created_at,
        files=updated_files,
    )

    # Save updated manifest (overwrite the original)
    manifest_file.write_text(updated_manifest.model_dump_json(by_alias=True, indent=2))

    logger.info(f"Updated manifest with {len(updated_files)} files (converted PDFs to MD)")

    return str(manifest_file)


@activity.defn
async def normalize_pdf(input: NormalizePdfInput) -> NormalizePdfOutput:
    """Normalize PDF files from the manifest.

    This activity reads the manifest file, converts all PDF files to markdown
    (simulated), and updates the manifest with the converted files.

    Args:
        input: The activity input containing the manifest path.

    Returns:
        NormalizePdfOutput with path to the updated manifest file.
    """
    result_path = _normalize_pdf_impl(input.manifest_path)
    return NormalizePdfOutput(manifest_path=result_path)


if __name__ == "__main__":
    import sys

    from logger import setup_logging

    setup_logging()

    if len(sys.argv) < 2:
        print("Usage: python -m activities.normalize_pdf.activity <manifest_path>")
        print("Example: python -m activities.normalize_pdf.activity .shared-data/abc123/manifest.json")
        sys.exit(1)

    manifest_path = sys.argv[1]
    result = _normalize_pdf_impl(manifest_path)
    print(f"\n✅ Done! Updated manifest at: {result}")
