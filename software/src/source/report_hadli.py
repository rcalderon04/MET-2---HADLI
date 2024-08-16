# -*- coding: utf-8 -*-
"""
Created on Fri Aug  9 08:58:47 2024

@author: RyanCalderon
"""

import pandas as pd
import os
import runlog
processed_path = os.path.abspath('../../../data_3sd/processed/')

# here for future use, will increment RUN key and save parameters
run_select = 0
log = runLog()
log.loadLog(filepath = processed_path)
log.run_select(str(run_select))
#%%

if os.path.exists(log.util_parameters['processed_path'] + '/segment.csv'):
    try:
        intersection_seg = pd.read_csv(log.util_parameters['processed_path'] + '/segment.csv')
        prev_seg = pd.read_csv(log.util_parameters['processed_path'] + '/prev_segment.csv')
        transition_value = pd.read_csv(log.util_parameters['processed_path'] + '/transition_value.csv')
        intersection_info = pd.read_csv(log.util_parameters['processed_path'] + '/event_intersection.csv')
        voltage_windows = pd.read_csv(log.util_parameters['processed_path'] + '/voltage_windows.csv')
    except OSError:
        pass

#%%

on_off_events = intersection_info.loc[intersection_info['event_transition_label'] == 'ON-OFF']

for monitor in on_off_events['CurrentMonitor'].unique():
    
    for events in on_off_events.loc[on_off_events['CurrentMonitor'] == monitor]
        events['']
    
    
    
    df = pd.merge(transition_value,events,how='inner', left_on='id',right_on='UUID')

    dd = pd.merge(df,voltage_windows,how='inner',left_on='voltage_event_id',right_on='id')

    for items in dd.iterrows():
        seg_df = intersection_seg.loc[intersection_seg['id'] == items['UUID']]
        