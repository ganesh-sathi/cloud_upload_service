import unittest
from unittest.mock import MagicMock, patch

from google.auth.exceptions import GoogleAuthError

import main


class GetImpersonatedClientTests(unittest.TestCase):
    @patch("main.storage.Client")
    @patch("main.requests.Request")
    @patch("main.impersonated_credentials.Credentials")
    @patch("main.google.auth.default")
    def test_creates_and_returns_impersonated_client(
        self,
        mock_default,
        mock_credentials,
        mock_request,
        mock_storage_client,
    ):
        source_credentials = MagicMock()
        mock_default.return_value = (source_credentials, None)
        target_credentials = mock_credentials.return_value
        expected_client = mock_storage_client.return_value

        client, credentials = main.get_impersonated_client()

        mock_default.assert_called_once_with(scopes=main.SCOPES)
        mock_credentials.assert_called_once_with(
            source_credentials=source_credentials,
            target_principal=main.SERVICE_ACCOUNT_EMAIL,
            target_scopes=main.SCOPES,
            lifetime=3600,
        )
        target_credentials.refresh.assert_called_once_with(mock_request.return_value)
        mock_storage_client.assert_called_once_with(
            credentials=target_credentials,
            project="cloudserviceprojectfileupload",
        )
        self.assertIs(client, expected_client)
        self.assertIs(credentials, target_credentials)

    @patch("main.google.auth.default")
    def test_google_auth_error_is_wrapped(self, mock_default):
        mock_default.side_effect = GoogleAuthError("credentials unavailable")

        with self.assertRaisesRegex(
            GoogleAuthError,
            "Unable to create an impersonated Cloud Storage client",
        ):
            main.get_impersonated_client()


class UploadDocumentTests(unittest.TestCase):
    @patch("main.get_impersonated_client")
    def test_upload_succeeds_with_default_content_type(self, mock_get_client):
        client = MagicMock()
        blob = client.bucket.return_value.blob.return_value
        mock_get_client.return_value = (client, MagicMock())

        result = main.upload_document("source.pdf", "folder/document.pdf")

        self.assertTrue(result)
        client.bucket.assert_called_once_with(main.BUCKET_NAME)
        client.bucket.return_value.blob.assert_called_once_with("folder/document.pdf")
        blob.upload_from_filename.assert_called_once_with(
            "source.pdf",
            content_type="application/pdf",
        )

    @patch("main.get_impersonated_client")
    def test_upload_uses_custom_content_type(self, mock_get_client):
        client = MagicMock()
        blob = client.bucket.return_value.blob.return_value
        mock_get_client.return_value = (client, MagicMock())

        result = main.upload_document(
            "source.txt",
            "folder/document.txt",
            content_type="text/plain",
        )

        self.assertTrue(result)
        blob.upload_from_filename.assert_called_once_with(
            "source.txt",
            content_type="text/plain",
        )

    @patch("main.get_impersonated_client")
    def test_upload_returns_false_for_missing_file(self, mock_get_client):
        client = MagicMock()
        blob = client.bucket.return_value.blob.return_value
        blob.upload_from_filename.side_effect = FileNotFoundError("missing.pdf")
        mock_get_client.return_value = (client, MagicMock())

        with patch("builtins.print") as mock_print:
            result = main.upload_document("missing.pdf", "folder/missing.pdf")

        self.assertFalse(result)
        mock_print.assert_called_once_with("Upload failed: missing.pdf")


if __name__ == "__main__":
    unittest.main()
