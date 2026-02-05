# This makefile creates the image that will
# be executed as the fargate task of project
# PEW. Usage:
# make deploy

# --- Variables ---
# Fixed typo in ACCOUNT (was ACCOUT)
AWS_ACCOUNT_ID := $(shell aws sts get-caller-identity --query Account --output text)
AWS_REGION     := $(shell aws configure get region)
REPO_NAME      := pew-task
IMAGE_TAG      := latest

# Fixed typo in ACCOUNT_ID reference
ECR_URL        := $(AWS_ACCOUNT_ID).dkr.ecr.$(AWS_REGION).amazonaws.com
IMAGE_NAME     := $(ECR_URL)/$(REPO_NAME):$(IMAGE_TAG)
SRC_DIR        := ../CODE

.PHONY: create source-copy build-image login tag push clean deploy

all: deploy

create:
	aws ecr create-repository --repository-name $(REPO_NAME)

source-copy:
	@echo "Copying source files from $(SRC_DIR)..."
	cp $(SRC_DIR)/pew_modeler.py .
	cp $(SRC_DIR)/pew_models.py .
	cp $(SRC_DIR)/pew_functions.py .

build-image: source-copy
	@echo "Building Docker image..."
	docker build --platform linux/amd64 -t $(REPO_NAME) .

login:
	@echo "Logging into ECR..."
	aws ecr get-login-password --region $(AWS_REGION) | docker login --username AWS --password-stdin $(ECR_URL)

tag:
	@echo "Tagging image..."
	docker tag $(REPO_NAME):$(IMAGE_TAG) $(IMAGE_NAME)

push:
	@echo "Pushing image to ECR..."
	docker push $(IMAGE_NAME)

clean:
	@echo "Cleaning up..."
	rm -f pew_modeler.py pew_models.py pew_functions.py

deploy: login build-image tag push clean
	@echo "Deployment complete."
