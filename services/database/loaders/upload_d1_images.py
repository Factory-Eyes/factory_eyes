"""Upload ElSewedy's D1 cable images (YOLO dataset) into the object store. Safe to re-run.

Keeps D1's own folder layout under raw-images/elsewedy/d1/, so the dataset still works as-is:
  raw-images/elsewedy/d1/images/{train,val,test}/<name>.jpg
  raw-images/elsewedy/d1/labels/{train,val,test}/<name>.txt
  raw-images/elsewedy/d1/data.yaml, annotations_index.csv, README.txt
Files already in the bucket with the same size are skipped.

Settings come from .env: S3_ENDPOINT, S3_ACCESS_KEY, S3_SECRET_KEY, D1_DIR.
Usage:  python3 loaders/upload_d1_images.py            (add --dry-run to only list)
"""
import argparse
import os
import pathlib
import sys

import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

BUCKET = "raw-images"
PREFIX = "elsewedy/d1/"
CONTENT_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".txt": "text/plain",
                 ".csv": "text/csv", ".yaml": "text/yaml"}


def s3_client():
    missing = [k for k in ("S3_ENDPOINT", "S3_ACCESS_KEY", "S3_SECRET_KEY") if not os.environ.get(k)]
    if missing:
        sys.exit(f"Missing in .env: {', '.join(missing)}")
    return boto3.client("s3", endpoint_url=os.environ["S3_ENDPOINT"],
                        aws_access_key_id=os.environ["S3_ACCESS_KEY"],
                        aws_secret_access_key=os.environ["S3_SECRET_KEY"], region_name="us-east-1")


def remote_size(s3, key):
    try:
        return s3.head_object(Bucket=BUCKET, Key=key)["ContentLength"]
    except ClientError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--d1", default=os.environ.get("D1_DIR"), help="the D1_Cable_Images folder")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if not a.d1:
        sys.exit("Set D1_DIR in .env or pass --d1")
    d1 = pathlib.Path(a.d1).expanduser()
    files = sorted(p for p in d1.rglob("*") if p.is_file() and p.suffix.lower() in CONTENT_TYPES)
    if not files:
        sys.exit(f"No D1 files found in {d1}")
    if a.dry_run:
        for p in files[:10]:
            print(f"s3://{BUCKET}/{PREFIX}{p.relative_to(d1).as_posix()}")
        print(f"... {len(files)} files would be uploaded")
        return
    s3 = s3_client()
    try:
        s3.head_bucket(Bucket=BUCKET)
    except ClientError:
        s3.create_bucket(Bucket=BUCKET)
        print(f"created bucket {BUCKET}")
    new = skipped = 0
    for p in files:
        key = PREFIX + p.relative_to(d1).as_posix()
        if remote_size(s3, key) == p.stat().st_size:
            skipped += 1
            continue
        s3.upload_file(str(p), BUCKET, key, ExtraArgs={"ContentType": CONTENT_TYPES[p.suffix.lower()]})
        new += 1
    print(f"{len(files)} files: {new} uploaded, {skipped} already there")
    for split in ("train", "val", "test"):
        n = s3.list_objects_v2(Bucket=BUCKET, Prefix=f"{PREFIX}images/{split}/").get("KeyCount", 0)
        print(f"  images/{split}: {n} in bucket")


if __name__ == "__main__":
    main()
