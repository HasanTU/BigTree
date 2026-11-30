locals {
  s3_bucket_name = "dubaimai-data-dev-mybuckett"
  s3_bucket_arn  = "arn:aws:s3:::dubaimai-data-dev-mybuckett"

  pandas_layer_arn = "arn:aws:lambda:${var.aws_region}:336392948345:layer:AWSSDKPandas-Python312:12"
}

# GeoPandas contains compiled extensions. Python 3.12 Lambda runs on AL2023,
# so build Linux/x86_64 wheels for its glibc 2.34-compatible platform.
resource "terraform_data" "build_geopandas_layer" {
  input = filesha256("${path.module}/geopandas-layer-requirements.txt")

  provisioner "local-exec" {
    working_dir = path.module
    command     = "uv pip install --target build/geopandas_layer/python --python-version 3.12 --python-platform x86_64-manylinux_2_34 --only-binary=:all: --no-deps --exact --requirements geopandas-layer-requirements.txt"
  }
}

data "archive_file" "geopandas_layer_zip" {
  type        = "zip"
  source_dir  = "${path.module}/build/geopandas_layer"
  output_path = "${path.module}/dist/geopandas_layer.zip"

  depends_on = [terraform_data.build_geopandas_layer]
}

resource "aws_lambda_layer_version" "geopandas_dependencies" {
  layer_name               = "${var.project_name}-geopandas-${var.environment}"
  filename                 = data.archive_file.geopandas_layer_zip.output_path
  source_code_hash         = data.archive_file.geopandas_layer_zip.output_base64sha256
  compatible_runtimes      = ["python3.12"]
  compatible_architectures = ["x86_64"]
}

provider "aws" {
  region = var.aws_region

  skip_metadata_api_check     = true
  
  skip_credentials_validation = false
  skip_requesting_account_id  = false

  default_tags {
    tags = {
      Project   = "Dubaimai"
      Course    = "CS341"
      ManagedBy = "Terraform"
    }
  }
}

# Unique suffix for S3 bucket globally unique namespace
resource "random_id" "bucket_suffix" {
  byte_length = 4
}

# -----------------------------------------------------------------------------
# 1. S3 Data Lake Storage
# -----------------------------------------------------------------------------

/*
# S3 Folder Prefixes matching team specification
resource "aws_s3_object" "folder_raw_weather" {
  bucket = local.s3_bucket_name
  key    = "raw/weather/"
}

resource "aws_s3_object" "folder_spatial" {
  bucket = local.s3_bucket_name
  key    = "spatial/"
}

resource "aws_s3_object" "folder_curated" {
  bucket = local.s3_bucket_name
  key    = "curated/"
}

resource "aws_s3_object" "folder_not_pass" {
  bucket = local.s3_bucket_name
  key    = "not_pass/"
}

resource "aws_s3_object" "folder_reports" {
  bucket = local.s3_bucket_name
  key    = "reports/"
}

# Seed 50 district coordinates and green space data into S3
resource "aws_s3_object" "seed_coordinates" {
  bucket = local.s3_bucket_name
  key    = "spatial/district_coordinates.csv"
  source = "${path.module}/../data/district_coordinates.csv"
  etag   = filemd5("${path.module}/../data/district_coordinates.csv")
}

resource "aws_s3_object" "seed_green_space" {
  bucket = local.s3_bucket_name
  key    = "data/green_space.csv"
  source = "${path.module}/../data/green_space.csv"
  etag   = filemd5("${path.module}/../data/green_space.csv")
}
*/

# -----------------------------------------------------------------------------
# 2. Packaging Lambda Artifact
# -----------------------------------------------------------------------------
data "archive_file" "lambda_zip" {
  type        = "zip"
  source_dir  = "${path.module}/../src"
  output_path = "${path.module}/dist/pipeline_bundle.zip"
}

# -----------------------------------------------------------------------------
# 3. Use AWS Learner Lab Pre-created Role (LabRole)
# -----------------------------------------------------------------------------
data "aws_iam_role" "lab_role" {
  name = "LabRole"
}

# -----------------------------------------------------------------------------
# 4. AWS Lambda Pipeline Functions
# -----------------------------------------------------------------------------

# Step 1: Ingestion Lambda (Person 1)
resource "aws_lambda_function" "weather_ingestion" {
  function_name    = "${var.project_name}-weather-ingestion-${var.environment}"
  role             = data.aws_iam_role.lab_role.arn
  handler          = "bigtree.ingestion.handler.lambda_handler"
  runtime          = "python3.12"
  memory_size      = 256
  timeout          = 180
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256

  layers = [local.pandas_layer_arn]

  environment {
    variables = {
      S3_BUCKET_NAME     = local.s3_bucket_name
      S3_COORDINATES_KEY = "spatial/district_coordinates.csv"
      START_DATE         = var.default_start_date
      END_DATE           = var.default_end_date
      S3_PREFIX          = "raw/weather"
    }
  }
}

# Step 2: Transformation & Quality Validation Lambda (Person 3)
resource "aws_lambda_function" "data_transformation" {
  function_name    = "${var.project_name}-data-transformation-${var.environment}"
  role             = data.aws_iam_role.lab_role.arn
  handler          = "bigtree.entrypoints.lambda_transform.lambda_handler"
  runtime          = "python3.12"
  memory_size      = 512
  timeout          = 120
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256

  # The GeoPandas layer already packages Pandas and NumPy. Do not attach the
  # managed Pandas layer here, as Lambda counts the unzipped size of all layers.
  layers = [aws_lambda_layer_version.geopandas_dependencies.arn]

  environment {
    variables = {
      S3_BUCKET_NAME = local.s3_bucket_name
    }
  }
}

# Step 3: Statistical Research Analysis Lambda (Person 4)
resource "aws_lambda_function" "research_analysis" {
  function_name    = "${var.project_name}-research-analysis-${var.environment}"
  role             = data.aws_iam_role.lab_role.arn
  handler          = "bigtree.entrypoints.lambda_analyze.lambda_handler"
  runtime          = "python3.12"
  memory_size      = 512
  timeout          = 120
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256

  layers = [local.pandas_layer_arn]

  environment {
    variables = {
      S3_BUCKET_NAME = local.s3_bucket_name
    }
  }
}
