S3_BUCKET_PREFIX := pew-resources
AWS_ACCOUNT_ID := $(shell aws sts get-caller-identity --query "Account" --output text)
S3_BUCKET := $(S3_BUCKET_PREFIX)-$(AWS_ACCOUNT_ID)
AWS_REGION = $(shell aws configure get region)

.PHONY: upload

upload:
	@echo "Uploading robots..."
	aws s3 cp robots.txt s3://$(S3_BUCKET)/robots.txt --region $(AWS_REGION)

