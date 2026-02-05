
S3_BUCKET_PREFIX := pew-resources
AWS_ACCOUNT_ID := $(shell aws sts get-caller-identity --query "Account" --output text)
S3_BUCKET := $(S3_BUCKET_PREFIX)-$(AWS_ACCOUNT_ID)
SOURCE_DIR := ../CODE
EXTRACTOR_FILE_NAME := pew_lambda.py
EXTRACTOR_ZIP_NAME := pew_lambda.zip
SERVICE_FILE_NAME := pew_service_lambda.py
SERVICE_ZIP_NAME := pew_service_lambda.zip
WEBSITE_FILE_NAME := pew_website_lambda.py
WEBSITE_ZIP_NAME := pew_website_lambda.zip

AWS_REGION = $(shell aws configure get region)

.PHONY: all clean copy zip upload

deploy: clean zip upload 
clean:
	@echo "Cleaning up"
	rm -f $(EXTRACTOR_FILE_NAME) $(EXTRACTOR_ZIP_NAME)
	rm -f $(SERVICE_FILE_NAME) $(SERVICE_ZIP_NAME)
	rm -f $(SERVICE_FILE_NAME) $(WEBSITE_ZIP_NAME)
	cp $(SOURCE_DIR)/$(EXTRACTOR_FILE_NAME) .
	cp $(SOURCE_DIR)/$(SERVICE_FILE_NAME) .
	cp $(SOURCE_DIR)/$(WEBSITE_FILE_NAME) .
zip:
	@echo "Zipping lambda functions..."
	zip $(EXTRACTOR_ZIP_NAME) $(EXTRACTOR_FILE_NAME)
	zip $(SERVICE_ZIP_NAME) $(SERVICE_FILE_NAME)
	zip $(WEBSITE_ZIP_NAME) $(WEBSITE_FILE_NAME)
upload:
	@echo "Uploading zip to S3..."
	aws s3 cp $(EXTRACTOR_ZIP_NAME) s3://$(S3_BUCKET)/$(EXTRACTOR_ZIP_NAME) --region $(AWS_REGION)
	aws s3 cp $(SERVICE_ZIP_NAME) s3://$(S3_BUCKET)/$(SERVICE_ZIP_NAME) --region $(AWS_REGION)
	aws s3 cp $(WEBSITE_ZIP_NAME) s3://$(S3_BUCKET)/$(WEBSITE_ZIP_NAME) --region $(AWS_REGION)
