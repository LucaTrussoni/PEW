from abc import ABC, abstractmethod
from datetime import date,datetime
from boto3.resources.base import ServiceResource
import pandas as pd
import io
import logging
import warnings
import textwrap
import numpy as np
from scipy.optimize import shgo
from matplotlib import pyplot as plt
import pew_functions as pew
from statsmodels.tsa.stattools import adfuller

# ============================================
# Interface for implementation of model classes
# ============================================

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

# ============================================
# Sornette model
# ============================================

class LPPLModel(Model):
    def __init__(self,modelID:str,ticker:str,freq:str,logger:logging.Logger):
        """ Econometric model class constructor
        This model is an example of implementation of Log Periodic Power Law
        model to stock price behaviour (Sornette, 1990)
        Usage: M=LPPLModel("ModelID","TICK","w",logger)

        Args:
            modelID (str): representing the model ID
            ticker (str): the ticker that will be modeled
            freq (str): periodicity of data to model, weekly or daily, "w" or "d"
            logger (logging.Logger): logging object

        Returns:
            LPPLModel(Model): an untrained LPPLmodel

        Raise: exception that propagates from superclass constructor
            (ValueError for invalid/illegal arguments)
        """
        super().__init__(modelID,ticker,freq,logger)
        self.A=0 # LPPL parameter
        self.B=0 # LPPL parameter
        self.C=0 # LPPL parameter
        self.D=0 # LPPL parameter
        self.w=0 # LPPL parameter
        self.m=0 # LPPL parameter
        self.Tc=0 # LPPL
        self.k=0 # residual parameter
        self.sigma=0 # uncorrelated volatility
        self.pbase=0
        self.train_data_len=0
    def _LPPL_value(self,t,parameters=None)->float:
        """ Private method to calculate LPPL forecast """
        if parameters is None:
            A,B,C,D,Tc,w,m=self.A,self.B,self.C,self.D,self.Tc,self.w,self.m
        else:
            A,B,C,D,Tc,w,m,k=parameters
        logT=np.log(Tc-t)
        return A+((Tc-t)**m)*(B+C*np.cos(logT*w)+D*np.sin(logT*w))
    def _fitness(self,x:list,points:list)->float:
        """ Private method to serve the optimization in train """
        k=x[7]
        k = x[7]
        t = points[:, 0] # vector of times
        y = points[:, 1] # vector of values
        f = self._LPPL_value(t, x)
        f_prev = self._LPPL_value(t - 1, x)
        y_hat = y[1:] - k * y[:-1]
        f_hat = f[1:] - k * f_prev[1:]
        return np.sum((y_hat - f_hat)**2)
    def train(self,data:pd.DataFrame,parameters:dict,enddate:date):
        """ This method trains the model on the supplied data
        using only the data up to enddate
        Usage
        Model.train(df,bounds,date(2020,12,31)

        Args:
            data (pd.DataFrame): a pandas dataframe with a date index and
            a Value column with adjusted prices
            bounds (dict): a dictionary with the bounds for the
            fitting of the LPPL model parameters
            enddate (date): the cutoff date for training data

        Returns:
            none
        
        Raises:
            ValueError in case attempt to run optimization on empty data
            Runtime error in case of error during pre- or post-optimization calculations
            or in case of unsuccessful optimization
        """
        # Isolate data allowed for training
        train_df = data[data.index <= enddate].copy()
        if train_df.empty:
            raise ValueError(f"Train: attempt to train with no data, {self.modelID}")
        # From now on y is the vector of bare values for price, base 100 at startdate
        try:
            price_base = float(train_df['Value'].iloc[0])
            self.pbase = price_base
            price_time_indices = np.arange(len(train_df))
            log_prices = np.log(100 / price_base * train_df['Value'].values.astype(float))
            data_points = np.column_stack((price_time_indices, log_prices))
        # Retrieving optimization bounds from input vector
            bound_vec=([float(parameters['A'][0]),float(parameters['A'][1])],
                    [float(parameters['B'][0]),float(parameters['B'][1])],
                    [float(parameters['C'][0]),float(parameters['C'][1])],
                    [float(parameters['D'][0]),float(parameters['D'][1])],
                    [len(train_df)+2,len(train_df)+float(parameters['Tc'])],
                    [float(parameters['w'][0]),float(parameters['w'][1])],
                    [float(parameters['m'][0]),float(parameters['m'][1])],
                    [float(parameters['k'][0]),float(parameters['k'][1])])
        except Exception as e:
            self.logger.error(f"Train: error during preparation of data for {self.modelID}")
            self.logger.error(f"due to {e}")
            raise RuntimeError(f"Train: error during preparation of data for {self.modelID}")
        # optimization (based on scipy, simplicial global homology optimization)
        optimum=shgo(self._fitness,bound_vec,args=(data_points,),sampling_method='sobol')
        if not optimum.success:
            self.logger.error("Optimization failed to converge")
            raise RuntimeError(f"Unsuccessful optimization, {self.modelID}")
        result=optimum.x.tolist()
        self.A, self.B, self.C, self.D, self.Tc, self.w, self.m, self.k = result
        self.train_data_len=len(train_df)
        # calculating risk metrics, we will calculate decorrelated
        # gaussian innovations
        # in vector z we accumulate model forecast
        # and in vector res the residuals
        # and, finally in vecto eps the innovations
        try:
            z = self._LPPL_value(price_time_indices)
            res = log_prices - z
            eps = res[1:] - self.k * res[:-1]
            self.rho = float(np.corrcoef(res[1:], res[:-1])[0, 1])
            self.sigma=np.std(eps)
            self.rho=float(np.corrcoef(res[1:], res[:-1])[0,1])
            # Annualizing B (is the only term that changes for time)
            self.annB=self.B
            if self.freq=='d':
                self.annB=self.annB*(self.m**250)
            elif self.freq=='w':
                self.annB=self.annB*(self.m**52) 
            # training is successfully completed
        except Exception as e:
            self.logger.error(f"Train: error during post-optimization calculation, {self.modelID}")
            raise RuntimeError(f"Train: error during post-optimization calculation, {self.modelID}")
        self.trained=True
        self.logger.info(f"Model {self.modelID} successfully trained")
    def chart(self,data:pd.DataFrame,disclaimer:str,s3:ServiceResource,bucket:str):
        """This method draws a chart of the model using the frame data
        Forecast of the model is plotted whenever possible (so for any time less than Tc)
        Data should respect periodicity in training
        
        Args:
        data (pandas.dataframe): dataframe with data (index/Value)
        s3 (ServiceResource): s3 resource instance
        bucket,key (str): path and name of the object of s3 to store the chart
        
        Returns:
        Nothing

        Raises:
        Nothing. Error during calculation/generation/saving of the chart abort the function
        """
        # Preparing simulation
        try:
            data_length=len(data)
            simulation_length=data_length
            if data_length>=self.Tc:
                simulation_length=self.Tc-1
            simulation_time=np.arange(simulation_length)
            simulation=np.exp(self._LPPL_value(simulation_time))*(self.pbase/100)
            delta=self.sigma / (1-self.rho*self.rho)**0.5
            simulation_up=simulation*np.exp(delta)
            simulation_dn=simulation*np.exp(-delta)
            simulation_frame=pd.DataFrame({'LPPL':simulation,
                'upband':simulation_up,
                'dnband':simulation_dn},index=data.index[0:simulation_length])
        except Exception as e:
            logger.error(f"Chart: error preparing simulation for ",{self.modelID})
            return # not critical if chart is not generated
        # Preparing chart
        try:
            fig, ax = plt.subplots(figsize=(7, 5))
            plt.plot(data.index,data['Value'],label='Adj Close',color='dodgerblue')
            plt.plot(simulation_frame.index,simulation_frame['LPPL'],label='LPPL',color='orange')
            plt.plot(simulation_frame.index,simulation_frame['upband'],color='chocolate',linestyle='dashed')
            plt.plot(simulation_frame.index,simulation_frame['dnband'],color='chocolate',linestyle='dashed')
            plt.title(f'LPPL for {self.ticker} - model {self.modelID}')
            plt.ylabel(f'Adjusted close price')
            fig.autofmt_xdate()
            fig.tight_layout()
            plt.legend(loc='lower right')
            ax=plt.gca()
            plt.text(0.025,0.965,disclaimer,fontsize='x-small',transform=ax.transAxes)
            key=f"{self.modelID}.png"
            self.logger.info(f"Saving chart to s3://{bucket}/{key}")
            img_data = io.BytesIO()
            plt.savefig(img_data, format='png')
            img_data.seek(0)
            s3.Object(bucket,key).put(Body=img_data,ContentType='image/png')
            self.logger.info(f"Chart saved to s3://{bucket}/{key}")
        except ClientError as e:
            self.logger.error(f"Error generating chart: {e}")
        finally:
            plt.close('all')
    def narrative(self)->str:
        """This method returns an html string to insert in a table to show
        the chart of the model on the left and its explicative text on the right

        Args:
        None

        Returns:
        Str: An html string, empty if the model has not been trained

        Raise:
        Nothing
        """
        html_row=""
        if self.trained:
            narrative_output = textwrap.dedent(f"""
                <h3> Parameters for model {self.modelID}</h3>
                Value of A: {self.A:.5f}. <br>
                Value of B: {self.B:.5f} (annualized B {self.annB:.5f}). <br>
                Value of C: {self.C:.5f} and D: {self.D:.5f}. <br>
                Oscillating component: {(self.C**2+self.D**2)**0.5:.5f}. <br>
                Value of Tc:{self.Tc:.5f}. <br>
                Value of w: {self.w:.5f}. <br>
                Value of m: {self.m:.5f}. <br>
                Value of k: {self.k:.5f}. <br>
                Value of rho: {self.rho:.5f}. <br>
                Value of sigma: {self.sigma:.5f}. <br>
            """)
            issues=""
            if not(self.B<0): 
                issues=issues+"The value of B is not negative <br>"
            if not((self.C**2+self.D**2)**0.5<np.abs(self.B)):
                issues=issues+"The oscillating component overrides trend <br>"
            if not(self.w>=5 and self.w<=15):
                issues=issues+"Oscillation frequency outside Sornette range <br>"
            if not(self.m>0 and self.m<1):
                issues=issues+"Growth rate outside limits <br>"
            if not(self.Tc>self.train_data_len):
                issues=issues+"Explosion time within sample <br>"
            if issues=="":
                evaluation_output="Evaluation: Sornette conditions are satisfied <br>"
            else:
                evaluation_output="Evaluation: Sornette condition are not satisfied <br>\n"+issues
            html_row = textwrap.dedent(f"""<tr>
                <td style="width: 50%; border: 1px solid #ccc; padding: 15px; vertical-align: top;">
                    <div class="chart-container" id="chart-{self.modelID}">
                        <img src="{self.modelID}.png" alt="Chart for Model {self.modelID}" style="max-width: 100%; height: auto;">
                    </div>
                </td>
            <td style="width: 50%; border: 1px solid #ccc; padding: 15px; vertical-align: top;">
            {narrative_output}
            <hr>
            {evaluation_output}
            </td>
            </tr>
            """)
        return html_row
    def save(self,db:ServiceResource,table_name:str,model_date:datetime):
        """This method save the results of a fitting to the database

        Args:
        db (ServiceResource): a dynamodb resource
        table_name (str): a string, name of the table
        model_date (datetime): the timestamp of the saving

        Returns:
        None

        Raises:
        None, in case of error messages are sent to the log and
        function is aborted
        """
        # saves the model in the database
        self.logger.info(f"Save: Saving {self.modelID} fit to database")
        try:
            if self.trained:
                table = db.Table(table_name)
                fitted_model={
                    'ModelID':self.modelID,
                    'Timestamp':str(model_date.timestamp()),
                    'Date':pew.date_to_string(model_date.date()),
                    'Parameters':{
                        'A':pew.to_decimal(self.A),
                        'B':pew.to_decimal(self.B),
                        'C':pew.to_decimal(self.C),
                        'D':pew.to_decimal(self.D),
                        'Tc':pew.to_decimal(self.Tc),
                        'm':pew.to_decimal(self.m),
                        'w':pew.to_decimal(self.w),
                        'k':pew.to_decimal(self.k),
                        'rho':pew.to_decimal(self.rho),
                        'sigma':pew.to_decimal(self.sigma),
                        'base':pew.to_decimal(self.pbase)
                    }
                }
                table.put_item(Item=fitted_model)
                self.logger.info(f"Save: Model {self.modelID} fit saved to database")
            else:
                raise ValueError("Save: Attempt to save an untrained model")
        except Exception as e:
            self.logger.error(f"Save: Error saving {self.modelID} to database, {e}")

