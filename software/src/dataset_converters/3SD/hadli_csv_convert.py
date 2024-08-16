# -*- coding: utf-8 -*-
"""
Created on Fri May  3 15:52:33 2024

@author: RyanCalderon
"""
import os
import pandas as pd
import tempfile
import shutil
from distutils.dir_util import copy_tree
import yaml
from utils import *
from convert_yaml_to_hdf5 import convert_yaml_to_hdf5
import key as dataKey

import matplotlib.pyplot as plt
get_ipython().run_line_magic('matplotlib', 'qt')

'''
Convert HADLI data extracts (per extract_definition.doc) into NILM-TK compatiable
HDF5 dataset. 
Dataset is taxonomy and hierarchy aware allowing for use with NILM-TK libraries 
and custom libraries for data processing

Requires:
    /metadata/ : <dataset.yaml and meter_devices.yaml>
    
OUTPUTS:
    ../../../../data_3sd/hadli_dataset.h5
    ../../../../data_3sd/processed/taxonomy_mapping.csv
    /metadata/building<x>.yaml are dynamic
'''

tz_lookup = {'Kenya':'Africa/Nairobi',
             'Malawi':'Africa/Maputo',
             'Tanzania':'Africa/Nairobi',
             'Nigeria':'Africa/Lagos'}

physical_mapping = {'CurrentMonitor': {
                        'level_names' : ['physical_quantity', 'type'],
                        'physical_quantity' : [['current'],
                                         ['active','max','min']],
                        'labels' : [[0,0,0],[0,1,2]]
                    },
                    'VoltageMonitor': {
                        'level_names' : ['physical_quantity', 'type'],
                        'physical_quantity' : [['voltage'],
                                         ['active']],
                        'labels' : [[0],[0]]
                    }}

# columns to KEEP from EXTRACTS (RAW FILES)
COL_MAPPING = {
    "Avg Current",
    'Max Current',
    'Min Current',
    'SensorID',
    'Value'
    }

def move_tmp_files(src,dst):
    copy_tree(src, dst)
    # src_path = os.path.abspath(src)
    # for f in os.listdir(src_path):
    #     if re.search('^building', f):
    # shutil.copyfile(src, dst)
    
def create_tmp_metadata_dir():
    """
    Create an OS-aware temporary metadata directory.
    dataset.yaml and meter_devices.yaml are static metadata contained by NILMTK.
    building<x>.yaml are dynamic, however and must be procedurally generated.

    Returns
    -------
    str
        Path to the temporary metadata directory.
    """
    nilmtk_static_metadata = os.path.join(
            get_module_directory(), 'metadata')
    tmp_dir = tempfile.mkdtemp()
    metadata_dir = os.path.join(tmp_dir, "metadata")
    shutil.copytree(nilmtk_static_metadata, metadata_dir)
    print("Using temporary dir for metadata:", metadata_dir)
    # Clear dynamic metadata (if any)
    for f in os.listdir(metadata_dir):
        if re.search('^building', f):
            os.remove(os.path.join(metadata_dir, f))

    return metadata_dir


def load_hadli_metadata(csv_metadata_path):
    return pd.read_csv(csv_metadata_path)

def create_nilmtk_metadata(building_id,hadli_metadata):
    """
    Create metadata for a single building based on the nilm_metadata format.

    Parameters
    ----------
    building_id: int
        Dataport identifier for the building ("dataid" field).
    hadli_metadata: pandas.DataFrame
        Output of `load_hadli_metadata`. Handy, isn't it?
    """

    building_meta = {'instance': int(building_id),
                     'location': int(building_id),
                     'elec_meters':{},
                     'geo_location': {
                         'country': hadli_metadata.loc[hadli_metadata['LocationID']==building_id]['Country'].unique()[0]}}
    newLoc = hadli_metadata.loc[hadli_metadata['LocationID'] == building_id]
    for idx,row in newLoc.iterrows():
        
        eMeter = {int(row['SensorID']): {
                          'device_model': str(row['SensorType']),
                          'data_location': 'meter{}/hadli_eData.h5'.format(str(row['SensorID'])),
                          'submeter_of': 0
                          }
                      }
        
        building_meta['elec_meters'].update(eMeter)
    
    return building_meta

        
    
def save_building_yaml(building_meta, metadata_dir='./metadata'):
    b_name = "building{:d}.yaml".format(building_meta["instance"])
    yml_filename = os.path.join(metadata_dir, b_name)
    with open(yml_filename, "w") as yml_file:
        yml_file.write(yaml.dump(building_meta))

