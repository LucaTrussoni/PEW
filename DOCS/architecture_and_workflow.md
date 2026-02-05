
# Architecture

This project implements a **serverless AWS data engineering architecture**, illustrated in the diagram below.  
(All service icons are the property of AWS, Inc.)

[![architecture](./architecture.drawio.svg)](#architecture)

The main architectural components are:

- **Extractor Lambda function**  
  Retrieves market data from an external provider API, applies ETL transformations, and stores normalized datasets in Amazon S3.

- **Fargate compute task**  
  Executes containerized econometric models inside a private VPC, communicating with AWS services exclusively through VPC endpoints.

- **Website Lambda function**  
  Packages the generated reports into a ZIP archive suitable for static website hosting.

- **AWS Amplify application**  
  Publishes the report as a password-protected static website.

Several architectural decisions are worth highlighting to better understand the overall design.

## Extractor lambda function

The extractor Lambda function performs the following tasks:

- Downloads paginated market data from the provider API
- Extracts the adjusted close price and normalizes date formats
- For any security a daily CSV dataset and a weekly resampled CSV dataset are produced

Although these steps are similar to those of a classic (bronze / silver / gold) **medallion architecture**, some peculiarities show that a single transformation step is more appropriate:

- the API is the authoritative source of truth and is not queryable historically since adjusted close prices are revised retroactively daily to account for dividends and splits. Maintaining a local “bronze” layer would be impractical and useless.
- silver layer data, being represented by the daily datasets, need to be promoted to gold without enrichment. Gold layer would add weekly datasets as separated files.

As a result, the ETL logic is implemented as a single **silver/gold layer** ready for downstream econometric analysis. Given the small data volume (tens of megabytes even with large watchlists), partial execution and incremental ingestion strategies are unnecessary. The function reads configuration metadata from DynamoDB and accesses credentials securely via AWS Secrets Manager.

## Fargate task

The Fargate task is the computational core of the system.

Key characteristics:

- Runs inside a dedicated private VPC
- Has no internet access
- Communicates with AWS services via:
  - **Gateway endpoints** (S3, DynamoDB)
  - **Interface endpoints** (ECR, Parameter Store, CloudWatch)

Interface endpoints are billed by time and are therefore provisioned as part of an **ephemeral CloudFormation stack**, created at runtime and destroyed immediately after use. This approach minimizes cost while preserving a reduced attack surface.

The task executes a container image stored in Amazon ECR. Computation is currently sequential, which is sufficient for the intended workload. 
Should parallelization become necessary, it can be obtained leveraging ECS Cluster Flexibility and refactoring the modeler code without changing architecture.

# Workflow

## High level workflow

The PEW workflow consists of four logical phases:

1. Pre-computation  
2. Computation  
3. Post-computation  
4. Publishing  

[![simple_workflow](./workflow_pew.drawio.svg)](#simple_wf)

### Pre-computation
* Download and preprocess market data
* Provision the ephemeral infrastructure stack

These tasks are independent and executed in parallel.

### Computation
* Fit econometric models
* Store results in DynamoDB and S3

### Post-computation
* Package the report for publication
* De-provision ephemeral resources to reduce costs

### Publishing
* Deploy the report via AWS Amplify

If the workflow reaches the publishing phase, ephemeral resources are guaranteed to be destroyed. In case of earlier failures, dedicated cleanup paths are needed to ensure proper de-provisioning. 

## Detailed workflow

The high-level workflow is implemented using an AWS Step Functions state machine:

[![detailed_workflow](./stepfunctions_graph.svg)](#detail_wf)

Key implementation details:

- Synchronous execution (`.sync`) is available only for the Fargate task and therefore polling patterns are used for:
  - CloudFormation stack provisioning
  - Stack de-provisioning
  - Amplify deployments
- A utility Lambda function performs shared operations (e.g., bucket cleanup).
- Failure states are handled using structured catch logic, enabling error attribution and safe teardown.

Note: While the workflow is designed to destroy ephemeral resources automatically, users should manually verify that the stack is deleted in case of unexpected execution failures to avoid idle costs.

## Technical note

This architecture is designed for **personal research** and **educational purposes**.

**Infrastructure and Security**: While following cloud-native best practices (such as Zero-Trust and Least Privilege), this setup is not intended for production-grade environments or sensitive enterprise data. The author makes no warranties regarding the security or robustness of the provisioned infrastructure.

**Cloud Costs**: This project uses AWS resources that incur costs (e.g., Fargate, VPC Endpoints, DynamoDB). The use of ephemeral stacks is intended to minimize these costs, but successful de-provisioning is not guaranteed in all failure scenarios. The user is solely responsible for monitoring their AWS account, managing active resources, and covering any associated billing.

**Liability**: In no event shall the author be held liable for any damages, AWS service disruptions, or unintended costs resulting from the deployment or execution of this architecture.

THIS SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED.