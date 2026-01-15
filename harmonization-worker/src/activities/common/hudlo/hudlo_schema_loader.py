import logging

from harmonization.activities.common.hudlo.column_config import (
    BaseColumns,
)
from harmonization.activities.common.models import (
    Datatype,
    HudloSchema,
    HudloSchemaField,
)


logger = logging.getLogger(__name__)


def _create_field(
    name: str, display_name: str, datatype: Datatype, is_required: bool = False
) -> HudloSchemaField:
    """Helper to create a HudloSchemaField with common defaults."""
    return HudloSchemaField(
        name=name,
        display_name=display_name,
        datatype=datatype,
        is_required=is_required,
        is_primary_key=False,  # Always False in our schema
    )


def get_base_hudlo_schema() -> HudloSchema:
    """Get base column fields (common to all steps) for specific version."""
    base_cols = BaseColumns.get()
    fields = [
        _create_field(
            base_cols.origin_id, "Origin ID", Datatype.TEXT, is_required=True
        ),
        _create_field(
            base_cols.relative_file_path,
            "File Path",
            Datatype.TEXT,
            is_required=True,
        ),
        _create_field(
            base_cols.resolved_file_path,
            "Resolved File Path",
            Datatype.TEXT,
            is_required=True,
        ),
        _create_field(
            base_cols.last_modified,
            "Last Modified",
            Datatype.DATETIME,
            is_required=True,
        ),
        _create_field(base_cols.harmonization_error, "Error", Datatype.TEXT),
        _create_field(
            base_cols.write_to_target_table,
            "Write to Target Table",
            Datatype.BOOLEAN,
            is_required=True,
        ),
    ]

    fields.append(_create_field(base_cols.file_name, "File Name", Datatype.TEXT))
    fields.append(
        _create_field(base_cols.origin_file_name, "Origin File Name", Datatype.TEXT)
    )
    fields.append(
        _create_field(
            base_cols.origin_file_extension, "Origin File Extension", Datatype.TEXT
        )
    )
    fields.append(
        _create_field(base_cols.error_message, "Error Message", Datatype.TEXT)
    )

    return HudloSchema(
        fields=fields,
    )