def write_meter_data(hdf_store, b_id, b_data, nilmtk_metadata):
    """
    Write meter data and generate meter and appliance data from a measurement
    matrix.

    Note:   pandas.HDFStore.put is not thread-safe.
            (see https://pandas.pydata.org/pandas-docs/stable/user_guide/io.html#caveats)
            Parallel implementation should include a single writer process.

    Parameters
    ----------
    hdf_store: pandas.HDFStore
        HDF file descriptor.
        Opening and closing the descriptor is left to the caller function.
    b_id: int
        Dataport building identifier ("dataid" field).
    b_data: pandas.DataFrame
        Matrix of measurements indexed by timestamp with column-wise meter data.
    nilmtk_metadata: collections.OrderedDict
        Already initialized dictionary to store NILM metadata associated with
        buildings, meters and appliances.
        This variable is changed by the present function!
    """
    if "instance" in nilmtk_metadata[b_id]:
        nilmtk_b_id = nilmtk_metadata[b_id]["instance"]
    else:
        nilmtk_b_id = tuple(nilmtk_metadata).index(b_id) + 1
        nilmtk_metadata[b_id]["instance"] = nilmtk_b_id


    for m_id in b_data['SensorID'].unique():
        key = dataKey.Key(building=int(nilmtk_b_id),meter=int(m_id))
        msg = "\tWriting {}".format(str(key))
        print(msg, end='\r')
        
        # input data
        m_data = b_data.loc[b_data['SensorID'] == m_id]
        device_model = nilmtk_metadata[b_id]['elec_meters'][m_id]['device_model']
        label_params = physical_mapping[device_model]
        
        if device_model == 'CurrentMonitor':
            # generate Dataframe topology
            idx = pd.MultiIndex(levels=label_params['physical_quantity'],codes=label_params['labels'])
            df = pd.DataFrame(columns=idx)
            
            df.columns.set_names(label_params['level_names'],inplace=True)
            
            df['current','active'] = m_data['Avg Current']
            df['current','max'] = m_data['Max Current']
            df['current','min'] = m_data['Min Current']
        
        if device_model == 'VoltageMonitor':
            # generate Dataframe topology
            idx = pd.MultiIndex(levels=label_params['physical_quantity'],codes=label_params['labels'])
            df = pd.DataFrame(columns=idx)
            
            df.columns.set_names(label_params['level_names'],inplace=True)

            df['voltage','active'] = m_data['Value']
        
        # rename INDEX to Time
        df.index.names = ['Time']
        
        hdf_store.put(str(key), df, format="table", append=True)
        hdf_store.flush()
    
        
        # Meter & appliance metadata
        # if meter == 'use':
        #     meter_metadata = { "device_model": "eGauge", "site_meter": True }
        # else:
        #     meter_metadata = { "device_model": "eGauge", "submeter_of": 0 }
        #     app_metadata = { "original_name": meter, "meters": [ m_id + 1, ] }
        #     app_metadata.update(COL_MAPPING[meter])
        #     app_id = 1
        #     app_type = app_metadata["type"]
        #     for other in nilmtk_metadata[b_id]["appliances"]:
        #         if other["type"] == app_type:
        #             app_id += 1

        #     app_metadata["instance"] = app_id
        #     nilmtk_metadata[b_id]["appliances"].append(app_metadata)

        # nilmtk_metadata[b_id]["elec_meters"][m_id + 1] = meter_metadata
        # print("\t" + " " * len(msg), end='\r')

    print("\tWriting done.")
    
def preprocess_chunk(chunk_data, b_metadata):
    """
    Clean a chunk of data coming from a HADLI CSV.
    Drop NaN columns and all columns that are not in the COL_MAPPING variable.

    Parameters
    ----------
    chunk_data: pandas.DataFrame
        Matrix of readings with one appliance per column and the "grid" column
        for the total consumption and production of the building.
    b_metadata: dict
        Building metdata, compatible with nilmtk_metadata.
        This variable is modified by the present function.

    Returns
    -------
    pandas.DataFrame
        Matrix of the reading in Watts with a new column "use" replacing the
        "grid" and "solar" ones.
    """
    cleaned = chunk_data.dropna(axis=1, how="all")
    cols_to_drop = [ c for c in cleaned.columns if c not in COL_MAPPING ]
    cleaned = cleaned.drop(axis=1, labels=cols_to_drop)
    if "solar" in cleaned.columns or "solar2" in cleaned.columns:
        gen = pd.Series(data=np.zeros(cleaned["grid"].shape), index=cleaned.index)
        b_metadata["energy_improvements"] = [ "photovoltaics" ]

        if "solar" in cleaned.columns:
            gen += cleaned["solar"]
            cleaned.drop("solar", axis=1, inplace=True)

        if "solar2" in cleaned.columns:
            gen += cleaned["solar2"]
            cleaned.drop("solar2", axis=1, inplace=True)

        use = cleaned["grid"] + gen
        use.name = "use"
        cleaned = cleaned.join(use)
        cleaned.drop("grid", axis=1, inplace=True)
    else:
        cleaned.rename(columns={ "grid": "use" }, inplace=True)

    return cleaned

