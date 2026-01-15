#!/usr/bin/env python3
"""
Simple Properties File Loader

Just loads application.properties files with basic caching.
"""

import logging
import os
from pathlib import Path
from typing import Dict, List, Optional

from src.config import app_config

# Simple module-level cache
_properties_cache: Dict[str, str] = {}
_cache_initialized = False

logger = logging.getLogger(__name__)


def get_config_dir() -> Path:
    """Get the config directory from environment or default"""
    config_dir_str = os.getenv("EK_CONFIG_DIR")
    if config_dir_str:
        return Path(config_dir_str)

    # Default to config directory relative to current working directory
    return Path.cwd() / "src/harmonization/activities/pdf_normalization/config"


def get_environment() -> str:
    return app_config.falcon.environment


def get_properties_files() -> List[Path]:
    """Get properties files in priority order (base first, then env-specific)"""
    config_dir = get_config_dir()
    files = []

    # Base file
    base_file = config_dir / "application.properties"
    if base_file.exists():
        files.append(base_file)

    # Environment-specific files - only load IFF the relevant env is active
    environment = get_environment()
    env_file = config_dir / f"application-{environment}.properties"
    if env_file.exists():
        files.append(env_file)
        logger.info(
            f"Found environment-specific ({environment}) properties file: {env_file}"
        )
    logger.info(f"Loaded properties from {str(files)} properties files: {files}")
    return files


def load_properties_file(file_path: Path) -> Dict[str, str]:
    """Load a single properties file"""
    properties = {}
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    properties[key.strip()] = value.strip()
    except Exception:
        pass  # Ignore errors
    logger.info(f"Loaded properties from {file_path}: {properties}")
    return properties


def load_all_properties() -> Dict[str, str]:
    """Load all properties with caching"""
    global _properties_cache, _cache_initialized

    if _cache_initialized:
        return _properties_cache.copy()

    all_props = {}
    for props_file in get_properties_files():
        file_props = load_properties_file(props_file)
        all_props.update(file_props)  # Later files override earlier ones

    _properties_cache = all_props
    _cache_initialized = True
    logger.debug(f"Loaded all properties: {all_props}")
    return all_props.copy()


def clear_cache() -> None:
    """Clear the properties cache"""
    global _properties_cache, _cache_initialized
    _properties_cache.clear()
    _cache_initialized = False


def get_property(key: str, default: Optional[str] = None) -> Optional[str]:
    """Get a single property value"""
    props = load_all_properties()
    logger.debug(f"Getting property {key} with value {props.get(key, default)}")
    return props.get(key, default)
