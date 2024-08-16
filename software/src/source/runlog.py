# -*- coding: utf-8 -*-
"""
Created on Fri May 17 16:35:13 2024

@author: RyanCalderon
"""

import json
import os
import numpy as np
import pandas as pd

class NpEncoder(json.JSONEncoder):
    def default(self, obj):
        dtypes = (np.datetime64, pd.Timestamp)
        if isinstance(obj, dtypes):
            return str(obj)
        return super().default(obj)
    
class runLog():
    
    def __init__(self):
        self.run_log = {}
        self.util_parameters = {
            'version': '',
            'meter':'',
            'key':'',
            'data_path' : '',
            'timeframe':
                {'start':'',
                  'end':''},
            }
            # 'version' : '',
            # 'meter' : '',
            # 'key' : '',
            # 'window_size' : None,
            # 'data_path' : '',
            # 'trial_run' : None,
            # 'feature_parameters': None,
            # 'targets' : None,
            # 'timeframe':
            #     {'start':'',
            #      'end':''},
            # 'timeframe_train' : 
            # {'start' : '',
            #  'end' : ''},
            #  'timeframe_test' : 
            # {'start' : '',
            #  'end' : ''},
            # 'train_path': None,
            # 'prediction_path': None,
            # 'results_path': None,
            # 'prediction_dataset_path': None
            # }
        self.process_settings = {
            'exclude_sensors': None}

    def run_select(self,run_id):
        self.util_parameters = self.run_log[run_id]['util_parameters']
        self.process_settings = self.run_log[run_id]['util_parameters']
        
        
    def loadLog(self,filepath='.',filename='runLog'):
        if (os.path.isfile('{}.json'.format(os.path.join(filepath,filename)))):
            with open('{}.json'.format(os.path.join(filepath,filename)), 'r') as read_file:
                self.run_log = json.load(read_file)
        
    def saveLog(self,trial_run=0,filepath='.',filename='runLog'):
        # load LOG from location, if 
        self.loadLog(filepath,filename)
        
        if trial_run not in self.run_log:
            # append parameters to COMPLETE LOG
            self.run_log[trial_run] = {'util_parameters':self.util_parameters,
                                        'process_settings':self.process_settings}
            
        else:
            # update existing LOG KEY
            self.run_log.update({trial_run:{
                'util_parameters':self.util_parameters,
                'process_settings':self.process_settings}})
            
        
        # save complete log
        with open('{}.json'.format(os.path.join(filepath,filename)), 'w') as f:
            json.dump(self.run_log, f, cls=NpEncoder)
            
    
        