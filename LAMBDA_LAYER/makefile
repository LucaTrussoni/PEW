PYTHON_VERSION:= 3.11
ZIP_FILE:= pew_layer.zip
LAYER_NAME:= pew_custom_layer
SRC_DIR:= ../CODE
DOCKER_IMAGE:= public.ecr.aws/sam/build-python$(PYTHON_VERSION):latest
REGION:= $(shell aws configure get region)

.PHONY: build clean copy deploy
build: clean
	@echo "Building custom layer"
	docker run --rm -v $(shell pwd):/var/task $(DOCKER_IMAGE) \
		/bin/sh -c "cd /var/task && \
			mkdir -p /tmp/python && \
			pip install -r requirements.txt -t /tmp/python --no-cache-dir && \
			cp pew_functions.py /tmp/python/ && \
			cd /tmp && \
			zip -r /var/task/$(ZIP_FILE) python"
	@echo "Building complete"
deploy:	build
	@echo "Uploading to AWS"
	aws lambda publish-layer-version \
		--layer-name $(LAYER_NAME) \
		--no-cli-pager \
		--description "Project PEW lambda layer with requests and custom function" \
		--zip-file fileb://$(ZIP_FILE) \
		--compatible-runtimes python$(PYTHON_VERSION) \
		--compatible-architectures "x86_64" \
		--region $(REGION)
	@echo "Uploading successful!"
clean:
	@echo "Removing old files and retrieving functions"
	rm -f $(ZIP_FILE)
	rm -f pew_functions.py
	cp $(SRC_DIR)/pew_functions.py .
