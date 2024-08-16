# -*- coding: utf-8 -*-
"""
Created on Fri May 17 15:04:03 2024

@author: RyanCalderon
"""

import sys
if '../libraries-tk' not in sys.path:
    sys.path.insert(0, "../libraries-tk")
    
import nilmtk
from dataset import DataSet
from metergroup import MeterGroup
from timeframe import TimeFrame
# from utils import runLog
from runlog import runLog
import os
import datetime
# import pytz
import pandas as pd
import numpy as np
import seaborn as sns
import matplotlib.pyplot as plt

from BUILDING import BUILDING
from HADLI import HADLI

import collections.abc

'''
Process Hadli dataset (HDF)
- requires hadli_dataset.h5 exsits
- requires folder structure defined in file_structure_definition.xlsx


'''

#%% Helper functions. For use when not using OBJECTS


def update(d, u):
    for k, v in u.items():
        if isinstance(v, collections.abc.Mapping):
            d[k] = update(d.get(k, {}), v)
        else:
            d[k] = v
    return d


def traverse(o, tree_types=(list, tuple)):
    if isinstance(o, tree_types):
        for value in o:
            for subvalue in traverse(value, tree_types):
                yield subvalue
    else:
        yield o
        
def find_meter_with_physical_quantity(dataset, pq='voltage'):
    '''
    Parameters
    ----------
    dataset : DataSet object or MeterGroup object
    pq : STRING, optional, physical_quantity to query
        DESCRIPTION. The default is 'voltage'.

    Returns
    -------
    vm_instance : LIST
        List of elecmeter instances found in dataset that contain physical quantity (pq)
    '''
    vm_instance = []
  
    
    if isinstance(dataset,DataSet):
        ob = dataset.elecs()
        for items in traverse([elec.meters for elec in dataset.elecs()]):
            if items._physical_quantity_to_columns(pq):
                vm_instance.append(items)
                
    if isinstance(dataset,MeterGroup):
        ob = dataset.all_meters()
        
        for items in traverse([elec for elec in dataset.all_meters()]):
            if items._physical_quantity_to_columns(pq):
                vm_instance.append(items)
                
    return vm_instance


def get_emeter_data(emeter,pq='voltage'):
    '''
    Parameters
    ----------
    emeter : elecmeter 
        DESCRIPTION.
    pq : STRING, optional, physical_quantity to query
        DESCRIPTION. The default is 'voltage'.

    Returns
    -------
    pandas.dataframe
        index datetime64[s].

    '''
    return emeter.series_all_data(physical_quantity=pq)


def example_plots(df):
    df.plot()
    df.plot(style='k.')
    df.plot(kind='kde')
    pd.plotting.lag_plot(df)
    
    df.hist(bins=200)
    
    fig, axes = plt.subplots()
    sns.violinplot(data=df, ax = axes)
    plt.show()

    
def timeseries_plots(df):
    fig, axes = plt.subplots()
    df.plot(ax=axes)
    
    plt.show()  
    fig, axes = plt.subplots()
    df.plot(style='k.',ax=axes)
    
    plt.show()  
    fig, axes = plt.subplots()
    df.plot(kind='kde',ax=axes)
    plt.show()  
    
    fig, axes = plt.subplots()
    pd.plotting.lag_plot(df,ax=axes)
    plt.show()  
    
    fig, axes = plt.subplots()
    sns.violinplot(data=df, ax = axes)
    plt.show()


def create_dropout_df(dataset,exclude_sensors=[]):
    dropout_dict = {}
    voltage_meters = find_meter_with_physical_quantity(dataset,pq='voltage')
    for meter in voltage_meters:
        if meter.instance() in exclude_sensors:
            continue
        dropout_dict.update({meter.key : {
                             'dropout_rate': meter.dropout_rate(ignore_gaps=False),
                             'building' : int(meter.building()),
                             'instance' : int(meter.instance())}})
        
    current_meters = find_meter_with_physical_quantity(test,pq='current')
    for meter in current_meters:
        if meter.instance() in exclude_sensors:
            continue
        dropout_dict.update({meter.key : {
                             'dropout_rate': meter.dropout_rate(ignore_gaps=False),
                             'building' : int(meter.building()),
                             'instance' : int(meter.instance())}})
    
    return pd.DataFrame.from_dict(dropout_dict).transpose()

def load_taxonomy(fpath):
    return pd.read_csv(fpath + '/taxonomy_mapping.csv')
    
