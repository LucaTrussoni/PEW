REGION := $(shell aws configure get region)
LAMBDA_STACK_NAME := pew-extractor-stack
SERVICE_LAMBDA_STACK_NAME := pew-servicelambda-stack
WEBSITE_LAMBDA_STACK_NAME := pew-websitelambda-stack
VPC_STACK_NAME := pew-vpc-stack
FARGATE_STACK_NAME := pew-fargate-stack
MACHINE_STACK_NAME := pew-machine-stack
DYNAMO_STACK_NAME := pew-dynamo-stack
PARAMETER_STACK_NAME := pew-parameter-stack
AMPLIFY_STACK_NAME := pew-website-app-stack
EPHEMERAL_FILE_NAME := vpc-eph-endpoints.yml
SERVICE_BUCKET := pew-resources

# Query dinamica per recuperare l'ultima revisione del layer
LAST_LAYER_VER := $(shell aws lambda list-layer-versions --layer-name pew_custom_layer --region $(REGION) \
	--query 'LayerVersions[0].Version' --output text)
# Variabili per individuare l'immagine fargate
REPO_NAME      := pew-task
IMAGE_TAG      := latest

.PHONY: lambda vpc fargate machine tables parameters website

lambda:
	@echo "Lambda infrastructure: looking for the most recent layer available..."
	@echo "Using custom layer version $(LAST_LAYER_VER)"
	@echo "Deploying lambda infrastructure"
	@echo "Extractor lambda"
	aws cloudformation deploy \
		--template-file lambda.yml \
		--stack-name $(LAMBDA_STACK_NAME) \
		--parameter-overrides \
			LayerVersion=$(LAST_LAYER_VER) \
		--capabilities CAPABILITY_NAMED_IAM \
		--region $(REGION)
	@echo "Service lambda"
	aws cloudformation deploy \
		--template-file service-lambda.yml \
		--stack-name $(SERVICE_LAMBDA_STACK_NAME) \
		--capabilities CAPABILITY_NAMED_IAM \
		--region $(REGION)
	@echo "Website lambda"
		aws cloudformation deploy \
		--template-file website-lambda.yml \
		--stack-name $(WEBSITE_LAMBDA_STACK_NAME) \
		--capabilities CAPABILITY_NAMED_IAM \
		--region $(REGION)
	@echo "Lambda function stack successfully deployed"
vpc:
	@echo "Deploying VPC stable infrastructure"
	aws cloudformation deploy \
		--stack-name $(VPC_STACK_NAME) \
		--template-file vpc-infrastructure.yml \
		--region $(REGION) \
		--capabilities CAPABILITY_NAMED_IAM \
		--no-fail-on-empty-changeset
	@echo "VPC stable infrastructure successfully deployed"
fargate:
	@echo "Deploying fargate task infrastructure"
	aws cloudformation deploy \
		--stack-name $(FARGATE_STACK_NAME) \
		--template-file fargate-infrastructure.yml \
		--region $(REGION) \
		--capabilities CAPABILITY_NAMED_IAM \
		--parameter-overrides \
			RepoName=$(REPO_NAME) \
			ImgTag=$(IMAGE_TAG)
	@echo "Fargate infrastructure successfully deployed"
machine:
	@echo "Deploying state machine"
	aws cloudformation deploy \
		--template-file StateMachine.yml \
		--stack-name $(MACHINE_STACK_NAME) \
		--region $(REGION) \
		--capabilities CAPABILITY_NAMED_IAM
	@echo "State machine successfully deployed"
tables:
	@echo "Creating dynamoDB tables"
	aws cloudformation deploy \
		--template-file Tables.yml \
		--stack-name $(DYNAMO_STACK_NAME) \
		--region $(REGION) \
		--capabilities CAPABILITY_NAMED_IAM
	@echo "DynamoDB tables successfully created"
parameters:
	@echo "Creating operative parameters and buckets"
	aws cloudformation deploy \
		--template-file parameters.yml \
		--stack-name $(PARAMETER_STACK_NAME) \
		--region $(REGION) \
		--capabilities CAPABILITY_NAMED_IAM
	@echo "Operative parameters and buckets created"
website:
	@echo "Creating Amplify App for website"
	@echo "Extracting website credentials from website.json"
	@if [ ! -f ../website.json ]; then \
		echo "Error: website.json not found!"; \
		echo "Please create it starting from website.json.example"; \
		exit 1; \
	fi
	$(eval WEBUSERNAME=$(shell jq -r '.User' ../website.json))
	$(eval WEBPASSWORD=$(shell jq -r '.Password' ../website.json))
	@if [ -z "$(WEBUSERNAME)" ] || [ "$(WEBUSERNAME)" = "null" ] || \
	    [ -z "$(WEBPASSWORD)" ] || [ "$(WEBPASSWORD)" = "null" ]; then \
		echo "Error: website.json is misspecified (User or Password missing/null)"; \
		echo "Look at website.json.example to fix your website.json file"; \
		exit 1; \
	fi
	@echo "Credentials acquired for user: $(WEBUSERNAME)"
	aws cloudformation deploy \
		--stack-name $(AMPLIFY_STACK_NAME) \
		--template-file amplify.yml \
		--capabilities CAPABILITY_NAMED_IAM \
		--parameter-overrides \
			AdminUser="$(WEBUSERNAME)" \
			AdminPassword="$(WEBPASSWORD)"
	@echo "Deployment of Amplify App completed"
	
	
