# -*- coding: utf-8 -*-
"""
Created on Mon Jul 22 11:42:35 2024

@author: RyanCalderon
"""

from elecmeter import ElecMeter
from UTIL import UTIL
import pandas as pd
import numpy as np

class CURRENT_METER(UTIL):
    def __init__(self, meter, consts):
        '''
        elec meter object. Handles processing specific to current meters

        Parameters
        ----------
        meter : nilm-tk.ElecMeter
            NILM-TK meter object 
        consts : constants structure
            defines processing constants
            
            data_gap_multiplier: (float)
                multipler value used with self.meter.sample_period to give margin for timestamp analysis
                ie. self.meter.sample_period = 1800 *1.1 = 1980
        Returns
        -------
        None.

        '''
        if isinstance(meter, ElecMeter):
            self.meter = meter
            # self.log = log
            super().__init__()
            
            self.current_event_windows = None
            
            #TODO: should be apart of const_struct that needs to be moved to LOG
            # self.data_gap_multiplier = 1.1
            self.const_struct = consts

    def instance(self):
        return self.meter.instance()
    def building(self):
        return self.meter.building()
    
    @property
    def sample_period(self):
        return self.meter.sample_period()
        
    def get_data(self):
        return self.get_emeter_data(self.meter,pq='current')
    
    def generate_current_windows(self,timeseries_df,off_threshold=0.01):
        '''
  
  
        Parameters
        ----------
        timeseries_df : pandas.DataFrame 
 

        Returns
  

        '''
        data_col = 'active'
        
        
        df = timeseries_df.copy(deep=True)
        df['next_s'] = df[data_col].shift(-1)
        df['cross_low'] = (((df.active >= off_threshold) & (df.next_s < off_threshold)) |
                       ((df.next_s > off_threshold) & (df.active <= off_threshold)) )
        
        # df['cross_high'] = (((df.active >= high_voltage) & (df.next_s < high_voltage)) |
        #                ((df.next_s > high_voltage) & (df.active <= high_voltage)) )
        
        df['quality'] = (df.active > off_threshold)
        # df['quality'] = [('bad', 'good')[val] for val in (df.active >low_voltage) & (df.active < high_voltage)]
        
        df['sections'] = (df['quality'].shift(1) != df['quality']).astype(int).cumsum().values
        
        segmentDF = pd.DataFrame(columns=['start_time','stop_time','count','duration_min','quality'])
        
        # reset index to us integer indexing
        df.reset_index(inplace=True)
        for i in df['sections'].unique():
            '''
            create GOOD and BAD voltage timeseries windows
            '''
            sectionDF = pd.DataFrame(columns=['start_time','stop_time','duration_min','quality'])
            observations = df[df['sections']==i]
            sectionDF['quality'] = [('bad','good')[val] for val in [int(observations.iloc[0]['quality'])]]
            sectionDF['start_time'] = observations['Time'].iloc[0]
            try:
                sectionDF['stop_time'] = df.iloc[observations.index[-1]+1]['Time']
                sectionDF['duration_min'] = (df.iloc[observations.index[-1]+1]['Time']  - observations['Time'].iloc[0]).total_seconds() / 60
            except:
                sectionDF['stop_time'] = df.iloc[observations.index[-1]]['Time']
                sectionDF['duration_min'] = (df.iloc[observations.index[-1]]['Time']  - observations['Time'].iloc[0]).total_seconds() / 60
            
            
            sectionDF = pd.concat([sectionDF,pd.DataFrame(observations['active'].describe()).transpose().reset_index(drop=True)],axis=1)
            
            segmentDF = pd.concat([segmentDF,sectionDF])
            
        return segmentDF
    
    def create_current_window_df(self):
        '''
        TOP level function for generate_voltage_windows

        Returns
        -------
        emeter : TYPE
            DESCRIPTION.

        '''
        df = self.get_data()
        
        emeter = self.generate_current_windows(df)
        # window_plots(emeter.loc[emeter['quality']=='good'],title='{} - good quality'.format(meter.key),logscale=True)
        # window_plots(emeter.loc[emeter['quality']=='bad'],title='{} - bad quality'.format(meter.key))
        
        emeter['building'] = self.meter.building()
        emeter['meter'] = self.meter.instance()
        emeter['key'] = self.meter.key
        
        # replace NaN to None for CSV import elsewere
        emeter = emeter.replace(np.nan, None)
        
        self.current_event_windows = emeter.reset_index(drop=True)
        
        return emeter
    
    def generate_cdf(self,logscale=True,cdf='time'):
        '''
        Select CDF processing type
        
        Parameters
        ----------
        logscale : Logical, optional
            X-axis log scale logical. The default is True.
        cdf : STRING, optional
            cdf processing type, valid inputs are 
            'time': CDF based on time spent at 'active' value (weighted)
            'emperical': CDF based on weighted frequency at 'active' value
            'frequency': CDF based on frequency of observation 'active' value
            The default is 'time'.

        Returns
        -------
        stats_df : pandas.DataFrame
            CDF distribution
        ax : MatPlotLib.pyplot axes
            figure axes handle.

        '''
        ax = None
        stats_df = pd.DataFrame()
        
        df = self.get_emeter_data(self.meter,pq='current')
        
        if df is not None:
            if cdf == 'emperical':
                stats_df, ax = self.generate_emperical_cdf(df,'active',logscale=logscale,title='emperical of occurance - raw')
            
            if cdf == 'frequnecy':
                stats_df,ax = self.generate_pdf_cdf(df, 'active',logscale=logscale,title='frequency of occurance - raw')
            
            if cdf == 'time':
                df_t = df.copy(deep=True)
                
                df_t['time_td'] = df_t.index.to_series().diff().astype('timedelta64[ns]')
                df_t['time_td'] = df_t['time_td'].dt.total_seconds() / 60
                df_t['mins'] = df_t['time_td'].shift(-1)
                
                # truncate TimeDelta greater than SAMPLE_PERIOD to SAMPLE_PERIOD
                # prevent long data gaps to be used in CDF
                df_t.loc[df_t['mins'] > self.meter.sample_period() * self.const_struct['data_gap_multiplier'],'mins'] = self.meter.sample_period()
                        
                # cdf_t,ax3 = self.time_weighted_cdf(df, 'active',logscale=logscale,title='time-weighted of occurance - raw')
                stats_df = df_t.groupby('active').sum()
                
                stats_df['weight'] = stats_df['mins'] / stats_df['mins'].sum()
                stats_df['cdf'] = stats_df['weight'].cumsum()
            
        
        stats_df['building'] = self.meter.building()
        stats_df['meter'] = self.meter.instance()
        stats_df['key'] = self.meter.key
        
        return stats_df,ax
    