def dual_plot(y1_data,y2_data,labels=[None,None]):
    
    fig, ax1 = plt.subplots()
    color = 'tab:blue'
    ax1.set_xlabel('Date')
    ax1.set_ylabel(labels[0], color=color)
    ax1.plot(y1_data, color=color)
    ax1.tick_params(axis='y', labelcolor=color)
    ax2 = ax1.twinx()  # instantiate a second Axes that shares the same x-axis
    
    color = 'tab:red'
    ax2.set_ylabel(labels[1], color=color)  # we already handled the x-label with ax1
    ax2.plot(y2_data, color=color)
    ax2.tick_params(axis='y', labelcolor=color)
    
    fig.tight_layout()  # otherwise the right y-label is slightly clipped
    ax1.tick_params(axis='x', labelrotation=45)
    plt.show()
    return fig

#%%
runSelect=1

processed_path = os.path.abspath('../../../data_3sd/processed/')
log = runLog()
log.loadLog(filepath = processed_path)
# try:
#     log.util_parameters = log.run_log[runSelect]
# except:
#     raise NotImplementedError()

#TODO: Move all data paths to LOG    
log.util_parameters['data_path'] = os.path.abspath('../../../data_3sd/hadli_dataset.h5')

log.util_parameters['processed_path'] = processed_path

log.util_parameters['voltage_cdf_path'] = os.path.join(log.util_parameters['processed_path'], 'voltage_time_weighted_cdf.csv')
log.util_parameters['current_cdf_path'] = os.path.join(log.util_parameters['processed_path'], 'current_time_weighted_cdf.csv')


# set timeframes for processing. Update to include latest data
start_date = pd.Timestamp('01/01/2024',tz='UTC')
end_date = pd.Timestamp('6/1/2024',tz='UTC')

log.util_parameters['timeframe']['end'] = end_date.tz_convert('UTC')
log.util_parameters['timeframe']['start'] = start_date.tz_convert('UTC')

# exclude sensors.
log.process_settings['exclude_sensors'] = [655388]



#%% Hadli process step

# create HADLI object, loads dataset
hadli = HADLI(log)

# generates voltage quality windows
# saves voltage_windows.csv
hadli.find_voltage_event_windows()

# process intersections
hadli.find_monitor_intersections()

# align data into correct format
# saves monitor intersection dataset
monitor_intersections = hadli.monitor_intersections

# save data
hadli.write_pickle(monitor_intersections)

# after processing, write log
log.saveLog(filepath=log.util_parameters['processed_path'])




#%% load dataset

# required when using NILM-TK libraries
test = DataSet(log.util_parameters['data_path'])

# define dataset WINDOW
test.set_window(start=log.util_parameters['timeframe']['start'],end=log.util_parameters['timeframe']['end'] ) 

#%%
# load TAXONOMY
tax = load_taxonomy(log.util_parameters['processed_path'])

# building_ids = list(test.buildings.keys())

# elec = test.buildings[62065].elec
# m62065 = elec[654780]
#%% DROPOUT RATE 

#TODO: move into HADLI libraries

# generate DROPOUT RATE
dropoutdf = create_dropout_df(test, exclude_sensors = log.process_settings['exclude_sensors'])

# JOIN 
df = pd.merge(dropoutdf,tax,left_on='instance',right_on='SensorID')

# group by 
df_c = df.groupby(['Country'])['dropout_rate'].describe()
df_b = df.groupby(['Country','building'])['dropout_rate'].describe()
df_s = df.groupby(['SensorType'])['dropout_rate'].describe()

# save
dropoutdf.to_csv(log.util_parameters['processed_path'] + '\dropout_rate.csv')
df_c.to_csv(log.util_parameters['processed_path'] + '\dropout_rate_country.csv')
df_b.to_csv(log.util_parameters['processed_path'] + '\dropout_rate_building.csv')
df_s.to_csv(log.util_parameters['processed_path'] + '\dropout_rate_sensor.csv')

# plot
hist_ax = dropoutdf.dropout_rate.hist(bins=50)
hist_ax.set_ylabel('count')
hist_ax.set_xlabel('dropout rate')
hist_ax.get_figure().savefig(log.util_parameters['processed_path'] + '\dropout_rate.png')


# colList = test.store._column_names(log.util_parameters['key'])
# colParameter = colList[:log.util_parameters['feature_dim']]
# colTargets = colList[-(len(colList) - log.util_parameters['feature_dim']):]

