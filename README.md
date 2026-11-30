# BigTree (ดูไบไม้ — Dubaimai)
### CS341 Big Data Engineering Project: Urban Green Space & Ambient Temperature Analysis

[![Python 3.13](https://img.shields.io/badge/Python-3.13-blue.svg)](https://www.python.org/)
[![Package Manager: uv](https://img.shields.io/badge/Managed%20by-uv-purple.svg)](https://github.com/astral-sh/uv)
[![IaC: Terraform](https://img.shields.io/badge/IaC-Terraform-7B42BC.svg)](https://www.terraform.io/)
[![Cloud: AWS Serverless](https://img.shields.io/badge/AWS-Step%20Functions%20%2B%20Lambda-FF9900.svg)](https://aws.amazon.com/)
[![Tests: 50 Passed](https://img.shields.io/badge/Tests-50%20Passed%20(100%25)-brightgreen.svg)]()

An automated, rerunnable, and idempotent Big Data pipeline that studies the relationship between urban green space indicators and ambient air temperature across Bangkok's 50 administrative districts.

---

## Pipeline Architecture

The pipeline implements **Hexagonal (Clean) Architecture**, strictly isolating pure domain business rules from external I/O and cloud infrastructure.

The AWS Step Functions workflow runs weather ingestion, transformation, and
statistical analysis. District-coordinate preprocessing is a separate local
preparation step and is not orchestrated by Step Functions. The AWS runbook
uses the precomputed `data/district_coordinates.csv` included in the repository
and uploads it to S3; it does not regenerate the file from the boundary data.
The analysis Lambda stores metrics in S3; charts and the final Markdown report
are generated locally from the downloaded AWS outputs.

```mermaid
flowchart TD
    subgraph S1["1. INGESTION (Person 1)"]
        OM["Open-Meteo Historical API"] -->|Hourly Temps| L1["Lambda: Weather Ingestion"]
        L1 -->|Preserved JSONs| S3Raw[("s3://your-bucket-name/raw/weather/")]
    end

    subgraph S2["2. SPATIAL PREPROCESSING (Person 2, local)"]
        KML["BMA District KML / GeoJSON"] --> LocalSpatial["Local spatial preprocessing"]
        LocalSpatial --> CoordCSV["Precomputed data/district_coordinates.csv"]
    end
    CoordCSV -->|Upload before AWS execution| S3Spatial[("s3://your-bucket-name/spatial/district_coordinates.csv")]

    subgraph S3["3. TRANSFORMATION & QUALITY RULES (Person 3)"]
        S3Raw & S3Spatial & GreenCSV[("s3://your-bucket-name/data/green_space.csv")] --> L2["Lambda: Data Transformation"]
        L2 -->|Domain Business Rules| Split{"Pass Quality Rules?"}
        Split -->|Yes| S3Curated[("s3://your-bucket-name/curated/district_analysis.csv")]
        Split -->|"No (Recorded Reasons)"| S3NotPass[("s3://your-bucket-name/not_pass/rejected_records.csv")]
    end

    subgraph S4["4. STATISTICAL RESEARCH & VIZ (Person 4)"]
        S3Curated --> L3["Lambda: Research Analysis"]
        L3 --> Q1["Q1: District temperature summary"]
        L3 --> Q2["Q2: High vs Low Green Space"]
        L3 --> Q3["Q3: Bivariate Correlation"]
        L3 --> Q4["Additional: Green space + river-distance model"]
        L3 --> S3Reports[("s3://your-bucket-name/reports/research_metrics.json")]
    end

    SFN["AWS Step Functions State Machine"] -.->|Orchestrates| L1
    SFN -.->|Orchestrates| L2
    SFN -.->|Orchestrates| L3

    S3Curated -->|Download| LocalReport["Local chart and report generation"]
    S3Reports -->|Download| LocalReport
    LocalReport --> PNG["Four PNG charts"]
    LocalReport --> MD["Thai Markdown report"]
```

---

## Research Questions Addressed

* **Q1 (District Temperature Summary)**: Reports the mean, maximum, and minimum temperatures across district-level aggregates, mean Diurnal Temperature Range (DTR), and between-district temperature standard deviation. The curated input has one summary record per district, so Q1 does not show hourly or daily trends.
* **Q2 (Group Comparison)**: Compares the upper and lower green-space tertiles using an independent-samples $t$-test and a Mann-Whitney U test. The Mann-Whitney result is used for the reported significance decision ($\alpha = 0.05$).
* **Q3 (Correlation & Regression)**: Calculates Pearson $r$, Spearman $\rho$, and OLS regression slope/intercept with academic disclaimers on confounders (correlation $\neq$ causation).
* **Additional multivariate analysis**: Fits a model with green-space area and distance from the Chao Phraya River as predictors. This controls for river distance only and does not establish causation.

The current implementation approximates reported p-values using a normal
distribution. Treat significance results as exploratory and verify them with
standard statistical software before citing them as academic findings.

---

## Quickstart: Local Execution

You can run the local pipeline without AWS credentials. It stores intermediate
files in `.s3_mock/`, but weather ingestion calls the Open-Meteo Archive API,
so an internet connection is required. Results use the configured date range
and may differ if the upstream historical data is revised.

### 1. Prerequisites & Installation

Install Python 3.13 and `uv`, then run these commands from the directory where
you want the repository cloned:

```bash
git clone https://github.com/Kanna-Sama89/BigTree.git
cd BigTree

uv sync
```

### 2. Run the Full End-to-End Pipeline Locally

Run from the repository root. This fetches weather data, transforms and
validates the 50 districts, runs the analyses, and writes charts under
`reports/visualizations/`.

```bash
uv run python -m bigtree.entrypoints.cli all

# Optional: run a stage by itself
uv run python -m bigtree.entrypoints.cli ingest --start-date 2023-04-01 --end-date 2023-04-30
uv run python -m bigtree.entrypoints.cli transform
uv run python -m bigtree.entrypoints.cli analyze
```

Generated charts:
* `q1_temperature_distribution.png`
* `q2_cohort_comparison.png`
* `q3_correlation_scatter.png`
* `q4_river_proximity_scatter.png`

---

## Testing & Verification

All domain business rules, use cases, and spatial processing tests are **100% hermetic** and execute with zero external network calls.

```bash
# Run all unit and integration tests
uv run pytest -v

# Run domain rules & idempotency tests specifically
uv run pytest tests/test_domain_rules.py tests/test_rerunnability.py
```

---

## AWS Cloud Deployment and Final Report

The following end-to-end runbook uses **Windows PowerShell** and assumes the
AWS CLI, Terraform, Python 3.13, and `uv` are installed. Run commands in order
from the cloned repository root, in the same PowerShell session. You need AWS
credentials and permission to use S3, Lambda, Step Functions, IAM role
discovery, and the supporting Terraform resources. AWS usage may incur charges.

**Account limitation:** the current Terraform configuration looks up an
existing IAM role named `LabRole`; it is designed for an AWS environment that
provides that role (such as the course lab). An arbitrary AWS account may not
have `LabRole` or grant the required permissions, so the AWS deployment is not
guaranteed to work unchanged there. Do not try to bypass an account or
Organizations policy; use the local run if you do not have an eligible AWS
environment.

The S3 bucket is created manually and is not managed by Terraform. Lambda
functions and Step Functions are managed by Terraform.

### 1. Verify tools and AWS credentials

From the repository root (`BigTree/`):

```powershell
$repoRoot = (Get-Location).Path
aws --version
terraform version
uv --version
aws sts get-caller-identity
```

The last command must succeed with the AWS account/role you intend to deploy
with.

### 2. Configure and create the S3 bucket

Use a globally unique bucket name. Replace the example suffix below with your
own lowercase name; do not include square brackets. Keep the bucket region and
Terraform's `aws_region` identical. This runbook uses `us-east-1`.

1. From the repository root, copy the tracked example configuration. The
   example currently uses `ap-southeast-1`; change it to `us-east-1` for this
   runbook. The generated `terraform.tfvars` is ignored by Git and should not
   be committed.

   ```powershell
   Copy-Item .\terraform\terraform.tfvars.example .\terraform\terraform.tfvars
   ```

   Edit `terraform/terraform.tfvars` and set:

   ```hcl
   aws_region = "us-east-1"
   ```

2. In `terraform/main.tf`, replace both bucket local values with the same
   bucket name you will create:

   ```hcl
   s3_bucket_name = "dubaimai-data-dev-[your-unique-suffix]"
   s3_bucket_arn  = "arn:aws:s3:::dubaimai-data-dev-[your-unique-suffix]"
   ```

3. From PowerShell at the repository root, set the same region and bucket name,
   then create the bucket once:

   ```powershell
   $region = "us-east-1"
   $bucketName = "dubaimai-data-dev-[your-unique-suffix]"
   aws s3 mb "s3://$bucketName" --region $region
   ```

If you already created and own this bucket, skip `aws s3 mb`. Do not use the
example or another person's bucket. The `aws_s3_object` seed blocks in
`terraform/main.tf` should remain commented out; the CSV files will be
uploaded manually below.

#### Existing Terraform state with an old bucket resource

The current configuration does not declare `aws_s3_bucket.data_lake`. If an
older local state still contains that address, and `terraform apply` fails
while reading `GetBucketObjectLockConfiguration` with `AccessDenied`, remove
only that stale state entry. First enter `terraform/`, then run:

```powershell
Set-Location (Join-Path $repoRoot "terraform")
$resources = terraform state list
if ($resources -contains "aws_s3_bucket.data_lake") {
  $backup = Join-Path $env:TEMP ("bigtree-tfstate-{0}.backup" -f (Get-Date -Format "yyyyMMdd-HHmmss"))
  terraform state rm "-backup=$backup" aws_s3_bucket.data_lake
}
```

This detaches the existing bucket from Terraform state; it does **not** delete
or modify the bucket. Do not remove the state entry if you have added a bucket
resource to the current Terraform configuration. An explicit deny in an AWS
Organizations SCP cannot be overridden by an IAM allow policy.

### 3. Deploy the Lambda functions and Step Functions state machine

From the repository root:

```powershell
Set-Location (Join-Path $repoRoot "terraform")
terraform init
terraform validate
terraform plan
terraform apply
```

Review the plan and confirm the apply. Terraform packages the current source
code, including the ingestion coordinate key and the Lambda error handling.

### 4. Upload required input data

Still in `terraform/`, upload the two seed files to the exact keys consumed by
the Lambdas:

```powershell
$bucketName = terraform output -raw s3_bucket_name
$stateMachineArn = terraform output -raw step_functions_state_machine_arn
$region = ($stateMachineArn -split ':')[3]

aws s3 cp ..\data\district_coordinates.csv "s3://$bucketName/spatial/district_coordinates.csv" --region $region
if ($LASTEXITCODE -ne 0) { throw "Uploading district coordinates failed" }
aws s3 cp ..\data\green_space.csv "s3://$bucketName/data/green_space.csv" --region $region
if ($LASTEXITCODE -ne 0) { throw "Uploading green-space data failed" }

aws s3 ls "s3://$bucketName/spatial/" --region $region
aws s3 ls "s3://$bucketName/data/" --region $region
```

Do not continue until both CSV objects are listed.

### 5. Start and monitor a new pipeline execution

Run this in the same PowerShell session and from `terraform/`. The JSON input
is written as UTF-8 without a BOM so PowerShell passes valid JSON to AWS CLI.

```powershell
$stateMachineArn = terraform output -raw step_functions_state_machine_arn
$region = ($stateMachineArn -split ':')[3]
$bucketName = terraform output -raw s3_bucket_name
$inputJson = @{ bucket_name = $bucketName } | ConvertTo-Json -Compress
$inputFile = Join-Path $env:TEMP ("bigtree-sfn-input-{0}.json" -f [guid]::NewGuid())

try {
  [System.IO.File]::WriteAllText(
    $inputFile,
    $inputJson,
    (New-Object System.Text.UTF8Encoding -ArgumentList $false)
  )
  $startOutput = aws stepfunctions start-execution `
    --region $region `
    --state-machine-arn $stateMachineArn `
    --input "file://$inputFile"
  if ($LASTEXITCODE -ne 0) { throw "StartExecution failed: $startOutput" }
}
finally {
  if (Test-Path $inputFile) { Remove-Item $inputFile }
}

$startResult = $startOutput | ConvertFrom-Json
$executionArn = $startResult.executionArn
Write-Host "Execution ARN: $executionArn"
```

Poll until the execution reaches a terminal state:

```powershell
$terminalStatuses = @("SUCCEEDED", "FAILED", "TIMED_OUT", "ABORTED")
do {
  $describeOutput = aws stepfunctions describe-execution `
    --region $region `
    --execution-arn $executionArn
  if ($LASTEXITCODE -ne 0) { throw "DescribeExecution failed: $describeOutput" }

  $execution = $describeOutput | ConvertFrom-Json
  Write-Host "Execution status: $($execution.status)"
  if ($execution.status -notin $terminalStatuses) { Start-Sleep -Seconds 5 }
} while ($execution.status -notin $terminalStatuses)

if ($execution.status -ne "SUCCEEDED") {
  $execution | ConvertTo-Json -Depth 20
  throw "Pipeline execution did not succeed"
}

$pipelineResult = $execution.output | ConvertFrom-Json
if ($pipelineResult.statusCode -ne 200) {
  $execution.output
  throw "Analysis Lambda did not return statusCode 200"
}
$pipelineResult | ConvertTo-Json -Depth 10
```

Both `SUCCEEDED` and a final `statusCode` of `200` are required. The Lambda
handlers now raise errors so failed ingestion or transformation steps fail the
Step Functions execution instead of returning a success-shaped response.

### 6. Download the AWS results

Still in `terraform/`, verify and download the latest outputs:

```powershell
$projectRoot = (Resolve-Path ..).Path
$reportsDir = Join-Path $projectRoot "reports"
$mockCuratedDir = Join-Path $projectRoot ".s3_mock\$bucketName\curated"
New-Item -ItemType Directory -Force -Path $reportsDir, $mockCuratedDir | Out-Null

$rawWeather = aws s3 ls "s3://$bucketName/raw/weather/" --recursive --region $region
if ($LASTEXITCODE -ne 0) { throw "Listing raw weather files failed" }
$weatherFileCount = @($rawWeather | Where-Object { $_ -match 'district_\d+\.json$' }).Count
if ($weatherFileCount -ne 50) { throw "Expected 50 district weather JSON files; found $weatherFileCount" }

aws s3 cp "s3://$bucketName/curated/manifest.json" (Join-Path $reportsDir "transformation_manifest.json") --region $region
if ($LASTEXITCODE -ne 0) { throw "Downloading transformation manifest failed" }
aws s3 cp "s3://$bucketName/curated/district_analysis.csv" (Join-Path $mockCuratedDir "district_analysis.csv") --region $region
if ($LASTEXITCODE -ne 0) { throw "Downloading curated dataset failed" }
aws s3 cp "s3://$bucketName/not_pass/rejected_records.csv" (Join-Path $reportsDir "rejected_records.csv") --region $region
if ($LASTEXITCODE -ne 0) { throw "Downloading rejected records failed" }
aws s3 cp "s3://$bucketName/reports/research_metrics.json" (Join-Path $reportsDir "research_metrics.json") --region $region
if ($LASTEXITCODE -ne 0) { throw "Downloading research metrics failed" }

$manifest = Get-Content (Join-Path $reportsDir "transformation_manifest.json") -Raw | ConvertFrom-Json
if ($manifest.summary.total_candidates -ne 50 -or $manifest.summary.curated_records_count -ne 50) {
  throw "Expected 50 candidate and curated district records; inspect transformation_manifest.json"
}
```

The runbook stops unless all 50 expected weather files and 50 curated district
records are present. Review `reports/transformation_manifest.json` for the
rejected count. The metrics JSON is the statistical result produced by this
AWS execution.

### 7. Generate charts and the final report from the AWS curated data

The Analysis Lambda writes metrics to S3 but does not render PNGs. The following
local analysis reads the **downloaded AWS curated CSV** and generates charts
without calling AWS or re-running weather ingestion:

```powershell
Set-Location $projectRoot
$chartDir = "reports\visualizations\aws-run"
$env:MOCK_S3_LOCAL_DIR = "1"
try {
  uv run python -m bigtree.entrypoints.cli analyze --bucket $bucketName --reports-dir $chartDir
  if ($LASTEXITCODE -ne 0) { throw "Local chart generation failed" }
}
finally {
  Remove-Item Env:\MOCK_S3_LOCAL_DIR -ErrorAction SilentlyContinue
}

uv run python -m bigtree.entrypoints.render_research_report `
  --metrics reports\research_metrics.json `
  --output reports\research_report.md `
  --charts-dir $chartDir
if ($LASTEXITCODE -ne 0) { throw "Research report generation failed" }
```

The final deliverables are:

* `reports/research_report.md` — regenerated Thai report for this run.
* `reports/research_metrics.json` — metrics downloaded from AWS.
* `reports/transformation_manifest.json` — transformation counts.
* `reports/rejected_records.csv` — rows rejected by quality rules.
* `reports/visualizations/aws-run/` — four PNG charts generated from the same
  curated data.

The report includes statistical limitations and the actual coefficient
direction; a positive green-space coefficient indicates a slight temperature
increase, not cooling. The report and charts are generated locally from the
downloaded outputs. The historical weather source can be revised, so rerunning
the same date range may not reproduce identical metrics. S3 storage, requests,
Lambda, and Step Functions usage may incur AWS charges.

### Teardown

Return to `terraform/` and run `terraform destroy` to remove resources managed
by Terraform:

```powershell
Set-Location (Join-Path $repoRoot "terraform")
terraform destroy
```

The manually created S3 bucket and its data are not removed by this command and
may continue to incur storage charges. Only empty or delete the bucket manually
if you own it, have saved any outputs you need, and are certain no other
workload uses it.

---

## Repository Structure

```text
BigTree/
├── data/                               # Source and seed datasets
│   ├── bangkok_districts.kml
│   ├── bangkok_districts.geojson
│   ├── district_coordinates.csv        # 50 Bangkok district representative coordinates
│   ├── green_space.csv                 # District green area (sqm) and park counts
│   └── sample_district_coordinates.csv # Small sample for development/tests
├── district_coordinates.csv            # Root-level coordinate CSV retained in the repository
├── spatial/                            # KML parsing, centroids, validation, river-distance helpers
├── reports/visualizations/             # Example/generated chart output
├── src/bigtree/
│   ├── domain/                         # Domain models, quality rules, and statistics
│   │   ├── models.py                   # Dataclasses & Value Objects
│   │   ├── rules.py                    # Temperature & Green Space Quality Rules
│   │   └── statistics.py               # Statistical formulas (DTR, Mann-Whitney, OLS)
│   ├── use_cases/                      # Application Services & Orchestrators
│   │   ├── transform_and_validate.py   # Data transformation and validation
│   │   └── analyze_research_questions.py # Q1-Q3 and multivariate analysis
│   ├── ports/                          # Abstract storage & component interfaces
│   ├── adapters/                       # S3 and In-Memory Storage Adapters
│   ├── ingestion/                      # Open-Meteo client and ingestion handlers
│   ├── spatial/                        # Spatial helpers used by the application
│   └── entrypoints/                    # Lambda handlers, CLI, and report generator
├── terraform/                          # Lambda packaging, Step Functions, and config
│   ├── geopandas-layer-requirements.txt
│   ├── main.tf                         # Lambda packaging/functions; S3 bucket is external
│   ├── step_functions.tf               # AWS Step Functions state machine
│   ├── terraform.tfvars.example        # Example deployment variables
│   ├── variables.tf                    # Configurable parameters & region
│   ├── outputs.tf                      # Exported ARNs & CLI commands
│   └── versions.tf                     # Terraform/provider requirements
├── tests/                              # Unit and integration tests
├── pyproject.toml                      # Python project metadata and dependencies
├── uv.lock                             # Locked Python dependency versions
└── README.md
```

---

## Contributors (Team Dubaimai)

* **Person 1 (การิน)**: Weather Data Ingestion (Open-Meteo API Client, S3 Storage, Fault-Tolerant Batching).
* **Person 2 (ฮาซัน)**: Spatial Data Preprocessing (BMA District KML parsing, CRS reprojection, Centroid calculation).
* **Person 3 (ธีทัต)**: Data Transformation & Validation (Clean Architecture Quality Rules, Curated vs. Not Pass splitting).
* **Person 4 (เอกศรัญ)**: Statistical research and visualizations (Q1–Q3, multivariate river-distance analysis, and hypothesis testing).