def extract_building_data(csv_filename, b_id, b_metadata, chunksize, csv_b_cache):
    """
    Extract and clean the data from a single CSV file for a single building.

    Parameters
    ----------
    csv_filename: str
        Path to a single Dataport CSV data file.
    b_id: int
        Dataport building identifier ("dataid" field).
    b_metadata: dict
        Building metdata, compatible with nilmtk_metadata.
        This variable is modified by the present function.
    chunksize: int
        Number of CSV rows to load in memory for processing.
    csv_b_cache: dict of set
        Cache of the unique buildings per CSV file.

    Returns
    -------
    pandas.DataFrame
        A matrix of measurement indexed with increasing timestamp and with each
        meter as a column.
    """
    csv_data_gen = pd.read_csv(
            csv_filename,
            engine="c", chunksize=chunksize,
            index_col=[ "MessageDate" ]
    )
    b_isnew = True
    b_data = pd.DataFrame()
    csv_isnew = csv_filename not in csv_b_cache
    if csv_isnew:
        csv_b_cache[csv_filename] = set()

    for i, csv_chunk in enumerate(csv_data_gen):
        # Update cache if needed.
        b_list = set(csv_chunk["LocationID"].values)
        if csv_isnew:
            csv_b_cache[csv_filename].update(b_list)

        msg = "\tChunk {}, extracting...".format(i)
        if b_id in b_list:
            if b_isnew:
                print("Building {} found in {}!".format(b_id, csv_filename))
                b_isnew = False

            print(msg, end='\r')
            
            b_chunk = csv_chunk.loc[csv_chunk.LocationID.eq(b_id)].copy()
            # b_chunk.index = pd.to_datetime(b_chunk.index, infer_datetime_format=True)
            b_chunk.index = pd.to_datetime(b_chunk.index, format='%m/%d/%Y %H:%M:%S')
            # 'mm/dd/YYYY HH:MM:SS'
            
            # make TZ aware
            b_chunk.index = b_chunk.index.tz_localize(tz_lookup[b_chunk['Country'].values[0]]).tz_convert('UTC')
            
            # b_chunk = b_chunk.tz_convert(DATABASE_TZ)
            b_chunk = preprocess_chunk(b_chunk, b_metadata)
            
            if b_data.empty:
                b_data = b_chunk
            else:
                b_data = b_data.append(b_chunk)

    print("\t" + " " * len(msg), end='\r')
    if not b_data.empty:
        msg = "\tSorting data..."
        print(msg, end='\r')
        # mergesort is 30% faster than quicksort in this case.
        b_data.sort_index(kind="mergesort", inplace=True)

    print("\t" + " " * len(msg), end='\r')
    return b_data


def convert_hadli(csv_filenames, metadata_path, hdf_filename, chunksize=1e6):
    """
    Sequentially convert HADLI data and metadata to a NILMTK-compatible HDF
    file.
    All CSV files given as input will be converted in a single HDF file.
    This function uses a cache to speed up the loading.
    Expect the first pass to be slow, as the cache is not yet effective.
    The convertion of the data from Austin and New York lasts one day.

    Note:   It would have been more computationally efficient to load each CSV
            file once and convert its data.
            However, the CSV rows are not sorted by increasing timestamp.
            Besides, the CSV are too big to fit in memory.
            Filenames follow a chronological order, though.
            Conclusion: we have to load the CSV files as many times as there
            are buildings.

    Parameters
    ----------
    csv_filenames: list of str
        Array of path to the HALDI CSV data files to include in the dataset.
    metadata_path: str
        Path to the HADLI "metadata.csv" containing the building info.
    hdf_filename: str
        Path of the HDF dataset file that will be created.
    chunksize: int
        Number of CSV rows to load in memory for processing.
        Adapt according to the available memory.
        Defaults to 1 million rows.
    """
    csv_filenames.sort()
    csv_building_cache = {} # cache of the building list per file to speed up the search
    store = pd.HDFStore(hdf_filename, "w", complevel=9, complib="zlib")
    metadata_dir = create_tmp_metadata_dir()
    
    nilmtk_metadata = OrderedDict()
    
    hadli_tax = load_hadli_metadata(metadata_path)

    dataids = [ int(i) for i in hadli_tax["LocationID"].unique() ]
    for b_id in dataids:
        
        b_meta = create_nilmtk_metadata(b_id,hadli_tax)
        b_data = pd.DataFrame()
        for csv_file in csv_filenames:
            print("Looking for building {}".format(b_id), end='\r')
            if csv_file not in csv_building_cache or b_id in csv_building_cache[csv_file]:
                csv_b_data = extract_building_data(
                         csv_file, b_id, b_meta, chunksize, csv_building_cache)
                b_data = pd.concat([b_data,csv_b_data])
    
        if not b_data.empty:
            b_data.sort_index(inplace=True)
            nilmtk_metadata[b_id] = b_meta
            write_meter_data(store, b_id, b_data, nilmtk_metadata)
                
        
        # save in loop because previous functions can augment metadata file
        save_building_yaml(nilmtk_metadata[b_id], metadata_dir = metadata_dir)
                        
    store.close()
    
    convert_yaml_to_hdf5(metadata_dir, hdf_filename)
    
    move_tmp_files(metadata_dir,'./metadata')
    
    

