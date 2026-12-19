from pathlib import Path

from google.cloud import storage
from google.api_core.exceptions import GoogleAPIError

import google.auth
from google.auth.exceptions import GoogleAuthError
from google.auth import impersonated_credentials
from google.auth.transport import requests

# BUCKET_NAME = "customer_service_documents"
# SERVICE_ACCOUNT_EMAIL = "cloudservice@cloudserviceprojectfileupload.iam.gserviceaccount.com"
# SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]


import os


def load_local_env(path: str = ".env") -> None:
    env_path = os.path.join(os.path.dirname(__file__), path)
    if not os.path.isfile(env_path):
        return

    with open(env_path, encoding="utf-8") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_local_env()

SCOPES = [
    scope.strip()
    for scope in os.getenv(
        "SCOPES",
        "https://www.googleapis.com/auth/cloud-platform",
    ).split(",")
    if scope.strip()
]
SERVICE_ACCOUNT_EMAIL = os.getenv(
    "SERVICE_ACCOUNT_EMAIL",
    "cloudservice@cloudserviceprojectfileupload.iam.gserviceaccount.com",
)
BUCKET_NAME = os.getenv("BUCKET_NAME", "customer_service_documents")



def get_impersonated_client() -> tuple[storage.Client, impersonated_credentials.Credentials]:
    """Creates a GCS client acting strictly as the target service account (no JSON key needed)."""
    try:
        source_credentials, _ = google.auth.default(scopes=SCOPES)
        target_credentials = impersonated_credentials.Credentials(
            source_credentials=source_credentials,
            target_principal=SERVICE_ACCOUNT_EMAIL,
            target_scopes=SCOPES,
            lifetime=3600,
        )
        target_credentials.refresh(requests.Request())

        client = storage.Client(
            credentials=target_credentials,
            project="cloudserviceprojectfileupload",
        )
        return client, target_credentials
    except GoogleAuthError as error:
        raise GoogleAuthError(
            f"Unable to create an impersonated Cloud Storage client: {error}"
        ) from error


def upload_document(
    source_file_path: str,
    destination_blob_name: str,
    content_type: str = "application/pdf",
) -> bool:
    """Uploads a document using the service account's permissions."""
    try:
        client, _ = get_impersonated_client()
        blob = client.bucket(BUCKET_NAME).blob(destination_blob_name)
        blob.upload_from_filename(source_file_path, content_type=content_type)
        return True
    except (GoogleAPIError, GoogleAuthError, FileNotFoundError) as e:
        print(f"Upload failed: {e}")
        return False

if __name__ == "__main__":
    local_file = (
        Path(__file__).resolve().parent
        / "cloud_upload_service"
        / "source_file"
        / "21-22TheLifeDivine.pdf"
    )

    print(f"Uploading file: {local_file}")

    # Destination path inside your bucket (creates virtual folders automatically)
    cloud_path = "case1folder/21-22TheLifeDivine.pdf"

    gs_uri = upload_document(
        source_file_path=str(local_file),
        destination_blob_name=cloud_path,
    )
    if gs_uri is False:
        print(f"Failed to upload file: {gs_uri}")
    else:
        print(f"Uploaded successfully to: {gs_uri}")
