from collections import defaultdict
from pathlib import Path
from typing import List

import logging
import pyarrow as pa
import pyarrow.parquet as pq
import pandas as pd
from pydantic.alias_generators import to_camel
from harmonization.activities.common.hudlo.hudlo_row import HudloRow
from harmonization.activities.common.models import (
    Datatype,
    HarmonizationStepType,
    HudloSchema,
    PartitionsUdloMetadata,
    PartitionsHudloMetadata,
    UdloHudloMapping,
)
from harmonization.activities.common.services.s3_service import S3Service
from harmonization.config import app_config
from harmonization.activities.pdf_normalization.duck_db.path_resolver import (
    PathResolver,
)
from harmonization.activities.pdf_normalization.duck_db.state_table import StateTable
from cloudpathlib import S3Path

logger = logging.getLogger(__name__)


class HudloRepository:
    @staticmethod
    def upload_hudlo_parquet(
        parquet_file_path: Path,
        tenant_id: str,
        workflow_id: str,
        run_id: str,
        partition_id: str,
        harmonization_step_type: HarmonizationStepType,
    ) -> str:
        """
        Stage harmonization metadata as parquet files.

        Args:
            hudlo_rows: List of HUDLO rows to write
            hudlo_schema: Schema definition for the HUDLO table
            tenant_id: Tenant ID
            workflow_id: Workflow ID
            run_id: Run ID
            partition_id: Partition ID
            parquet_file_name: Name of the parquet file to store
            output_directory: Output directory for the parquet file
            step: Harmonization step being processed

        Returns:
            S3 path URI of the uploaded parquet file
        """
        logger.info("Starting parquet harmonization metadata staging")

        try:
            parquet_file_name = to_camel(harmonization_step_type.value) + ".parquet"
            s3_path_uri = PathResolver.processing_result_s3_uri(
                tenant_id, workflow_id, run_id, partition_id, parquet_file_name
            )

            logger.info(f"Staging parquet file to {s3_path_uri}")

            s3_path = S3Path(s3_path_uri, client=S3Service.get_s3_client())
            if s3_path.exists():
                logger.info(
                    f"Parquet file already exists at {s3_path} and was not uploaded"
                )
                return s3_path_uri

            S3Service.upload_file(
                parquet_file_path,
                s3_path_uri,
            )
            logger.info(f"Parquet file uploaded successfully to {s3_path}")

            return s3_path_uri

        except Exception as e:
            logger.error(
                f"Error staging parquet harmonization metadata: {e}", exc_info=True
            )
            raise RuntimeError(
                f"Failed to stage parquet harmonization metadata: {str(e)}"
            ) from e

    @staticmethod
    def read_by_partition_id(
        partition_id: str, tenant_id: str, workflow_id: str, run_id: str
    ) -> List[PartitionsUdloMetadata]:
        """
        Read partitions UDLO metadata by partition ID.

        For S3 storage, downloads the entire table directory first, then reads locally.
        For local storage, reads directly from local files.

        Args:
            partition_id: The partition ID to filter by
            storage_resolver: Storage resolver for building file paths

        Returns:
            List of PartitionsUdloMetadata objects

        Raises:
            Exception: If read operation fails
        """
        try:
            logger.info(
                f"Reading partitions UDLO metadata for partition {partition_id}"
            )

            # Get the table directory path
            dir = HudloRepository._get_folder_path(
                tenant_id, workflow_id, run_id, StateTable.PARTITIONS_UDLO
            )

            dir = f"{dir}/partitionId={partition_id}/"

            df = pd.read_parquet(
                dir,
                storage_options={
                    "key": app_config.aws.access_key_id,
                    "secret": app_config.aws.secret_access_key,
                    "token": app_config.aws.session_token,
                },
            )

            # Convert to PartitionsUdloMetadata objects
            partitions_udlo_list = [
                PartitionsUdloMetadata(
                    mime_type=row.mimeType,
                    partition_id=partition_id,
                    udlo_id=row.udloId,
                    file_name=row.fileName,
                    file_extension=row.fileExtension,
                    source_url=row.sourceUrl,
                )
                for row in df.itertuples(index=False)
            ]

            logger.info(
                f"Retrieved {len(partitions_udlo_list)} partitions UDLO records for partition {partition_id}"
            )
            return partitions_udlo_list

        except Exception as e:
            # Handle the case where no files match the pattern (non-existent partition)
            if "No files found that match the pattern" in str(e):
                logger.debug(f"No partition files found for partition {partition_id}")
                return []

            logger.error(f"Error reading partitions UDLO metadata: {e}", exc_info=True)
            raise

    @staticmethod
    def get_hudlo_metadata(
        hudlo_parquet_file_uri: str,
        download_dir_path: Path,
    ) -> UdloHudloMapping:
        """
        Read HUDLO records from parquet file by upstream step type.

        Returns:
            Dict mapping udlo_id to list of PartitionsHudloMetadata objects
        """
        dir = S3Path(hudlo_parquet_file_uri).as_uri()

        df = pd.read_parquet(
            dir,
            storage_options={
                "key": app_config.aws.access_key_id,
                "secret": app_config.aws.secret_access_key,
                "token": app_config.aws.session_token,
            },
        )

        # Convert to mapping of udlo_id -> List[PartitionsHudloMetadata]
        partitions_hudlo_mapping: UdloHudloMapping = defaultdict(list)
        total_count = 0
        for row in df.itertuples(index=False):
            resolved_file_path = S3Path(
                row.resolved_file_path
                if hasattr(row, "resolved_file_path")
                else row.ResolvedFilePath__c
            )
            hudlo_metadata = PartitionsHudloMetadata(
                mime_type=row.mime_type
                if hasattr(row, "mime_type")
                else row.ContentType__c,
                udlo_id=row.origin_id if hasattr(row, "origin_id") else row.OriginId__c,
                resolved_file_path=resolved_file_path,
                local_file_path=download_dir_path / "HUDLO" / resolved_file_path.name,
            )
            partitions_hudlo_mapping[
                row.origin_id if hasattr(row, "origin_id") else row.OriginId__c
            ].append(hudlo_metadata)
            total_count += 1

        logger.info(
            f"Retrieved {total_count} HUDLO records "
            f"for {len(partitions_hudlo_mapping)} unique udlo_ids from hudlo parquet {dir}"
        )
        return dict(partitions_hudlo_mapping)

    @staticmethod
    def _get_folder_path(
        tenant_id: str, workflow_id: str, run_id: str, table: StateTable
    ) -> str:
        PATH_PREFIX = "STATE/"  # Path prefix with trailing slash

        # Construct base path: STATE/{tenant_id}/{workflow_id}/{run_id}/
        base_path = (
            f"s3://{app_config.harmonization_internal_bucket}"
            + "/"
            + PATH_PREFIX
            + HudloRepository._remove_slashes(tenant_id)
            + "/"
            + HudloRepository._remove_slashes(workflow_id)
            + "/"
            + HudloRepository._remove_slashes(run_id)
        )

        # Use hard-coded directory name for harmonizationMetaData
        if table == StateTable.HARMONIZATION_METADATA:
            table_path = "harmonizationMetaData"
        else:
            table_path = table.table_name

        return f"{base_path}/{table_path}"

    @staticmethod
    def _remove_slashes(input_str: str) -> str:
        return input_str.replace("/", "-")

    @staticmethod
    def generate_hudlo_parquet_file(
        hudlo_rows: List[HudloRow],
        hudlo_schema: HudloSchema,
        output_path: Path,
    ) -> None:
        # Convert HUDLO rows to metadata stream (dictionaries)
        metadata_stream = [row.get_hudlo_row() for row in hudlo_rows]

        # Convert metadata stream to list for counting and processing
        metadata_list = list(metadata_stream)

        if not metadata_list:
            logger.warning("No metadata records to process")
            raise ValueError("No metadata records to process")

        # Use pandas DataFrame for efficient bulk insertion
        df = pd.DataFrame(metadata_list)

        # Reorder DataFrame columns to match schema order and handle missing columns
        ordered_columns = []
        for field in hudlo_schema.fields:
            if field.name in df.columns:
                ordered_columns.append(field.name)
            else:
                # Add missing columns with None values
                df[field.name] = None
                ordered_columns.append(field.name)

        # Reorder DataFrame to match schema field order
        df = df[ordered_columns]

        # Build pyarrow schema
        arrow_fields = [
            pa.field(
                f.name,
                HudloRepository._hudlo_to_pyarrow_type(f.datatype),
                nullable=not f.is_required,
            )
            for f in hudlo_schema.fields
        ]
        arrow_schema = pa.schema(arrow_fields)

        df = HudloRepository._enforce_types(df, hudlo_schema)

        # Convert DataFrame -> Arrow Table with schema
        table = pa.Table.from_pandas(df, schema=arrow_schema, preserve_index=False)

        # Write parquet
        pq.write_table(table, output_path)

    @staticmethod
    # --- mapping function ---
    def _hudlo_to_pyarrow_type(datatype: Datatype) -> pa.DataType:
        mapping = {
            Datatype.TEXT: pa.string(),
            Datatype.NUMBER: pa.float64(),  # or pa.int64() if you want strictly ints
            Datatype.BOOLEAN: pa.bool_(),
            Datatype.DATE: pa.date32(),  # stores days since epoch
            Datatype.DATETIME: pa.timestamp("ms", tz="UTC"),
            Datatype.TIME: pa.time64("ns"),
        }
        return mapping[datatype]

    @staticmethod
    def _enforce_types(df: pd.DataFrame, hudlo_schema: HudloSchema) -> pd.DataFrame:
        for f in hudlo_schema.fields:
            if f.datatype == Datatype.NUMBER:
                df[f.name] = pd.to_numeric(
                    df[f.name], errors="coerce"
                )  # converts str → float, NaN if bad
            elif f.datatype == Datatype.BOOLEAN:
                df[f.name] = df[f.name].astype(bool)
            elif f.datatype == Datatype.DATE:
                df[f.name] = pd.to_datetime(df[f.name], errors="coerce").dt.date
            elif f.datatype == Datatype.DATETIME:
                df[f.name] = pd.to_datetime(df[f.name], errors="coerce").dt.floor("ms")
            elif f.datatype == Datatype.TIME:
                df[f.name] = pd.to_datetime(df[f.name], errors="coerce").dt.time
            else:  # TEXT
                df[f.name] = df[f.name].astype(str)
        return df
