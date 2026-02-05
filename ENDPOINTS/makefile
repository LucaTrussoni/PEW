REGION := $(shell aws configure get region)
EPHEMERAL_FILE_NAME := vpc-eph-endpoints.yml
SERVICE_BUCKET_PREFIX := pew-resources
AWS_ACCOUNT_ID := $(shell aws sts get-caller-identity --query "Account" --output text)
SERVICE_BUCKET := $(SERVICE_BUCKET_PREFIX)-$(AWS_ACCOUNT_ID)

.PHONY: upload

upload:
	@echo "Copying yml of the ephemeral infrastructure"
	aws s3 cp $(EPHEMERAL_FILE_NAME) s3://$(SERVICE_BUCKET)/$(EPHEMERAL_FILE_NAME) --region $(REGION)
	@echo "Copied yml of the ephemeral infrastructure"

