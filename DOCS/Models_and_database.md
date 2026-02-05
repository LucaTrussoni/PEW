# Models
This document describes the design of the extensible **Python interface** for econometric models, as well as the underlying data schema.
## Models interface
All econometric models extend the following abstract base class:
```python
class Model(ABC):
    def __init__(self,modelID:str,ticker:str,freq:str,logger:logging.Logger):
        if not isinstance(logger, logging.Logger):
            raise ValueError("Model: attempt to use invalid logger")
        if modelID is None:
            raise ValueError("Model: empty ModelID")
        if ticker is None:
            raise ValueError("Model: empty ticker")
        if freq not in ["w","d"]:
            raise ValueError("Model: illegal frequency")
        self.modelID=modelID
        self.ticker=ticker
        self.freq=freq
        self.logger=logger
        self.trained=False
        logger.info(f"Model {modelID} initalized")
    
    @abstractmethod
    def train(self,data:pd.DataFrame,parameters:dict,enddate:date):
        """ Trains the model on the data of the dataframe """
        pass

    @abstractmethod
    def chart(self,data:pd.DataFrame,disclaimer:str,s3:ServiceResource,bucket:str):
        """ Produce the chart using data from the dataframe and saves it """
        pass

    @abstractmethod
    def narrative(self)->str:
        """ Creates the narrative for the fitting of the model """
        pass

    @abstractmethod
    def save(self,db:ServiceResource,table_name:str,fitdate:date):
        """ Saving the model to the database """
        pass
```

The interface reflects the full model lifecycle:

1. Initialization and metadata validation 
2. Training 
3. Visualization 
4. Narrative generation
5. Persistence

Method responsibilities:
* **train**: fits the model and stores internal state
* **chart**: generates and stores visualizations in S3
* **narrative**: produces a textual interpretation of the chart
* **save**: persists fitted parameters to DynamoDB

Train method parameters control the portion of the time series used for model training, ensuring separation between training data and evaluation data to avoid bias. Reports are generated as HTML pages with one section per security. Each section displays a chart alongside its explanatory narrative.

## Tests
Currently no test is implemented on models: this will be done in the first review of the project to make easier to contribute.

## Available models
Currently the purpose of the project is to help me study financial bubbles, so two models are implemented:
* LPPL (see **Johansen, A., Ledoit, O., & Sornette, D. (2000).** _Crashes as Critical Points_. International Journal of Theoretical and Applied Finance, 3(02), 219-255.)
* GSADF (see **Phillips, P. C., Shi, S., & Yu, J. (2015).** _Testing for Multiple Bubbles: Historical Episodes of Exuberance and Collapse in the S&P 500_. International Economic Review, 56(4), 1043-1078.)
In the case of LPPL we model the log price with a law like:
$$
\ln(p(t))=A+(t_c-t)^m \times (B+C \sin(\omega \ln(t_c-t))+D \cos(\omega \ln(t_c-t))=LPPL(t)
$$
In the model implemented we consider also an autocorrelated error term:
$$
ln(p(t))=LPPL(t)+e_t; \quad e_t=\rho e_{t-1}+\epsilon
$$
The fitting of the model requires to specify bounds for the optimization parameters, that is carried on with SHGO (simplicial homology global optimization): this choice allows for good performance in my experiece, whilst literature suggest genetic algorithms. Typical ranges for the parameters in case of financial bubble are available in literature (the so-called Sornette conditions).

The GSADF test looks for unit roots in time series of $ln(p(t))$  taking into account any subseries of a time series (recursively). Bounds need to be set for minimum subseries length. Confidence interval are found empirically measuring the test results for Brownian motion and depend on sample length and the ratio of the minimal subseries length to the time series length with asymptotic convergence.

# Database

The data model of the project is made of three tables, TICKERS, MODELS, and RESULTS.
To understand the model it is useful to keep in mind that reporting will be an html page, with sections that are dedicated to securities, in which model that are fitted on that security will be reported.
### Model table
The **MODELS** table is made of:
* *ModelID* (N): model identification number (PK)
* *Status* (S): either 'Active' or other. Active models are included in an index (called Activity) for efficient querying
* *Type* (S): model type (either 'GSADF' or 'LPPL' currently)
* *StartDate, EndDate, EndShow* (S): dates that control behaviour of the model. In the chart the time-series from StartDate to EndShow will be plotted but only data from StartDate to EndDate will be used for training. Strings are in forman '01JAN2022'
* *Ticker* (S): the ticker the model works on
* *Step* (S): either 'Weekly' or 'Daily'
* A payload that is different for any model. For example a GSADF model defines Parameters which is a json containing R0 or Window but not both, while LPPL defines a key Bounds wich carries a dictionary with the bounds of parameters during optimization. Refer to sample data to see details.
The **TICKERS** table is made of:
* *Ticker* (S) (PK): the ticker of the security, its identifier.
* *Description* (S): a description for the security
* *DownloadTicker* (S): the string that identifies the ticker on the provider's side
* *Title* (S): the title for the section of the title in the report
The **RESULTS** table is made of:
* *ModelID* (S) (PK): the model ID of the model that has been fitted
* *Timestamp* (S) (SK): the timestamp of the instant of fitting
* *Date* (S): the date of the fitting
* *Parameters*: a dictionary containing the values obtained by the fitting (different for different models)
Since DynamoDB is not a relational database, the coherence between ModelID and Ticker fields across tables is established by software.

## Disclaimer

This project and the associated results are provided solely for educational, research and illustrative purposes.

The software, models, analyses and results are based on historical financial price data and statistical or mathematical modeling techniques. These data and models may involve assumptions, approximations and simplifications and may contain errors, inaccuracies or omissions. No representation or warranty is made regarding the accuracy, completeness or suitability of the code or of the outputs for any purposes.

This project does not constitute financial investment, legal, or professional advice. It is not intended for trading, investment decision-making or commercial use. 

The software is provided *as is*, without warranty of any kind, express or implied, in accordance with the MIT license. In no event shall the author or copyright holder be liable for any claim, damages or other liability arising from the use of the software, the results it produces or any decisions made based on the use of this project.

Use of this project is entirely at the user's own risk. 


