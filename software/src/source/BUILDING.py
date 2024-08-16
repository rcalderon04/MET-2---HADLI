# -*- coding: utf-8 -*-
"""
Created on Thu Jul 18 13:32:51 2024

@author: RyanCalderon
"""

# nilm-tk
from metergroup import MeterGroup

# custom
from UTIL import UTIL
from VOLTAGE_METER import VOLTAGE_METER
from CURRENT_METER import CURRENT_METER

#standard
import pandas as pd
import datetime
import os

class BUILDING(UTIL):
    def __init__(self, meter_group,log):
        if isinstance(meter_group, MeterGroup):
            self.meter_group = meter_group
            self.voltage_meters = []
            self.current_meters = []
            self.log = log
            super().__init__()
            
            self._update_voltage_meters()
            self._update_current_meters()
            
            self._voltage_event_windows = None
            self._current_event_windows = None
            
            self._voltage_event_intersections = {}
            
            #TODO: move into LOG 
            '''
            data_gap_multiplier: (float)
                multipler value used with self.meter.sample_period to give margin for timestamp analysis
                ie. self.meter.sample_period = 1800 *1.1 = 1980
            prev_observation_size: (int)
                number of previous self.meter observations stored in self.voltage_event_intersections
            min_on_current: (float)
                minimum measurable current value from sensor devices, quiescent current
            current_off_threshold (float)
                value in which load is categorized as OFF
            '''
            self.const_struct = {'data_gap_multiplier': 1.10,
                                 'prev_observation_size': 5,
                                 'min_on_current': 0.015,
                                 'current_off_threshold': 0.015}

    @property
    def voltage_event_windows(self):
        return self._voltage_event_windows

    @property
    def voltage_event_intersections(self):
        return self._voltage_event_intersections
    
    def building_data_metrics(self):
        metrics = {}
        if self.has_voltage_meters():
            metrics.update({'t_total_minutes':self.voltage_event_windows['duration_min'].sum()})
            metrics.update({'num_windows': len(self.voltage_event_windows)})
            
            g_sections = self.voltage_event_windows.loc[self.voltage_event_windows['quality'] == 'good']
            
            metrics.update({'t_good_minutes': g_sections['duration_min'].sum()})
            
            b_sections = self.voltage_event_windows.loc[self.voltage_event_windows['quality'] == 'bad']
    
            metrics.update({'t_bad_minutes': b_sections['duration_min'].sum()})
            
        return metrics
    
    def monitor_intersections(self):
        '''
        generates equipment data intersections with voltage windows
        see --> monitor_intersection_definition
        
        Returns
        -------
        None

        '''
        #TODO: Check VOLTAGE_METER._voltage_event_windows is populated
        
        segments = dict()
        
        
        
        # iterate over VOLTAGE_METER
        for v_meter in self.voltage_meters:
            
            # iterate over CURRENT_METER
            for c_meter in self.current_meters:
                
                df_current = c_meter.get_data()
                
                if df_current is not None:
                    
                    # iterate over voltage events
                    # per CurrentMeter
                    # print('b{},m{}'.format(v_meter.building(),v_meter.instance()))
                    
                    # check for event windows
                    # note, excluded sensors will not have windows
                    if v_meter.voltage_event_windows is not None:
                        for idx, event in v_meter.voltage_event_windows.iterrows():
                            
                            segment = df_current[event['start_time']:event['stop_time']]
                            
                            
                            if segment.empty:
                                continue
                            
                            loc_df = df_current.reset_index()
                            
                            # use yaml to define SAMPLE GAP time
                            sample_thres = datetime.timedelta(seconds = self.const_struct['data_gap_multiplier'] * c_meter.sample_period)
                            
                            last_idx = loc_df[loc_df['Time'] == segment.index[0]].index[0]-1
                            
                            UUID = event.key+'/{}/{}'.format(event.name,c_meter.instance())
                            
                            if last_idx >= 0:
                                
                                prev_segment = loc_df.loc[max(0,last_idx - self.const_struct['prev_observation_size']):last_idx].set_index('Time')
                                
                                transition_value =  df_current.iloc[last_idx + 1] - df_current.iloc[last_idx]
                                
                                prev_data_time_gap = segment.index[0] - loc_df.iloc[last_idx].Time
                                if (prev_data_time_gap) > sample_thres:
                                    transition_label = 'exceeds_timegap'
                                    
                                else:
                                    if (segment.iloc[0].active >= self.const_struct['current_off_threshold']) and \
                                        (abs(transition_value.active) > self.const_struct['min_on_current']):
                                        transition_label = 'OFF-ON'
                                    elif (segment.iloc[0].active < self.const_struct['current_off_threshold']) and \
                                        (abs(transition_value.active) > self.const_struct['min_on_current']):
                                        transition_label = 'ON-OFF'
                                    else:
                                        transition_label = 'NoChange'
                                        
                                    
                                                        
                                    prev_segment['id'] = UUID
                                    transition_value['id'] = UUID
                                    segment['id'] = UUID
                                    prev_data_time_gap = prev_data_time_gap.total_seconds() / 60
                            
                                    try:
                                        prev_segment.to_csv(os.path.join(self.log.util_parameters['processed_path'], 'prev_segment.csv'),mode='a',\
                                                            header=not os.path.exists(os.path.join(self.log.util_parameters['processed_path'] , 'prev_segment.csv')))
                                        transition_value.to_frame().T.set_index('id',drop=True).to_csv(os.path.join(self.log.util_parameters['processed_path'], 'transition_value.csv'),mode='a',\
                                                                                                       header=not os.path.exists(os.path.join(self.log.util_parameters['processed_path'],'transition_value.csv')))
                                        segment.to_csv(os.path.join(self.log.util_parameters['processed_path'], 'segment.csv'),mode='a',\
                                                       header=not os.path.exists(os.path.join(self.log.util_parameters['processed_path'], 'segment.csv')))
                                    except:
                                        print('{}'.format(c_meter.meter.key))
                                        print('{}').format(transition_value)
                            else: 
                                transition_label = 'NoPreviousData'
                                transition_value = None
                                prev_data_time_gap = None
                                prev_segment = None
                            
                            # maybe add data metrics for the segment, related to equipment operation
                            # min,max,avg,std
                            # segment['quality'] = event['quality']
                            
                            
                            
                            event_struct = {c_meter.building():
                                {event.id : 
                                    {c_meter.instance(): {
                                        'voltage_event_id': event.id,
                                        'voltage_data': event,
                                        'CurrentMonitor':c_meter.instance(),
                                        'VoltageMonitor': event.meter,
                                        'building':c_meter.building(),
                                        'data': segment,
                                        'prev_data' : prev_segment,
                                        'prev_data_time_gap' : prev_data_time_gap,
                                        'event_transition_value' : transition_value,
                                        'event_transition_label': transition_label,
                                        'key': c_meter.meter.key,
                                        'UUID':UUID}}}}
                                
                            event_intersection = {
                                'voltage_event_id': event.id,
                                'CurrentMonitor':c_meter.instance(),
                                'VoltageMonitor': event.meter,
                                'building':c_meter.building(),
                                'event_transition_label': transition_label,
                                'prev_data_time_gap' : prev_data_time_gap,
                                'key': c_meter.meter.key,
                                'UUID':UUID}
                            pd.DataFrame(event_intersection,index=[0]).to_csv(self.log.util_parameters['processed_path'] + '/event_intersection.csv',mode='a',\
                                           header=not os.path.exists(self.log.util_parameters['processed_path'] + '/event_intersection.csv'))
                            
                            segments = self.update(segments, event_struct)
                            
                     
        self._voltage_event_intersections = segments
        # return segments
    
    def find_voltage_event_windows(self,save_csv=True):
        '''
        Parameters
        ----------
        save_csv : TYPE, optional
            DESCRIPTION. The default is True.
            save location specified in LOG.util_parameters
        Returns
        -------
        all_meters : DataFrame
            Empty DataFrame if no voltage meters exist for building.

        '''
        all_meters = pd.DataFrame()
        
        if self.has_voltage_meters():
            for meter in self.voltage_meters:   
                
                if meter.instance() in self.log.process_settings['exclude_sensors']:
                    continue
                
                windows_df = meter.create_voltage_window_df()
                
                all_meters = pd.concat([all_meters,windows_df])
                
            all_meters.reset_index(inplace=True,drop=True)
            
            self._voltage_event_windows = all_meters
            
            if save_csv:
                all_meters.to_csv(self.log.util_parameters['processed_path'] + '/b{}m{}_windows.csv'.format(meter.building(),meter.instance()))
            
        return all_meters
    
    def find_current_event_windows(self,save_csv=True):
        '''
        Parameters
        ----------
        save_csv : TYPE, optional
            DESCRIPTION. The default is True.
            save location specified in LOG.util_parameters
        Returns
        -------
        all_meters : DataFrame
            Empty DataFrame if no current meters exist for building.

        '''
        all_meters = pd.DataFrame()
        
        if self.has_current_meters():
            for meter in self.current_meters:   
                
                if meter.instance() in self.log.process_settings['exclude_sensors']:
                    continue
                
                windows_df = meter.create_current_window_df()
                
                all_meters = pd.concat([all_meters,windows_df])
                
            all_meters.reset_index(inplace=True,drop=True)
            
            self._current_event_windows = all_meters
            
            if save_csv:
                all_meters.to_csv(self.log.util_parameters['processed_path'] + '/b{}m{}_windows.csv'.format(meter.building(),meter.instance()))
            
        return all_meters
    
    def generate_voltage_cdf(self,save_csv=False):
        
        # fpath = os.path.join(self.log.util_parameters['processed_path'],'voltage_time_weighted_cdf.csv')
        old_df = pd.DataFrame()
        
        if os.path.exists(self.log.util_parameters['voltage_cdf_path']):
            old_df = pd.read_csv(self.log.util_parameters['voltage_cdf_path'],index_col='active')
        
        # iterate over CURRENT_METER
        for v_meter in self.voltage_meters:
            
            cdf_t,ax = v_meter.generate_cdf(cdf='time')
            
            # remove old values
            if not old_df.empty:
                old_df = self.filter_rows_by_values(old_df, 'meter', [v_meter.instance])
            
                old_df = pd.concat([old_df,cdf_t])
            else:
                old_df = cdf_t
            
            if save_csv:
                #overwrite old file, if exists
                old_df.to_csv(self.log.util_parameters['voltage_cdf_path'])
            
        return old_df
    
    def generate_current_cdf(self,save_csv=False):
        
        # fpath = os.path.join(self.log.util_parameters['processed_path'],'voltage_time_weighted_cdf.csv')
        old_df = pd.DataFrame()
        
        if os.path.exists(self.log.util_parameters['current_cdf_path']):
            old_df = pd.read_csv(self.log.util_parameters['current_cdf_path'],index_col='active')
        
        # iterate over VOLTAGE_METER
        for c_meter in self.current_meters:
            if c_meter.instance in self.log.process_settings['exclude_sensors']:
                continue
            cdf_t,ax = c_meter.generate_cdf(cdf='time')
            
            # remove old values
            if not old_df.empty:
                old_df = self.filter_rows_by_values(old_df, 'meter', [c_meter.instance])
            
                old_df = pd.concat([old_df,cdf_t])
            else:
                old_df = cdf_t
            
            if save_csv:
                #overwrite old file, if exists
                old_df.to_csv(self.log.util_parameters['current_cdf_path'])
            
        return old_df
    
    
    def filter_rows_by_values(self,df, col, values):
        return df[~df[col].isin(values)]

    def has_voltage_meters(self):
        return bool(self.voltage_meters)
    def has_current_meters(self):
        return bool(self.current_meters)
    
    def _update_current_meters(self):
        '''
        Instantiates CURRENT_METER objects
        only run at BUILDING instantiation otherwise will lose encapsulated data
        
        Returns
        -------
        None.

        '''
        for meter in self.find_meter_with_physical_quantity(self.meter_group,pq='current'):
            if meter:
                self.current_meters.append(CURRENT_METER(meter,self.const_struct))
            
    def _update_voltage_meters(self):
        '''
        Instantiates VOLTAGE_METER objects
        only run at BUILDING instantiation otherwise will lose encapsulated data
        
        updates voltage_meter property
        Returns
        -------
        None.

        '''
        for meter in self.find_meter_with_physical_quantity(self.meter_group):
            if meter:
                self.voltage_meters.append(VOLTAGE_METER(meter,self.const_struct))
        