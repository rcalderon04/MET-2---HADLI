# -*- coding: utf-8 -*-
"""
Created on Thu Jul 18 14:19:28 2024

@author: RyanCalderon
"""

from elecmeter import ElecMeter
from UTIL import UTIL
import pandas as pd
import numpy as np



class VOLTAGE_METER(UTIL):
    def __init__(self, meter, consts):
        '''
        elec meter object. Handles processing specific to voltage meters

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
            
            self._voltage_event_windows = None
            
            #TODO: should be apart of const_struct that needs to be moved to LOG
            self.const_struct = consts
            # self.data_gap_multiplier = 1.1
            
    @property
    def voltage_event_windows(self):
        return self._voltage_event_windows
    
    @voltage_event_windows.setter
    def voltage_event_windows(self,windows):
        #TODO: check for type
        self._voltage_event_windows = windows
        
    def instance(self):
        return self.meter.instance()
    def building(self):
        return self.meter.building()
        
    def get_data(self):
        return self.get_emeter_data(self.meter,pq='voltage')
    
    def plot(self,window=None):
        self.build_bokeh_plot(self.get_data())
    
    def generate_voltage_windows(self,timeseries_df,low_voltage=200,high_voltage=260):
        '''
        find EVENTS where voltage value crosses voltage threshold (low_voltage and high_voltage)
        
        data between events is considered a WINDOW and given a quality label (GOOD / BAD)
  
        Parameters
        ----------
        timeseries_df : pandas.DataFrame 
            DESCRIPTION.
        low_voltage : INT, optional
            lower threshold of GOOD quality. The default is 200.
        high_voltage : INT, optional
            upper threshold of GOOD quality. The default is 260.

        Returns
        -------
        segmentDF : pandas.DataFrame
            DESCRIPTION.

        '''
        df = timeseries_df.copy(deep=True)
        df['next_s'] = df.shift(-1)
        df['cross_low'] = (((df.active >= low_voltage) & (df.next_s < low_voltage)) |
                       ((df.next_s > low_voltage) & (df.active <= low_voltage)) )
        
        df['cross_high'] = (((df.active >= high_voltage) & (df.next_s < high_voltage)) |
                       ((df.next_s > high_voltage) & (df.active <= high_voltage)) )
        
        df['quality'] = (df.active >low_voltage) & (df.active < high_voltage)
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
    
    def create_voltage_window_df(self):
        '''
        TOP level function for generate_voltage_windows

        Returns
        -------
        emeter : TYPE
            DESCRIPTION.

        '''
        df = self.get_emeter_data(self.meter,pq='voltage')
        
        # timeseries_plots(df)
        
        emeter = self.generate_voltage_windows(df)
        # window_plots(emeter.loc[emeter['quality']=='good'],title='{} - good quality'.format(meter.key),logscale=True)
        # window_plots(emeter.loc[emeter['quality']=='bad'],title='{} - bad quality'.format(meter.key))
        
        emeter['building'] = self.meter.building()
        emeter['meter'] = self.meter.instance()
        emeter['key'] = self.meter.key
        
        # replace NaN to None for CSV import elsewere
        emeter = emeter.replace(np.nan, None).reset_index(drop=True)
        
        emeter['id'] = [self.meter.key + '/' + str(x) for x in emeter.index]
        
        self.voltage_event_windows = emeter
        
        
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
    
        df = self.get_emeter_data(self.meter,pq='voltage')
        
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
        
            