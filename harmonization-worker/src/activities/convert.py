"""Convert activities for file processing."""

from temporalio import activity


@activity.defn
async def convert_file(file_path: str) -> str:
    """Convert a file.

    Args:
        file_path: Path to the file to convert.

    Returns:
        Result message.
    """
    activity.logger.info(f"Converting file: {file_path}")

    # TODO: Implement actual conversion logic
    
    activity.logger.info(f"Completed converting file: {file_path}")
    return f"Converted: {file_path}"
