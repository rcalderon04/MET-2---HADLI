# -*- coding: utf-8 -*-
"""
Created on Fri Jul 19 11:28:57 2024

@author: RyanCalderon
"""

from dataset import DataSet
from BUILDING import BUILDING
import pandas as pd
import collections.abc
import pickle
import os


class HADLI():
    def __init__(self,log):
        '''
        HADLI dataset object. 
        Handles loading and processing of full dataset. Utiliizes BUILDING,
        VOLTAGE_METER, CURRENT_METER as a hierarchal structure

        Parameters
        ----------
        log : class runLog
            log parameters used in processing.

        Returns
        -------
        None.

        '''
        # properties
        self.dataset = DataSet(log.util_parameters['data_path'])
        self.dataset.set_window(start=log.util_parameters['timeframe']['start'],end=log.util_parameters['timeframe']['end'] ) 
        self.log = log
        self.buildings = []
        self._voltage_event_windows = None
        self._current_event_windows = None
        
        # instatiation routines
        self._update_buildings()
    
    @property
    def monitor_intersections(self):
        intersections = {}
        for building in self.buildings:
            intersections = self.update(intersections, building.voltage_event_intersections)
        return intersections
    
    @property
    def voltage_event_windows(self):
        return self._voltage_event_windows
    
    @property
    def current_event_windows(self):
        return self._current_event_windows
    
    def write_pickle(self,data):
        with open(self.log.util_parameters['processed_path'] + '/voltage_event_intersections.pickle.dat','wb') as handle:
            pickle.dump(data, handle, protocol=pickle.HIGHEST_PROTOCOL)
            
    def read_pickle(self):
        try:
            
            with open(self.log.util_parameters['processed_path'] + '/voltage_event_intersections.pickle.dat', 'rb') as handle:
                b = pickle.load(handle)
            
            return b

        except:
            print(self.log.util_parameters['processed_path'] + '/voltage_event_intersections' \
                  ' does not exist')
            
        
    def get_building(self,building_id):
        [x for x in self.buildings if building_id == x.meter_group.building()]
         
    def generate_dataset_info(self):
        pass
    
    def building_groups(self):
        return self.dataset.elecs()
        
    def find_monitor_intersections(self):
        
        # clean up 
        if os.path.exists(self.log.util_parameters['processed_path'] + '/segment.csv'):
            try:
                os.remove(self.log.util_parameters['processed_path'] + '/segment.csv')
                os.remove(self.log.util_parameters['processed_path'] + '/prev_segment.csv')
                os.remove(self.log.util_parameters['processed_path'] + '/transition_value.csv')
                os.remove(self.log.util_parameters['processed_path'] + '/event_intersection.csv')
                
            except OSError:
                pass
            
        # iterate over BUILDING
        for building in self.buildings:
            
            building.monitor_intersections()
            
    def find_voltage_event_windows(self,save_csv=True):
        '''
        updates 
        @property
        voltage_event_windows

        Parameters
        ----------
        save_csv : TYPE, optional
            DESCRIPTION. The default is True.

        Returns
        -------
        None.

        '''
        all_meters = pd.DataFrame()
        for building_group in self.buildings:
            if building_group.has_voltage_meters():
                windows_df = building_group.find_voltage_event_windows(save_csv=False)
                all_meters = pd.concat([all_meters,windows_df])
    
        all_meters.reset_index(inplace=True,drop=True)
        
        if save_csv:
            all_meters.to_csv(self.log.util_parameters['processed_path'] + '/voltage_windows.csv')
        
        self._voltage_event_windows = all_meters
        
    def find_current_event_windows(self,save_csv=True):
        '''
        updates 
        @property
        voltage_event_windows

        Parameters
        ----------
        save_csv : TYPE, optional
            DESCRIPTION. The default is True.

        Returns
        -------
        None.

        '''
        all_meters = pd.DataFrame()
        for building_group in self.buildings:
            if building_group.has_current_meters():
                windows_df = building_group.find_current_event_windows(save_csv=False)
                all_meters = pd.concat([all_meters,windows_df])
    
        all_meters.reset_index(inplace=True,drop=True)
        
        if save_csv:
            all_meters.to_csv(self.log.util_parameters['processed_path'] + '/current_windows.csv')
        
        self._current_event_windows = all_meters
        
    def generate_cdf(self,save_csv=False):
        all_v_cdf = pd.DataFrame()
        all_c_cdf = pd.DataFrame()
        
        for building_group in self.buildings:
            cdf_v = building_group.generate_voltage_cdf()
            
            if not cdf_v.empty:
                all_v_cdf = pd.concat([all_v_cdf,cdf_v])
                all_v_cdf.sort_index(inplace=True)
                
                
            cdf_c = building_group.generate_current_cdf()
            
            if not cdf_c.empty:
                all_c_cdf = pd.concat([all_c_cdf,cdf_c])

                all_c_cdf.sort_index(inplace=True)
        
        if save_csv:
            all_v_cdf.to_csv(self.log.util_parameters['voltage_cdf_path'])
            all_c_cdf.to_csv(self.log.util_parameters['current_cdf_path'])
            
        return all_v_cdf, all_c_cdf
                     
            
    def update(self, d, u):
        for k, v in u.items():
            if isinstance(v, collections.abc.Mapping):
                d[k] = self.update(d.get(k, {}), v)
            else:
                d[k] = v
        return d
    
    def _update_buildings(self):
        for group in self.building_groups():
            self.buildings.append(BUILDING(group,self.log))
        