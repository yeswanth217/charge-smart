"""
load_to_s3.py  (LOAD -> BRONZE layer)
-------------------------------------
Uploads every raw file unchanged to the S3 bucket:

  data/raw/smard/price/1735513200000.json  ->  s3://<bucket>/bronze/smard/price/1735513200000.json
  data/raw/weather/berlin.json             ->  s3://<bucket>/bronze/weather/berlin.json
  data/reference/german_public_holidays... ->  s3://<bucket>/bronze/reference/...

Bronze = raw data exactly as the source delivered it. We never edit these
files, so we can always rebuild silver and gold from them.

If USE_S3=false in .env, the step only copies the reference CSV into the
local raw folder, so the rest of the pipeline can run without AWS.
"""
import shutil

import config


def all_files():
    """Yield (local_path, key_inside_bronze) for every file to upload."""
    for path in sorted(config.RAW_DIR.rglob("*.json")):
        yield path, path.relative_to(config.RAW_DIR).as_posix()
    for path in sorted(config.REFERENCE_DIR.glob("*.csv")):
        yield path, f"reference/{path.name}"


def copy_reference_locally():
    target = config.RAW_DIR / "reference"
    target.mkdir(parents=True, exist_ok=True)
    for path in config.REFERENCE_DIR.glob("*.csv"):
        shutil.copy(path, target / path.name)


def main():
    if not config.USE_S3:
        copy_reference_locally()
        print("USE_S3=false -> skipped S3 upload, using local folder as bronze")
        return

    import boto3  # imported here so local mode works without boto3

    if not config.S3_BUCKET:
        raise SystemExit("S3_BUCKET is empty. Set it in your .env file.")

    s3 = boto3.client(
        "s3",
        region_name=config.AWS_REGION,
        aws_access_key_id=config.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=config.AWS_SECRET_ACCESS_KEY,
    )

    count = 0
    for local_path, key in all_files():
        s3.upload_file(str(local_path), config.S3_BUCKET, f"{config.S3_PREFIX}/{key}")
        count += 1
    print(f"Uploaded {count} files to s3://{config.S3_BUCKET}/{config.S3_PREFIX}/")


if __name__ == "__main__":
    main()
