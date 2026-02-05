#!/bin/bash

SECRET_NAME="DataProviderAPIKey"
FILE_NAME="secret.json"
REGION=$(aws configure get region)

# Checking if file exists
if [ ! -f "$FILE_NAME" ]; then
    echo "ERROR: the file $FILE_NAME was not found"
    echo "SUGGESTION: create the file $FILE_NAME taking secret.json.example as an example and retry."
    exit 1
fi

# Updating or creating secret
aws secretsmanager describe-secret --secret-id $SECRET_NAME --region "$REGION"> /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "Secret $SECRET_NAME already exists. Updating value..."
    aws secretsmanager put-secret-value --secret-id $SECRET_NAME --secret-string file://$FILE_NAME --region "$REGION"
else
    echo "Creating $SECRET_NAME secret..."
    aws secretsmanager create-secret --name $SECRET_NAME \
	--secret-string file://$FILE_NAME --region "$REGION" \
	--description "API Key for project PEW"
fi

if [ $? -eq 0 ]; then
    echo "Secret successfully managed."
else
    echo "Impossible to create the secret."
fi
