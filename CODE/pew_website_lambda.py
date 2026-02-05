import boto3
from boto3.resources.base import ServiceResource
import zipfile
import os
import json

ZIP_PATH = "/tmp/website-deploy.zip"

def create_zip(source_bucket:str,s3:ServiceResource):
    # This function zips all the contents of source_bucket that
    # ends in html and png
    try:
        bucket=s3.Bucket(source_bucket)
        with zipfile.ZipFile(ZIP_PATH, 'w', zipfile.ZIP_DEFLATED) as zf:
            for obj_summary in bucket.objects.all():
                try:
                    if obj_summary.key.endswith('.html') or obj_summary.key.endswith('.png'):
                        file_content = obj_summary.get()['Body'].read()
                        file_name=obj_summary.key
                        zf.writestr(file_name, file_content)
                except Exception as e:
                    print(f"Error processing {obj_summary.key}, due to {e}")
                    print("Trying to carry on...")
    except Exception as e:
        print(f"Error while creating zip")
        raise

def add_robots(resource_bucket:str,s3:ServiceResource):
    # this function adds robots.txt in resource bucket to the zip
    try:
        with zipfile.ZipFile(ZIP_PATH, 'a', zipfile.ZIP_DEFLATED) as zf:
            file_content=s3.Object(resource_bucket,"robots.txt").get()['Body'].read()
            zf.writestr("robots.txt",file_content)
    except Exception as e:
        print(f"Error while retrieving robots, {e}, trying to carry on")


def deploy_zip(target_bucket:str,s3:ServiceResource):
    # this functions write the zip to the target bucket
    try:
        with open(ZIP_PATH, 'rb') as filezip:
            s3.Object(target_bucket, "website_deploy.zip").put(
                Body=filezip,
                ContentType='application/zip'
            )
    except Exception as e:
        print(f"Error while deploying zip")
        raise

def lambda_handler(event, context):
    try:
        source = event.get('source bucket')
        resource = event.get('resource bucket')
        target=event.get('target bucket')
        if source is None: 
            raise ValueError("Void source bucket")
        if resource is None:
            raise ValueError("Void resource bucket")
        if target is None:
            raise ValueError("Void target bucket")
        s3=boto3.resource("s3")
        create_zip(source,s3)
        add_robots(resource,s3)
        deploy_zip(target,s3)
        print(f"Zip file successfully deployed to {target}")
    except Exception as e:
        print(f"Critical error: {e}")
        raise
    finally:
        if os.path.exists(ZIP_PATH):
            os.remove(ZIP_PATH)
            print(f"Temporary file {ZIP_PATH} deleted.")
    return {
        'statusCode': 200,
        'body': json.dumps('zip created')
    }