def find_csv_filenames( path_to_dir, suffix=".csv" ):
    '''
    helper function to find CSV file types

    Parameters
    ----------
    path_to_dir : STRING
        OS correct full path to directory of interest
    suffix : STRING, optional
        DESCRIPTION. The default is ".csv".

    Returns
    -------
    list
        list of files [STRING] matching suffix in path_to_dir

    '''
    filenames = os.listdir(path_to_dir)
    return [ os.path.join(os.path.abspath(path_to_dir),filename) for filename in filenames if filename.endswith( suffix ) ]

def taxonomy_plots(extract_path):
    '''
    helper function for plotting Taxonomy matrix

    Parameters
    ----------
    extract_path : TYPE
        DESCRIPTION.

    Returns
    -------
    df : TYPE
        DESCRIPTION.

    '''
    df = pd.read_csv(extract_path)
    
    f, ax = plt.subplots(1,3)

    h_axes = df['count'].hist(ax=ax[0],bins=25,legend=True)
    h_axes.set_ylabel('observation [count]')
    h_axes.set_xlabel('observation [bin]')
    
    df = df.sort_values(by=['count'])
    df['pdf'] = df['count'] / sum(df['count'])
    
    df['cdf'] = df['pdf'].cumsum()
    
    df.plot(x='count',y=['pdf','cdf'],legend=True,grid=True,ax=ax[1])
    
    df.boxplot(column=['count'],vert=False,ax=ax[2])
    
    return df
    
    
def convert_extracts(extract_path):
    '''
    Generates TAXONOMY dataset and plots specific to HADLI data architecture
    Requires: 
        extract_path + "/utilization/extracts"
        extract_path + "/voltage_monitor/extracts"

    Output:
        extract_path + "/processed/taxonomy_mapping.csv"
        
    Parameters
    ----------
    extract_path : [STRING]
        OS path to TOP FOLDER of file architecture

    Returns
    -------
    TYPE
        Figure Handle to TAXONOMY PLOTS

    '''
    
    tax_file = extract_path + 'processed/taxonomy_mapping.csv'
    # new run, delete file 
    if (os.path.exists(tax_file) and os.path.isfile(tax_file)): 
        os.remove(tax_file) 

    extract_types = ['utilization','voltage_monitor']
    
    fpath = extract_path + 'utilization/extracts/'
    allfileDF = pd.DataFrame()

    for extract_file in find_csv_filenames(os.path.abspath(fpath)):
        
        df = pd.read_csv(extract_file)
        allfileDF = pd.concat([allfileDF,df],ignore_index=True)
        
    masterDF = allfileDF.groupby(['Country','LocationID','GatewayID','SensorID']).size().reset_index().rename(columns={0:'count'})
    masterDF['SensorType'] = 'CurrentMonitor'
    masterDF.to_csv(tax_file,mode='w+')
        

    fpath = extract_path + 'voltage_monitor/extracts/'
    allfileDF = pd.DataFrame()

    for extract_file in find_csv_filenames(fpath):
        
        df = pd.read_csv(extract_file)
        allfileDF = pd.concat([allfileDF,df],ignore_index=True)
        
    masterDF = allfileDF.groupby(['Country','LocationID','GatewayID','SensorID']).size().reset_index().rename(columns={0:'count'})
    masterDF['SensorType'] = 'VoltageMonitor'
    masterDF.to_csv(tax_file,mode='a+',header=False)
    
    return taxonomy_plots(tax_file)
    
    
    
    
#%%
if __name__ == "__main__":
    meta_path = '../../../../data_3sd/'
    data_path = meta_path
    
    # create taxonomy meta information
    df = convert_extracts(meta_path)
    
    # point to RAW DATA FILES
    csvs = find_csv_filenames('../../../../data_3sd/utilization/extracts/')
    csvs.extend(find_csv_filenames('../../../../data_3sd/voltage_monitor/extracts/'))
    
    processed_files = find_csv_filenames(meta_path + 'processed/')
    
    tax_path = [processed_files for processed_files in processed_files if 'taxonomy' in processed_files][0]
    
    # convert RAW DATA to hd5 format
    convert_hadli(csvs, tax_path, meta_path + "hadli_dataset.h5", 3e6)
