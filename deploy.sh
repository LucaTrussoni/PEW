#!/bin/bash
# stop if anything fails
set -e

echo "========================================"
echo "Project P.E.W."
echo "(Price Exuberance Warning)"
echo "========================================"
echo "Building and deployment facility"
echo "========================================"
echo "Setting up cloud environment"
echo "========================================"
cd INFRASTRUCTURE
make parameters
make tables
make vpc
echo "----------------------------------------"
echo "Environment settled up"
echo "========================================"
echo "Preparing artifacts"
echo "========================================"
(cd ../TASK_IMAGE && make create)
(cd ../TASK_IMAGE && make deploy)
(cd ../LAMBDA_LAYER && make deploy)
(cd ../LAMBDA_FUNCTION && make deploy)
(cd ../ENDPOINTS && make upload)
(cd ../WEBSITE && make upload)
echo "----------------------------------------"
echo "Artifacts have been uploaded"
echo "========================================"
echo "Creating execution infrastructure"
echo "========================================"
echo "Attention! you will need to specify a"
echo "username and a password for the website"
make lambda
make fargate
make website
make machine
echo "----------------------------------------"
echo "Deployment succeeded!"

