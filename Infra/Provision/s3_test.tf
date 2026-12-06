
locals {
  s3_test_upload_file  = abspath("${var.s3_test_path}/upload/sample.txt")
  s3_test_download_dir = abspath("${var.s3_test_path}/download")

  s3_test_key = "terraform-validation/sample.txt"
}

# Upload -> download -> delete verification.
# Requires AWS CLI to be installed and authenticated locally.
resource "terraform_data" "s3_upload_download_test" {
  input = {
    bucket    = aws_s3_bucket.attachments.bucket
    file_hash = filesha256(local.s3_test_upload_file)
    key       = local.s3_test_key
  }

  provisioner "local-exec" {
    command = <<-EOT
      set -euo pipefail

      BUCKET="${aws_s3_bucket.attachments.bucket}"
      KEY="${local.s3_test_key}"
      REGION="${var.aws_region}"

      mkdir -p "${local.s3_test_download_dir}"

      # Ensure the test object is removed even if download fails.
      trap 'aws s3 rm "s3://'$BUCKET'/'$KEY'" --region "$REGION" || true' EXIT

      echo "Uploading sample file..."
      aws s3 cp \
        "${local.s3_test_upload_file}" \
        "s3://$BUCKET/$KEY" \
        --region "$REGION"

      echo "Downloading sample file..."
      aws s3 cp \
        "s3://$BUCKET/$KEY" \
        "${local.s3_test_download_dir}/sample.txt" \
        --region "$REGION"

      echo "Verifying downloaded file..."
      cmp "${local.s3_test_upload_file}" \
          "${local.s3_test_download_dir}/sample.txt"

      echo "Upload and download successful."

      echo "Deleting test object from S3..."
      aws s3 rm "s3://$BUCKET/$KEY" --region "$REGION"

      echo "S3 test completed successfully."
    EOT
  }

  depends_on = [
    aws_s3_bucket_policy.attachments,
    aws_s3_bucket_server_side_encryption_configuration.attachments
  ]
}