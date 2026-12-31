"""Deliver validated H3 clips without exposing storage credentials."""
import base64
import json
import os
from urllib.parse import urlsplit

BUDGET = 8_000_000
TTL = 900


def publish(path, bucket):
    import boto3
    from botocore.config import Config
    endpoint = os.getenv("H3_S3_ENDPOINT") or None
    if endpoint and urlsplit(endpoint).scheme != "https":
        raise ValueError("HTTPS required")
    client = boto3.client("s3", endpoint_url=endpoint,
                          region_name=os.environ["H3_S3_REGION"],
                          aws_access_key_id=os.environ["H3_S3_ACCESS_KEY_ID"],
                          aws_secret_access_key=os.environ["H3_S3_SECRET_ACCESS_KEY"],
                          aws_session_token=os.getenv("H3_S3_SESSION_TOKEN"),
                          config=Config(signature_version="s3v4"))
    key = "h3/" + path.name
    client.upload_file(str(path), bucket, key, ExtraArgs={"ContentType": "video/mp4"})
    return client.generate_presigned_url("get_object", Params={"Bucket":bucket,"Key":key},
                                         ExpiresIn=TTL)


def deliver(result, root, upload=publish, budget=BUDGET):
    bucket = os.getenv("H3_S3_BUCKET")
    for clip in result["videos"]:
        clip.update(delivery="volume", mime_type="video/mp4")
    for clip in result["videos"]:
        path = root / clip["filename"]
        encoded_size = 4 * ((clip["size_bytes"] + 2) // 3)
        if encoded_size + len(json.dumps(result)) + 4096 <= budget:
            clip.update(delivery="base64", data=base64.b64encode(path.read_bytes()).decode("ascii"))
        elif bucket:
            try:
                url = upload(path, bucket)
                clip.update(delivery="signed_url", url=url, expires_in=TTL)
            except Exception:
                clip["delivery_warning"] = "Upload or signing failed. Retrieve the saved volume file."
        else:
            clip["delivery_warning"] = "Inline budget exceeded. Configure H3_S3_BUCKET for links."
    return result
