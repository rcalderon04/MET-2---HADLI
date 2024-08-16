# -*- coding: utf-8 -*-
"""
Created on Fri May 17 16:39:25 2024

@author: RyanCalderon
"""

import warnings

# Silence ImportWarnings for the time being
with warnings.catch_warnings():
    warnings.simplefilter('ignore', category=ImportWarning)
    # from nilmtk import *
    from version import version as __version__
    from timeframe import TimeFrame
    from elecmeter import ElecMeter
    from datastore import DataStore
    from hdfdatastore import HDFDataStore
    from csvdatastore import CSVDataStore
    from tmpdatastore import TmpDataStore
    from key import Key
    from metergroup import MeterGroup
    from appliance import Appliance
    from building import Building
    from dataset import DataSet

global_meter_group = MeterGroup()
STATS_CACHE = TmpDataStore()

def setup_package():
    """Nosetests package setup function (run when tests are done).
    See http://nose.readthedocs.org/en/latest/writing_tests.html#test-packages

    - Copies the original data files to be restored after testing.
    - Sets a non-interactive backend for matplotlib (even though we don't 
    show any figures, it can import PyQt, for example).
    """
    from nilmtk.tests.testingtools import data_dir
    
    # Create backups of the data files
    from glob import glob
    from os.path import join, isdir
    import os, shutil
    
    target_paths = glob(join(data_dir(), '*.h5'))
    target_paths.append(join(data_dir(), 'random_csv'))
    
    for original_fn in target_paths:
        target_fn = original_fn + '.original'
        if isdir(original_fn):
            shutil.copytree(original_fn, target_fn)
        else:
            shutil.copyfile(original_fn, target_fn)
            
    # Use the most basic Matplotlib backend
    import matplotlib
    matplotlib.use('AGG')
    
    
def teardown_package():
    """Nosetests package teardown function (run when tests are done).
    See http://nose.readthedocs.org/en/latest/writing_tests.html#test-packages

    Closes remaining open HDF5 files to avoid warnings and resets the 
    files in data_dir to their original states.
    """
    from nilmtk.tests.testingtools import data_dir
    
    # Workaround for open .h5 files on Windows
    from tables.file import _open_files
    _open_files.close_all()

    # Restore the original copies of the data files    
    from glob import glob
    from os.path import join, isdir
    import os, shutil
    
    for original_fn in glob(join(data_dir(), '*.original')):
        target_fn = original_fn[:original_fn.rfind('.original')]
        try:
            if isdir(target_fn):
                shutil.rmtree(target_fn)
            else:
                os.remove(target_fn)
                
            os.rename(original_fn, target_fn)
            
        except:
            warnings.warn('Could not restore file or directory "{}"'.format(target_fn))