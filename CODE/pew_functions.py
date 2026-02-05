"""
pew-functions.py

This file contains functions to be used in the code of Project PEW.
The project is implemented using both AWS Lambda and AWS Fargate 
infrastructures, so we prefer not to manage exception inside their 
code and any function propagate errors to its caller since they log
errors in different ways. 
"""

# ========================================================================
# Libraries
# ========================================================================
import boto3
from boto3.resources.base import ServiceResource
from botocore.client import BaseClient
from datetime import datetime, date
from typing import List, Dict, Any
from boto3.dynamodb.conditions import Attr, Key 
import os
from decimal import Decimal, ROUND_HALF_UP

# ========================================================================
# Getting resources
# ========================================================================

def get_AWS_resource(resource:str) -> ServiceResource:
    """
    This function returns a resource client using boto3
    Usage:
    resource=get_AWS_resource()

    Args:
        None.

    Returns:
        The service resource.

    Raises:
        Exception propagated by boto3.
    """
    try:
        AWS_res = boto3.resource(resource,region_name=os.environ.get('AWS_REGION'))
        return AWS_res
    except Exception as e:
        print(f"Error initializing AWS resource {resource}: {e}")
        raise


def get_dynamodb_resource() -> ServiceResource:
    """
    This function returns the dynamodb resource
    Usage:
    resource=get_dynamodb_resource()

    Args:
        None.

    Returns:
        The service resource.

    Raises:
        Exception propagated by boto3.
    """
    try:
        return get_AWS_resource('dynamodb')
    except Exception as e:
        raise

def get_s3_resource():
    """
    This function returns the s3 resource
    Usage:
    resource=get_s3_resource()

    Args:
        None.

    Returns:
        The service resources.

    Raises:
        Exception propagated by boto3.
    """
    try:
        return get_AWS_resource('s3')
    except Exception as e:
        print(f"Error initializing S3 resource: {e}")
        raise

def get_secret_resource()->BaseClient:
    """
    This function returns the secret manager client
    Usage:
    resource=get_secret_resource

    Args:
        None.

    Returns:
        The client

    Raises:
        ClientError: if authentication fails
        Other exceptions propagated by boto3.
    """
    try:
        session = boto3.session.Session()
        client = session.client(
            service_name='secretsmanager',
            region_name=os.environ.get('AWS_REGION')
        )
        return client
    except ClientError as e:
        print(f"Error setting up Secrets Manager client: {e}")
        raise

# ========================================================================
# Getting parameters
# ========================================================================

def get_config_params(path: str) -> dict:
    """
    This function get parameters from the System Manager Parameter store. The function
    needs a path to the parameters and returns a dictionary with all the parameters
    in the path
    Usage:
    parameters=get_config_params(path)

    Args:
        path (str): the path to the parameters in the store.

    Returns:
        dict: a dictionary with the parameters in the specified path. For example, if you
        have /myapplication/par1 = 1 and /myapplication/par2=2 you will obtain 
        {'par1': 1,'par2': 2}.

    Raises:
        ValueError: void path
        Other exceptions can be raised by boto3
    """
    if not path:
        raise ValueError("get_config_params was called with no path")
    try:
        ssm = boto3.client('ssm',region_name=os.environ.get('AWS_REGION'))
        response = ssm.get_parameters_by_path(Path=path, Recursive=True)
        # Convert list of params to a clean dictionary
        return {p['Name'].split('/')[-1]: p['Value'] for p in response['Parameters']}
    except Exception as e:
        print(f"Error retrieving parameters: {e}")
        raise

# ========================================================================
# Date management functions
# ========================================================================

def string_to_date(datestring: str) -> date:
    """
    This function converts to a python date object a string  
    loke 'DDMMMYYYY'.
    Usage: mydate=string_to_date('10JAN2020')

    Args:
        datestring (str): Date string to convert (case-insensitive).

    Returns:
        date: a Python date object (that represents the date in input). 
        For example string_to_date('10JAN2020') -> date(2020, 1, 10)

    Raises:
        ValueError: If the string does not match the expected format.
    """
    try:
        dt_object = datetime.strptime(datestring.upper(), '%d%b%Y')
        return dt_object.date()
    except ValueError as e:
        print(f"Error converting string to date: {e}")
        raise

