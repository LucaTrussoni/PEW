""" L
This file contains the code of the AWS lambda function of the PEW project
The role of the lambda is basically to scan the database for active models
and download the time series needed to fit such models
"""

# ========================================================================
# Set DEBUG=True to enable launching lambda script in local debugging
# Set DEBUG=False for production
DEBUG=False
# ========================================================================

# ========================================================================
# Libraries
# ========================================================================

import json
from datetime import datetime, date
import pandas as pd
import os
from typing import Dict, Any, List

import boto3
from botocore.exceptions import ClientError
from boto3.resources.base import ServiceResource
from boto3.dynamodb.conditions import Attr, Key 

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import pew_functions as pew

# ========================================================================
# Setup of configuration using AWS System Manager Parameter Store
# ========================================================================

CONFIG = pew.get_config_params('/pew/')
MODELS_TABLE_NAME = CONFIG.get('MODELS_TABLE')
TICKERS_TABLE_NAME = CONFIG.get('TICKERS_TABLE')
DATA_BUCKET_NAME = CONFIG.get('DATA_BUCKET')
SECRET_NAME=CONFIG.get('SECRET_NAME')
SECRET_KEY=CONFIG.get('SECRET_KEY')
URL_BASE=CONFIG.get('URL_BASE')
AWS_REGION=os.environ.get('AWS_REGION')

# ========================================================================
# Functions needed in the extraction
# ========================================================================

def get_secret_string(secret_client,name,key):
    """
    This function retrieves a secret string from secret manager
    Usage:
    super_secret_string=get_secret_string(secret_client,'API','my_key')
    
    Args:
        client: An initialized Boto3 Secrets Manager client.
        name: The name of the secret in AWS.
        key: The specific dictionary key to retrieve.

    Returns:
        The secret value string if found, otherwise None.
    """
    try:
        client=pew.get_secret_resource()
        get_secret_value_response = client.get_secret_value(SecretId=name)
        secret = json.loads(get_secret_value_response['SecretString'])
        return secret[key]
    except Exception as e:
        print(f"Error retrieving secret: {e}")
        raise # we can't go on without a key for the external API

def get_download_dates(model: Dict[str, Any]) -> tuple:
    """
    This function calculates the required date range useful to
    parsimoniously download a time series needed by a model.
    Determines the download window by taking the union of the fitting 
    time range and display time range, ensuring the time range 
    does not extend into the future.
    Usage:
    date_start,date_end = get_download_dates(model)

    Args:
        model (Dict[str, Any]): Dictionary containing 'StartDate', 'EndDate', 
            and 'EndShow' keys. Dates should be 'YYMMDD' or 'TODAY'.

    Returns:
        Tuple[date, date]: (download_start_date, download_end_date).
    """
    # model will be fitted from StartDate to EndDate
    # data will be shown from StartDate to EndShow
    # data will be downloaded from StartDate to max(EndDate,EndShow)
    model_start_date=model.get('StartDate') 
    model_end_date=model.get('EndDate')
    model_show_date=model.get('EndShow') 
    download_start_date=pew.string_to_date(model_start_date)
    today_date=datetime.today().date()
    candidate1_end_date=pew.convert_date(str.upper(model_end_date))
    candidate2_end_date=pew.convert_date(str.upper(model_show_date))
    download_end_date=candidate1_end_date
    if download_end_date<candidate2_end_date:
        download_end_date=candidate2_end_date
    if download_end_date>today_date:
        download_end_date=today_date # do not download from the future...
    return download_start_date, download_end_date

