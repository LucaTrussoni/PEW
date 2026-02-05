import boto3
from decimal import Decimal

# This script uploads some test data to dynamo tables
# Sample Data
sample_tickers=[{
    'Ticker':'TSLA',
    'Description':'Tesla Inc.',
    'DownloadTicker':'TSLA',
    'Title':'Tesla'
},{
    'Ticker':'PTON',
    'Description':'Peloton Interactive Inc.',
    'DownloadTicker':'PTON',
    'Title':'Peloton Inc.'
},
{
    'Ticker':'NVDA',
    'Description':'NVIDIA Corp.',
    'DownloadTicker':'NVDA',
    'Title':'NVidia Corp.'
}
]
sample_models=[
      {
            'ModelID':Decimal(1001),
            'Type':'GSADF',
            'StartDate':'01JAN2019',
            'EndDate':'28FEB2020',
            'EndShow':'30APR2020',
            'Step':'Daily',
            'Ticker':'TSLA',
            'Parameters':{
                  'R0':Decimal('0.15')
            },
            'Status':'Active'
      },
      {
            'ModelID':Decimal(1002),
            'Type':'LPPL',
            'StartDate':'01JAN2019',
            'EndDate':'28FEB2020',
            'EndShow':'30APR2020',
            'Step':'Weekly',
            'Ticker':'TSLA',
            'Bounds':{
                  'A':[Decimal(0),Decimal(20)],
                  'B':[Decimal(-10),Decimal(0)],
                  'C':[Decimal(-5),Decimal(5)],
                  'D':[Decimal(-5),Decimal(5)],
                  'Tc':Decimal(200),
                  'w':[Decimal(0),Decimal(25)],
                  'm':[Decimal(0),Decimal(2)],
                  'k':[Decimal(0),Decimal('0.99')]
            },
            'Status':'Active'
      },
      {
            'ModelID':Decimal(2001),
            'Type':'GSADF',
            'StartDate':'30SEP2019',
            'EndDate':'31DEC2020',
            'EndShow':'31MAR2021',
            'Step':'Daily',
            'Ticker':'PTON',
            'Parameters':{
                  'R0':Decimal('0.15')
            },
            'Status':'Active'
      },
      {
            'ModelID':Decimal(2002),
            'Type':'LPPL',
            'StartDate':'30SEP2019',
            'EndDate':'31DEC2020',
            'EndShow':'31MAR2021',
            'Step':'Weekly',
            'Ticker':'PTON',
            'Bounds':{
                  'A':[Decimal(0),Decimal(20)],
                  'B':[Decimal(-10),Decimal(0)],
                  'C':[Decimal(-5),Decimal(5)],
                  'D':[Decimal(-5),Decimal(5)],
                  'Tc':Decimal(200),
                  'w':[Decimal(0),Decimal(25)],
                  'm':[Decimal(0),Decimal(2)],
                  'k':[Decimal(0),Decimal('0.99')]
            },
            'Status':'Active'
      },
      {
            'ModelID':Decimal(3001),
            'Type':'GSADF',
            'StartDate':'01JAN2023',
            'EndDate':'30SEP2025',
            'EndShow':'Today',
            'Step':'Weekly',
            'Ticker':'NVDA',
            'Parameters':{
                  'R0':Decimal('0.2')
            },
            'Status':'Active'
      }
]
# Writer

dynamo = boto3.resource('dynamodb')
ticker_table = dynamo.Table('Tickers')
model_table =  dynamo.Table('Models')
for item in sample_tickers:
    ticker_table.put_item(Item=item)
for item in sample_models:
    model_table.put_item(Item=item)
