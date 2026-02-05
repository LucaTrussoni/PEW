import boto3
import json
from boto3.resources.base import ServiceResource

def empty_bucket(bucket_name:str,s3:ServiceResource):
    try:    
        bucket=s3.Bucket(bucket_name)
        object_list=[]
        for obj in bucket.objects.all():
            object_list.append({'Key': obj.key})
        object_count = len(object_list)
        if object_count>1000:
            raise RuntimeError(f"empty: More than 1000 objects in {bucket_name}")
        if object_count>0:
            bucket.delete_objects(Delete={'Objects': object_list})
            print(f"Bucket {bucket_name} emptied, erase {object_count} objects")
        else:
            print(f"Bucket {bucket_name} is already empty")
        return
    except Exception as e:
        raise
    return

def remove_bucket(bucket_name:str,s3:ServiceResource):
    try:
        bucket=s3.Bucket(bucket_name)
        print(f"Emptying {bucket_name}...")
        empty_bucket(bucket_name,s3)
        print(f"Deleting {bucket_name}")
        bucket.delete()
        print(f"Bucket {bucket_name} deleted")
    except Exception as e:
        raise
    return

def lambda_handler(event, context):
    try:
        s3=boto3.resource('s3')
        command = event.get('command')
        match command:
            case 'EMPTY':
                bucket_name=event.get('bucket')
                if bucket_name is None:
                    raise ValueError("Invalid bucket name")
                empty_bucket(bucket_name,s3)
            case 'REMOVE':
                bucket_name=event.get('bucket')
                if bucket_name is None:
                    raise ValueError("Invalid bucket name")
                remove_bucket(bucket_name,s3)
    except Exception as e:
        print(f"Error executing command {event}")
        print(f"Due to {e}")
        raise
    return {
        'statusCode': 200,
        'body': json.dumps('Command executed')
    }



    