def efficient_download_table(db_resource: ServiceResource) -> Dict[str,Any]:
    """
    This function aggregates the time series needed by active models into 
    an optimized ticker download lookup dictionary. 
    Usage
    ticker_dictionary = efficient_download_table(dynamodb)
    
    Args:
        db_resource (ServiceResource): An active Boto3 DynamoDB resource.

    Returns:
        Dict[str, Dict[str, Any]]: A dictionary mapping local tickers to 
            their consolidated download parameters.

    Raises:
        ValueError: If no active models are found or the dictionary is empty.
        TypeError: If db_resource is not provided.
    """
    ticker_dict={}
    try:
        active_models=pew.query_active_models(db_resource,MODELS_TABLE_NAME)
        print(f"Found {len(active_models)} active models")
    except Exception as e:
        print("Efficient download table: couldn't retrieve model list")
        raise # raise since this is critical
    for model in active_models:
        # The plan is, for any model, to
        # -look for the ticker string to download
        # -check if it is already present in dictionary
        # -if present update download dates
        # -if not, update the dictionary with new line
        try:
            local_ticker=model.get('Ticker')
            model_ticker=pew.get_download_ticker(db_resource,TICKERS_TABLE_NAME,local_ticker)
            model_start_date, model_end_date=get_download_dates(model)
            if local_ticker not in ticker_dict:
                ticker_dict[local_ticker]={
                    'ticker': model_ticker,
                    'startdate': model_start_date,
                    'enddate': model_end_date,
                    'local':local_ticker}
            else:
                existing_ticker = ticker_dict[local_ticker]
                if model_start_date < existing_ticker['startdate']:
                    existing_ticker['startdate'] = model_start_date
                if model_end_date > existing_ticker['enddate']:
                    existing_ticker['enddate'] = model_end_date
        except (ValueError, TypeError) as e:
            print(f"Efficient Download Table: could not process ticker {local_ticker} properly")
            print(f"for model {model['ModelID']} due to {e}")
            continue # skip the ticker and carry on
    if not ticker_dict:
        print("ERROR: Resulting ticker dictionary is empty.")
        raise ValueError('Empty ticker dictionary!') # raise since this is critical
    return ticker_dict