def date_to_string(datobj: date) -> str:
    """
    Converts a python date object to a 'DDMMMYYYY' string.
    Usage:
    my_date_string=date_to_string(date(2024, 1, 1))

    Args:
        date_obj (date): The date object to convert.

    Returns:
        str: Formatted date string in uppercase.

    Raises:
        AttributeError: If the input is not a valid date/datetime object.
    """
    try:
        return datobj.strftime('%d%b%Y').upper()
    except Exception as e:
        print(f"Error converting date to string {e}")
        raise

def convert_date(date_string: str)->date:
    """
    Convert a python string like 'DDMMMYYYY' to a date object.
    'TODAY' is automatically converted to current date
    Usage:
    datevar=convert_date('13MAR2022')
    
    Args:
        date_string (str): the string to be converted

    Returns:
        date : the result of the conversion

    Raises:
        Propagates exceptions from string_to_date
    """
    try:
        if str.upper(date_string)=='TODAY':
            return datetime.today().date()
        else:
            return string_to_date(date_string)
        
    except Exception as e:
        print(f"Error converting date string {e}")
        raise    

# ========================================================================
# Function for exchange with Dynamo
# ========================================================================

def query_active_models(dynamodb_resource: ServiceResource,table_name:str)->List[Dict[str, Any]]:
    """
    Returns a list of dictionary, each rapresenting an econometric model
    whose Status is equal to Active.
    Usage
    model_list=query_active_models(db,"model_table_name")

    Args:
        dynamodb_resource (service resource): the dynamodb resource instance
        table_name (string): the name of the table in which look for models

    Returns:
        List[Dict[str, Any]]: a list of dictionaries, each representing an
        econometric model in terms of key-value pairs.

    Raises:
        Propagates errors incurred during query execution.
    """
    data=None
    try:
        table = dynamodb_resource.Table(table_name)
        response=table.query(
            IndexName='Activity',
            KeyConditionExpression=Key('Status').eq('Active')
        )
        data=response['Items']
        while 'LastEvaluatedKey' in response:
            response=table.query(
                ExclusiveStartKey=response['LastEvaluatedKey'],
                KeyConditionExpression=Key('Status').eq('Active')
            )
            data.extend(response['Items'])
    except Exception as e:    
        print(f"Error retrieving active models: {e}")
    return data

def get_download_ticker(dynamodb_resource: ServiceResource, table_name: str, ticker: str) -> str:
    """
    Retrieves the specific download ticker for a given ticker symbol.

    Args:
        dynamodb_resource (ServiceResource): the boto3 dynamoDB resource.
        table_name (str): the name of the table containing ticker info.
        ticker (str): the ticker symbol to look for.

    Returns:
        str: the download ticker string if found, None otherwise.

    Raises:
        ValueError: if the ticker is not found in the database.
        Other: propagates any other AWS-related errors.
    """
    try:
        table = dynamodb_resource.Table(table_name)
        response = table.get_item(
            Key={'Ticker': ticker.upper()},
            ProjectionExpression='DownloadTicker'
        )
        item = response.get('Item')
        if not item:
            raise ValueError(f"ticker not found in {table_name}")
        return item.get('DownloadTicker')
    except ValueError as e:
        print(f"Ticker {ticker} unknown: {e}")
        raise
    except Exception as e:
        print (f"Error retrieving download ticker for {ticker}: {e}")
        raise

def to_decimal(n, precision='0.000001'):
    # Converte il float di shgo in un Decimal con precisione fissa
    return Decimal(str(n)).quantize(Decimal(precision), rounding=ROUND_HALF_UP)

def get_ticker_title(dynamodb_resource:ServiceResource, table_name: str, ticker: str)->str:
    """
    Retrieves the title to use in reporting for the section dedicated to a ticker

    Args:
        dynamodb_resource (ServiceResource): dynamodb resource.
        table_name (str): the name of the table in which look for the title
        ticker (str): the ticker whose title is wanted

    Returns:
        str: The title.

    Raises:
        ValueError: if ticker not present.
        Other: propagates any other AWS-related errors.
    """
    try:
        table = dynamodb_resource.Table(table_name)
        response = table.get_item(
            Key={'Ticker': ticker},
            ProjectionExpression='Title'
        )
    except Exception as e:
        print(f"Error retrieving title for ticker {ticker}: {e}")
        raise 
    item = response.get('Item')
    if not item:
        print(f"Error: ticker {ticker} unknown")
        raise ValueError(f"Error retrieving ticker title: ticker {ticker} unknown")
    return item.get('Title')