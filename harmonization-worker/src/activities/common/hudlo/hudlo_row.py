import logging
from typing import Any, Dict, Optional
import datetime
from harmonization.activities.common.hudlo.column_config import (
    BaseColumns,
    BaseColumnsValues,
)
from harmonization.activities.common.models import (
    HudloSchema,
)

logger = logging.getLogger(__name__)


class HudloRow:
    """
    HUDLO row with version-aware column names and dynamic step-specific columns.
    Supports both legacy (Salesforce-style) and V2 (simplified) column naming.

    Base columns (5): origin_id, relative_file_path, resolved_file_path, last_modified,
                      harmonization_error

    Column population behavior:
    - LEGACY mode: Populates ALL columns (normalization + scoring) for backward compatibility
      Total: 13 columns (5 base + 7 normalization + 1 scoring)
    - V2 mode: Populates only columns for the specific step_type
      - PYTHON_NORMALIZATION: 12 columns (5 base + 7 step-specific)
      - HARMONIZATION_SCORING: 6 columns (5 base + 1 score)
    """

    def __init__(
        self, schema: HudloSchema, base_columns_values: BaseColumnsValues
    ) -> None:
        self._hudlo_values: Dict[str, Any] = {field.name: "" for field in schema.fields}
        self._populate_base_columns(base_columns_values)

    def _populate_base_columns(
        self,
        base_columns_values: BaseColumnsValues,
    ) -> None:
        """Populate base columns (5 columns common to all steps, version-aware)"""
        base_column_names = BaseColumns.get()

        self.add_value(base_column_names.origin_id, base_columns_values.origin_id)
        utc_now = datetime.datetime.now(datetime.timezone.utc)
        self.add_value(base_column_names.last_modified, utc_now)
        self.add_value(
            base_column_names.resolved_file_path, base_columns_values.resolved_file_path
        )
        self.add_value(
            base_column_names.relative_file_path, base_columns_values.relative_file_path
        )
        self.add_value(
            base_column_names.harmonization_error,
            base_columns_values.harmonization_error,
        )
        self.add_value(
            base_column_names.write_to_target_table,
            base_columns_values.write_to_target_table,
        )

    def add_value(self, key: str, value: Optional[Any]) -> None:
        if key not in self._hudlo_values:
            logger.warning(f"Unexpected HUDLO column '{key}' for value {value}")
            return
        self._hudlo_values[key] = value

    def get_hudlo_row(self) -> dict[str, Any]:
        return self._hudlo_values
