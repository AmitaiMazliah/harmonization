from uuid import uuid4
from harmonization.activities.common.models import S3UdloFile
import mmh3

from harmonization.config import app_config


def hash_content_id(input_file: S3UdloFile, tenant_id: str) -> str:
    content_id = f"{app_config.falcon.instance}:{app_config.falcon.functional_domain}:{tenant_id}:{input_file.file_name}"
    new_uuid = uuid4()
    uuid_string = str(new_uuid)
    return f"{_murmur3_128_hex(content_id)}_{uuid_string}"


def _murmur3_128_hex(content_id: str) -> str:
    h = mmh3.hash128(content_id, seed=0, x64arch=True, signed=False)
    return f"{h:032x}"