# ============================================
# GSADF Model
# ============================================

class GSADFModel(Model):
    def __init__(self,modelID:str,ticker:str,freq:str,logger:logging.Logger):
        """Constructor of the class GSADF. This class implements a Generalize
        Supreme Augmented Dickey-Fuller test model
        Usage: M=GSADFModel("ModelID","TICK","w",logger)

        Args:
            modelID (str): representing the model ID
            ticker (str): the ticker that will be modeled
            freq (str): periodicity of data to model, weekly or daily, "w" or "d"
            logger (logging.Logger): logging object

        Returns:
            GSADFModel(Model): an untrained GSADFmodel

        Raise: exception that propagates from superclass constructor
            (ValueError for invalid/illegal arguments)"""
        super().__init__(modelID,ticker,freq,logger)
        self.startdate=None
        self.enddate=None
        self.endshow=None
        self.trained=False
        self.sample_size=None
        self.r0=None
        self.window=None
        self.GSADF=None
        self.statistics=None
        # Management of critical levels
        critical_levels_as_csv=textwrap.dedent("""
            sample,r0,p90,p95,p99
            50,0.1,4.672,6.430,13.138
            50,0.2,1.736,2.174,2.997
            50,0.3,1.445,1.837,2.405
            100,0.1,2.335,2.590,3.362
            100,0.2,1.614,1.948,2.569
            100,0.3,1.375,1.654,2.326
            150,0.1,2.081,2.337,3.007
            150,0.2,1.600,1.895,2.523
            150,0.3,1.349,1.596,2.071
            200,0.1,2.040,2.304,2.978
            200,0.2,1.630,1.922,2.435
            200,0.3,1.374,1.649,2.196
            250,0.1,1.968,2.177,2.859
            250,0.2,1.624,1.833,2.436
            250,0.3,1.371,1.759,2.391""")
        self.crit_df=pd.read_csv(io.StringIO(critical_levels_as_csv))
        self.r0_levels=[0.1,0.2,0.3]
        self.sample_levels=[50,100,150,200,250]
    def train(self,data:pd.DataFrame,parameters:dict,enddate:date):
        """Training method for GSADF. Parameters can specify window (# of minimum
        samples for the test) or r0 (fraction of sample to be used, at minimum, for
        the test). An error is originated if both are specified. If none is specified
        the rule r0=0.1+sqrt(1/# of samples) is used.
        
        Args:
        data (pd.DataFrame): the pandas dataframe with data for training
        parameters: a dictiory of parameters (containing eigher r0 or window but not both)
        enddate(date): the data that cuts the data used for training
        
        Returns:
        Nothing
        
        Raises:
        ValueError in case the parameters has not been correctly specified"""
        last_training_date=enddate
        train_df = data[data.index <= enddate].copy()
        r0=parameters.get('R0')
        window=parameters.get('Window')
        if not(r0 is None):
            r0=float(r0)
        if not(window is None):
            window=int(window)
        self.sample_size=len(train_df)
        if (r0 is None) and not (window is None):
            self.r0=window/self.sample_size
            self.window=window
        if (window is None) and not (r0 is None):
            self.r0=r0
            self.window=int(np.ceil(r0*self.sample_size))
        if (window is None) and (r0 is None):
            self.r0=0.1+1/(self.sample_size**0.5)
            self.window=int(np.ceil(self.r0*self.sample_size))
        if (not (window is None)) and (not (r0 is None)):
            self.r0=None
            self.window=None
            raise ValueError("window and r0 have been specified at the same time")
        # We will now get critical values, that are readen for an in-string csv table
        # that has been stored as a constant
        nearest_r0 = min(self.r0_levels, key=lambda x: abs(x - self.r0))
        nearest_samplesize = min(self.sample_levels, key=lambda x: abs(x - self.sample_size))
        crit_df=self.crit_df.copy()
        crit_df=crit_df[(crit_df['sample']==nearest_samplesize) & (crit_df['r0']==nearest_r0)]
        self.crit90=float(crit_df['p90'].values[0])
        self.crit95=float(crit_df['p95'].values[0])
        self.crit99=float(crit_df['p99'].values[0])
        # calculating the test
        y=train_df['Value'].values
        y=np.log(y)
        statistics=[]
        for i_start in range(len(y)-self.window):
            stats=None
            for i_end in range(i_start+self.window,len(y)):
                test=float(adfuller(y[i_start:i_end],maxlag=0,autolag=None)[0])
                if stats==None:
                    stats=test
                if stats<test:
                    stats=test
            statistics.append(stats)
        self.gsadf=np.max(statistics)
        self.trained=True
        self.statistics=statistics
    def chart(self,data:pd.DataFrame,disclaimer:str,s3:ServiceResource,bucket:str):
        """Chart method for the GSADF test. It is advisable for the chart to make sense, that
        these are the same data that has been used for training
        
        Args:
        data (pandas.dataframe): the data to plot. Statistics are aligned to data so is
        recommended to use the same dataframe that has been used to train the model
        disclaimer (str): the disclaimer to print on the chart
        s3 (ServiceResource): the s3 resource
        bucker,key (str): path and object name for the chart on s3
        
        Returns:
        Nothing
        
        Raise:
        Nothing, in case of error the function is aborted"""
        # Creating redtape and lines for readibility of charts
        # will will drive horizontal lines for GSADF stats, 90, 95, 99 levels
        # and the statistics. The redtape will alight with data if the same
        # data used for training will be plotted
        try:
            redtape_start=[None]*self.window
            redtape_end=[None]*(len(data)-(self.window+len(self.statistics)))
            line90=redtape_start+[self.crit90]*len(self.statistics)+redtape_end
            line95=redtape_start+[self.crit95]*len(self.statistics)+redtape_end
            line99=redtape_start+[self.crit99]*len(self.statistics)+redtape_end
            line_stat=redtape_start+[self.GSADF]*len(self.statistics)+redtape_end
            chart_data=data.copy()
            chart_data['p90']=line90
            chart_data['p95']=line95
            chart_data['p99']=line99
            chart_data['pGS']=line_stat
            chart_data['GSADF']=redtape_start+self.statistics+redtape_end
        except Exception as e:
            self.logger.error(f"Chart: error preparing chart calculation, {self.modelID}")
            return
        # Plotting
        try:
            self.logger.info(f"Chart: preparing chart for {self.modelID}")
            fig, ax1 = plt.subplots(figsize=(7, 5))
            line1,=ax1.plot(chart_data['Value'],color='dodgerblue',label='Price')
            ax2 = ax1.twinx()
            line2,=ax2.plot(chart_data['GSADF'],color='chocolate',label='GSADF')
            ax2.plot(chart_data['p90'],color='orange',linestyle='--')
            ax2.plot(chart_data['p95'],color='orange',linestyle='--')
            ax2.plot(chart_data['p99'],color='orange',linestyle='--')
            ax2.plot(chart_data['pGS'],color='orange')
            plt.title(f'GSADF test for {self.ticker}')
            ax1.set_ylabel(f'Adj close')
            ax2.set_ylabel(f'GSADF / GSADF critical levels')
            lines = [line1, line2]
            labels = [l.get_label() for l in lines]
            plt.legend(lines,labels,loc='lower right') 
            ax=plt.gca()
            fig.autofmt_xdate()
            plt.text(0.025,0.965,disclaimer,fontsize='x-small',transform=ax.transAxes)
            key=f"{self.modelID}.png"
            self.logger.info(f"Saving chart to s3://{bucket}/{key}")
            img_data = io.BytesIO()
            plt.savefig(img_data, format='png')
            img_data.seek(0)
            s3.Object(bucket,key).put(Body=img_data,ContentType='image/png')
            self.logger.info(f"Chart: chart saved to s3://{bucket}/{key}")
        except Exception as e:
            self.logger.error(f"Chart: error generating chart for {self.modelID}, {e}")
        finally:
            plt.close('all')
    def narrative(self)->str:
        """This method returns an html string to insert in a table to show
        the chart of the model on the left and its explicative text on the right

        Args:
        None

        Returns:
        Str: An html string, empty if the model has not been trained

        Raise:
        Nothing
        """
        html_row=""
        if self.trained:
            narrative_string=textwrap.dedent(f"""
            <h3> Parameters for model {self.modelID}</h3>
            Time series of {self.sample_size} step <br>
            Window r0 at {self.r0*100:.1f}% <br>
            Relevant statistics {self.gsadf} <br>
            Critical levels: <br> <span style="font-family: monospace;">
            ---| 90% |---| 95% |---| 99% |--- <br>
            ---|{self.crit90:.3f}|---|{self.crit95:.3f}|---|{self.crit99:.3f}|--- <br>
            """)
            if self.gsadf<self.crit90:
                evaluation="""-*-|-----|---|-----|---|-----|--- <br></span>\nNo evidence of super exponential growth <br>"""
            elif self.gsadf<self.crit95:
                evaluation="""---|-----|-*-|-----|---|-----|--- <br></span>\nPossible evidence of super exponential growth <br>"""
            elif self.gsadf<self.crit99:
                evaluation="""---|-----|---|-----|-*-|-----|--- <br></span>\nProbable evidence of super exponential growth <br>"""
            else:
                evaluation="""---|-----|---|-----|---|-----|-*- <br></span>\nStatistically significant evidence of super exponential growth <br>"""
            html_row = textwrap.dedent(f"""
            <tr>
                <td style="width: 50%; border: 1px solid #ccc; padding: 15px; vertical-align: top;">
                    <div class="chart-container" id="chart-{self.modelID}">
                        <img src="{self.modelID}.png" alt="Chart for Model {self.modelID}" style="max-width: 100%; height: auto;">
                    </div>
                </td>
            <td style="width: 50%; border: 1px solid #ccc; padding: 15px; vertical-align: top;">
                {narrative_string}
                {evaluation}
            </td>
            </tr>
            """)
        return html_row
    def save(self,db:ServiceResource,table_name:str,model_date:datetime):
        """This method save the results of a fitting to the database

        Args:
        db (ServiceResource): a dynamodb resource
        table_name (str): a string, name of the table
        model_date (datetime): the timestamp of the saving

        Returns:
        None

        Raises:
        None, in case of error messages are sent to the log and
        function is aborted
        """
        # saves the model in the database
        try:
            self.logger.info(f"Save: saving to db {self.modelID} fit")
            if self.trained:
                table = db.Table(table_name)
                fitted_model={
                    'ModelID':self.modelID,
                    'Timestamp':str(model_date.timestamp()),
                    'Date':pew.date_to_string(model_date.date()),
                    'Parameters':{
                        'GSADF':pew.to_decimal(self.gsadf),
                        'r0':pew.to_decimal(self.r0),
                        'sample':self.sample_size,
                        'window':self.window,
                        'criticals':[pew.to_decimal(self.crit90),pew.to_decimal(self.crit95),pew.to_decimal(self.crit99)]
                    }
                }
                table.put_item(Item=fitted_model) 
                self.logger.info(f"Save: {self.modelID} fit successfully saved to db")
            else:
                raise ValueError(f"Save: attempt to save {self.modelID} before training")
        except Exception as e:
            self.logger.error(f"Save: error during saving operation of {self.modelID}, {e}")

