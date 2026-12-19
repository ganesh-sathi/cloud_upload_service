import datetime

import google.auth
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError
from google.auth import impersonated_credentials
from google.auth.transport import requests
from google.cloud import storage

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


def generate_enterprise_signed_url(
    blob_name: str,
    expiration_minutes: int = 15,
    force_download: bool = False,
) -> str:
    if not blob_name.strip():
        raise ValueError("blob_name must not be empty")
    if expiration_minutes <= 0:
        raise ValueError("expiration_minutes must be greater than zero")

    try:
        source_credentials, _ = google.auth.default(scopes=SCOPES)
        credentials = impersonated_credentials.Credentials(
            source_credentials=source_credentials,
            target_principal=SERVICE_ACCOUNT_EMAIL,
            target_scopes=SCOPES,
            lifetime=3600,
        )
        credentials.refresh(requests.Request())

        storage_client = storage.Client(credentials=credentials)
        blob = storage_client.bucket(BUCKET_NAME).blob(blob_name)

        filename = blob_name.split("/")[-1]
        disposition = f'attachment; filename="{filename}"' if force_download else "inline"

        return blob.generate_signed_url(
            version="v4",
            expiration=datetime.timedelta(minutes=expiration_minutes),
            method="GET",
            response_disposition=disposition,
            service_account_email=SERVICE_ACCOUNT_EMAIL,
            access_token=credentials.token,
        )
    except (GoogleAuthError, GoogleAPIError) as error:
        raise RuntimeError(
            f"Unable to generate a signed URL for blob {blob_name!r}: {error}"
        ) from error

if __name__ == "__main__":
    # Make sure 'uploads/sample.pdf' matches the exact path you uploaded earlier
    strpath = "case1folder/21-22TheLifeDivine.pdf"
    url = generate_enterprise_signed_url(strpath, expiration_minutes=15)
    print(f"Signed URL:\n{url}")