def download_time_series(
        ticker:str,
        datefrom: date,
        dateto: date,
        api_url:str,
        api_key:str)->pd.DataFrame:
    """
    This function downloads a time series from the market API
    Usage:
    df=download_time_series("STOCK",date(2020,1,1),date(2020,12,31),"www.api.url","xxxKEYxxx")

    Args:
        ticker (str): the string of the ticker to download
        datefrom, dateto (date): start date and end date of the timeseries to download
        api_url, api_key: url and autentication key of the API to use for download
    
    Returns:
        pandas.DataFrame: a dataframe with the market data. The dataframe contains only one
        column named 'Value' that contains the adjusted closure. The index is the date.
    
    Raises:
        requests.exceptions.HTTPError: error 4xx or 5xx in the response from API
        requests.exceptions.ConnectionError: error connecting to the API
        Propagates other errors coming from requests
    """
    # preparing a call/retry strategy
    session = requests.Session()
    retries = Retry(total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
    session.mount('https://', HTTPAdapter(max_retries=retries))
    # parameters for the api call
    params = {
        'access_key': api_key,
        'symbols': ticker,
        'date_from': datefrom.isoformat(),
        'date_to': dateto.isoformat(),
        'offset': 0 
    }
    date_list = []
    value_list = []
    print(f"Cross fingers, downloading {ticker} from {datefrom} to {dateto}")
    # Data from the API are paginated so we enter a loop and exit when data
    # are received
    while True:
        try:
            response = session.get(url=api_url, params=params, timeout=20)
            response.raise_for_status()
            jresponse = response.json()
            data_batch = jresponse.get('data', [])
            for data_item in data_batch:
                date_list.append(datetime.fromisoformat(data_item['date']).date())
                value_list.append(data_item['adj_close'])
            # managing pagination
            pagination = jresponse.get('pagination', {})
            count = pagination.get('count', 0)
            total = pagination.get('total', 0)
            params['offset'] += count
            if params['offset'] >= total or count == 0:
                # If we are here we have finished downloading
                print(f"Download for {ticker} terminated.")
                break
        # Managing what could go wrong
        except requests.exceptions.HTTPError as errh:
            print(f"Error downloading {ticker} HTTP: {errh}")
            raise
        except requests.exceptions.ConnectionError as errc:
            print(f"Error downloading {ticker} API connection: {errc}")
            raise
        except Exception as e:
            print(f"Error downloading {ticker} generic: {e}")
            raise
    # Creating output dataframe
    output = pd.DataFrame({'Value': value_list}, index=date_list)
    output.index.name = 'Date'
    return output.sort_index(ascending=True)
        
def weekly_data_filter(
    historical_data:pd.DataFrame,
    start_date:datetime.date,
    limit_date:datetime.date)->pd.DataFrame:
    """
    Resamples daily financial data to weekly (Friday) frequency with carry-over logic.
    Usage:
    weekly_df = weekly_data_filter(daily_df,date(2020,1,1),date(2020,12,31))
    
    Args:
        historical_data: DataFrame with a DatetimeIndex and a 'Value' column.
        start_date: The beginning of the desired period.
        limit_date: The end of the desired period.
        
    Returns:
        pd.DataFrame: Weekly Friday values with a 'Date' index.
    
    Raises:
        ValueError if filtered dataframe is empty
        Error propagated from pandas
    """
    try:
        friday_range = pd.date_range(start=start_date, end=limit_date, freq='W-FRI')
        output = historical_data.reindex(friday_range, method='ffill')
        output.index.name='Date'
    except Exception as e:
        print(f"Error filtering weekly data: {e}")
        raise
    if len(output)==0:
        print(f"Filtering weekly data produced void dataframe")
        raise ValueError("The resulting DataFrame is empty.")
    return output

def write_pandas_df_to_s3(df:pd.DataFrame,bucket_name:str,file_name:str,s3:ServiceResource):
    """ This function writes a pandas dataframe to s3 as a csv file
    Usage:
    write_pandas_df_to_se(df,"destination","filename.csv",s3)

    Args:
        df (pandas.DataFrame): pandas dataframe to be written
        bucket_name (str): bucket name, string
        file_name (str): name of the file that will be writte, with .csv
        s3: S3 resource from boto3
    
    Returns:
        Nothing
    
    Raises:
        ValueError: in case the dataframe is empty
        Errors propagating from boto3
    """
    if df.empty:
        print(f"Write csv to s3: attempt to write empty dataframe, {filename}")
        raise ValueError(f"CSV writing, attempt to write emtpy dataframe, {filename}")
    try:
        csv_data = df.to_csv()
        s3.Object(bucket_name, file_name).put(Body=csv_data)
    except Exception as e:
        print(f"Error writing to S3: {e}")

# ======================================================================== 
# Data extraction logic
# ========================================================================

def extract_data():
    """ This is the extraction logic. Basically performs the pipeline
    (data download, transformation and writing)
    Usage:
    extract_data

    Args:
        None

    Returns:
        None

    Raises:
        Generic exceptions generated during resource retrieving
        with boto3
    """
    # AWS resources
    try:
        print("Extraction logic: resource retrieving")
        s3=pew.get_s3_resource()
        dynamo=pew.get_dynamodb_resource()
        secret_client=pew.get_secret_resource()
        API_key=get_secret_string(secret_client,SECRET_NAME,SECRET_KEY)
        print("Resources retrieved")
    except Exception as e:
        print(f"Extraction logic: error in resource retrieving - {e}")
        raise # this is critical, no resource no download
    # retrieving tickers
    download_table=efficient_download_table(dynamo)
    for item in download_table:
        try:
            current_item=download_table[item]
            ticker_symbol=current_item['ticker']
            print(f"Dowloading {ticker_symbol}")
            # download time series
            frame=download_time_series(
                ticker_symbol,
                current_item['startdate'],
                current_item['enddate'],
                URL_BASE,
                API_key
            )
            # write the time series (daily)
            write_pandas_df_to_s3(
                frame,
                DATA_BUCKET_NAME, 
                f"{current_item['local']}_d.csv", 
                s3)
            # filter for weeks
            weekly_frame=weekly_data_filter(
                frame,
                current_item['startdate'],
                current_item['enddate']
            )
            # write time series (weekly)
            write_pandas_df_to_s3(
                weekly_frame,
                DATA_BUCKET_NAME, 
                f"{current_item['local']}_w.csv", 
                s3)
            print(f"Ticker {ticker_symbol} - successfully retrieved")
        except Exception as e:
            print(f"Failed processing of ticker {ticker_symbol}")
            print(f"due to {e}, trying to continue")
            continue

def lambda_handler(event, context):
    extract_data()
    return {
        'statusCode': 200,
        'body': json.dumps('Data extraction step terminated')
    }

if DEBUG:
    if __name__ == "__main__":
    # Simulated trigger
        mock_event = {
            "key1": "value1",
            "test": True
        }
        mock_context = None
        lambda_handler(mock_event, mock_context)
