# PEW Project: folders, stacks, installation
## Folders
The structure of the project folders is as follows:
```bash
.
├── CODE
├── DOCS
├── ENDPOINTS
├── INFRASTRUCTURE
├── LAMBDA_FUNCTION
├── LAMBDA_LAYER
├── TASK_IMAGE
└── WEBSITE
```

The **DOCS** folder contains documentation other than the README and LICENSE (including this file).
The **CODE** folder contains python artifacts (basically the code for the compute task and for the lambda functions and a requirements ).
The **ENDPOINTS** folder contains the yml file that creates endpoints and the related makefile.
The **LAMBDA_LAYER** folder contains requirements.txt needed to create a layer needed by extractor lambda function and its related makefile.
The **LAMBDA_FUNCTION** contains a makefile that takes care of creating the lambda functions needed by the project.
The **WEBSITE** folder contains the robots.txt file that will be included in the website.
The **TASK_IMAGE** folder containse dockerfile and requirements.txt needed to build the task image (and the related makefile)
The **INFRASTRUCTURE** folder contains the yml files that creates the different stacks of the project.

Except for **DOCS** and **CODE** all the folders contain a makefile that take care of installation of the contents of the directory. All the python artifacts are stored in the **CODE** folder: makefiles take care of retrieving them when necessary.  In the root folder the **deploy.sh** command is provided to install the project with a single step.

In AWS four buckets will be created:
```bash
.
├── pew-marketdata
├── pew-report
├── pew-website
└── pew-resources
```
After a run of the project the marketdata bucket will contain downloaded market data, the report bucket will contain the html of the report and all its images and the website bucket will contain the zip file with all the assets of the website, ready for publishing. The resources bucket will contain some artifacts created during installation and/or needed for project operation.
## Stacks and assets
This section is dedicated to the resources created by the project.
Through AWS CLI the following resources are created:
* a lambda layer called **pew_custom_layer**
* a repository in ECR called **pew-task** con l'immagine **pew-task:latest**
Using cloudformation the following stacks are created:
* three stacks, **pew-extractor-stack**,**pew-websitelambda-stack** e **pew-servicelambda-stack** create lambda funcions that take care, respectively, of data extraction and processing, website contents zipping and service task (like cleaning buckets);
* the stack **pew-fargate-stack** create the fargate cluster and task definition;
* the stack **pew-vpc-stack** create the virtual private cloud for the fargate task, with security group, subnet and gateway endpoints (single zone for a personal project);
* the stack **pew-dynamo-stack** creates the tables in dynamodb needed by the project
* the stack **pew-machine-stack** creates the state machine that orchestrate the project in steps functions
* the stack **pew-parameter-stack** creates the parameters in the parametewr store and the buckets (included the policy for the website bucket)
* the stack **pew-website-app-stack** takes care of the amplify app
Using step functions the following stack is provisioned and de-provisioned:
* the **vpc-eph-enpoints** takes care of the four interface endpoints needed by fargate to communicate with elastic container registry, parameter store and cloudwatch.

## Installation and Makefiles

**Cloud cost warning**: deploying and running this project provisions AWS resources that may incur charges on your AWS account. Users are responsible for monitoring usage and associated costs.

### Installation
The project can be installed with a single command
```bash
./deploy.sh
```
For the command to be executed two files need to be present. First a secret.json file like:
```json
{"Key":"API-KEY-XXXXXXXXX"}
```
that supplies the key for the market data API, and website.json file with the structure
```json
{"User":"UserName","Password":"XXXXXXXXX"}
```
that will be used to set up website access.
The secret can be created or updated with the command:
```bash
./setup_secret.sh
```
The deployment script executes the makefiles of the subdirectories in the right order to create all the stack and create a project ready to elaborate the reporting. Before running you should populate tables in DynamoDB with appropriate configurations (see models documentation).
### Makefiles
For reference are supplied commands available in makefiles for any subdirectory.
#### Endpoints
* **upload**: pushes the yml files containing the definition of endpoints to pew-resources
#### Infrastructure
Infrastructure makefile always calls cloudformation.

* **lambda** : creates the pew-extractor-stack, pew-servicelambda-stack amd pew-websitelambda-stack
* **vpc** : creates pew-vpc-stack
* **fargate**: creates pew-fargate-stack
* **machine**: creates pew-machine-stack
* **tables**: creates pew-dynamo-stack
* **parameters**: creates pew-parameters-stack
* **website** : creates pew-website-stack. The file website.json is retrieved and then cancelled
#### Lambda Function
* **clean** : removes .zip and .py files
* **upload**: pushes the .zip files to pew-resources
* **zip**: zips the .py files into .zip files as needed for lambda creation
#### Lambda Layer
* **clean**: removes .zip files and copies pew-functions.py from CODE
* **build** : calls clean and uses docker to create the lambda layer **pew-custom-layer** and zips it
* **deploy** : calls build and publishes the layer to AWS
#### Task Image
* **all**: calls **deploy**
* **build-image** : uses repo to build local image for fargate task
* **clean** : removes .py files
* **deploy** calls login, build-image, tag, push and clean (in this order)
* **login** gets autentication token from ECR and authenticates docker to the registry
* **push** : pushes the image to ECR
* **source-copy** : copies the relevant .py files from CODE (pew_functions.py, pew_models.py, pew_modeler.py)
* **tag** : tags the image with :latest
#### Website
* **upload** : pushes robots.txt for website to pew-resources

## Technical note

**Deployment Responsibility**. This project uses a coordinated set of Makefiles and scripts to provision multiple AWS services. Deployment is intended for users familiar with the AWS CLI and Docker. The author is not responsible for any configuration errors, permission issues, or system instabilities within the user's AWS environment resulting from the execution of these scripts.

**Incomplete Teardown**. in the event of a deployment failure or manual interruption, some resources may remain active. It is the user's responsibility to manually verify and clean up any orphaned resources via the AWS Console to avoid unnecessary charges.

**Sensitive Information**. The secret.json and website.json files contain plain-text sensitive information. While the deployment script is designed to handle them as described and they are included in the .gitignore file of the project, the user is responsible for ensuring these files are stored securely and not committed to version control systems.

**Cloud Costs**. Deploying and running P.E.W. provisions paid AWS resources (e.g., VPC Endpoints, Fargate, DynamoDB). Users are strictly responsible for monitoring their billing and usage.

THIS SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED.


