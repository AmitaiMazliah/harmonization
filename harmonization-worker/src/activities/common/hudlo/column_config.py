"""
Column configuration for HUDLO parquet exports.
Supports multiple schema versions for migration.
"""
from typing import List
from dataclasses import dataclass


@dataclass(frozen=True)
class BaseColumnNames:
    """Base column names (common to all steps)"""

    origin_id: str
    relative_file_path: str
    resolved_file_path: str
    last_modified: str
    harmonization_error: str
    file_name: str = ""  # V2 only - optional field
    origin_file_name: str = ""  # V2 only - optional field
    origin_file_extension: str = ""  # V2 only - optional field
    error_message: str = ""  # V2 only - optional field
    write_to_target_table: str = ""  # V2 only - optional field

    def to_list(self) -> List[str]:
        """Get all base columns as ordered list"""
        columns = [
            self.origin_id,
            self.relative_file_path,
            self.resolved_file_path,
            self.last_modified,
            self.harmonization_error,
        ]
        # Add V2-only fields if present
        if self.file_name:
            columns.append(self.file_name)
        if self.origin_file_name:
            columns.append(self.origin_file_name)
        if self.origin_file_extension:
            columns.append(self.origin_file_extension)
        if self.error_message:
            columns.append(self.error_message)
        return columns


@dataclass(frozen=True)
class NormalizationColumnNames:
    """Normalization column names (PYTHON_NORMALIZATION step)"""

    output_dccid: str
    output_mime_type: str
    title: str
    author: str
    metadata: str
    size: str
    is_success: str

    def to_list(self) -> List[str]:
        """Get all normalization columns as ordered list"""
        return [
            self.output_dccid,
            self.output_mime_type,
            self.title,
            self.author,
            self.metadata,
            self.size,
            self.is_success,
        ]


@dataclass(frozen=True)
class ScoringColumnNames:
    """Scoring column names (HARMONIZATION_SCORING step)"""

    score: str

    def to_list(self) -> List[str]:
        """Get all scoring columns as ordered list"""
        return [self.score]


@dataclass(frozen=True)
class BaseColumnsValues:
    """Base column values (common to all steps)"""

    origin_id: str
    relative_file_path: str
    resolved_file_path: str
    harmonization_error: str
    write_to_target_table: bool


class BaseColumns:
    names = BaseColumnNames(
        file_name="file_name",
        origin_id="origin_id",
        relative_file_path="relative_file_path",
        resolved_file_path="resolved_file_path",
        last_modified="last_modified",
        harmonization_error="harmonization_error",
        origin_file_name="origin_file_name",
        origin_file_extension="origin_file_extension",
        error_message="error_message",
        write_to_target_table="write_to_target_table",
    )

    @classmethod
    def get(cls) -> BaseColumnNames:
        """Get base columns names"""
        return cls.names


class NormalizationColumns:
    """Normalization columns names"""

    names = NormalizationColumnNames(
        output_dccid="dccid",
        output_mime_type="mime_type",
        title="title",
        author="author",
        metadata="metadata",
        size="filesize",
        is_success="is_success",
    )

    @classmethod
    def get(cls) -> NormalizationColumnNames:
        """Get normalization columns names"""
        return cls.names


class ScoringColumns:
    names = ScoringColumnNames(score="score")

    @classmethod
    def get(cls) -> ScoringColumnNames:
        """Get scoring columns names"""
        return cls.names
