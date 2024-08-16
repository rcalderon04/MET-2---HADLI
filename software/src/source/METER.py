# -*- coding: utf-8 -*-
"""
Created on Thu Jul 18 14:50:29 2024

@author: RyanCalderon
"""

class METER():
    def __init__(self):
        pass
    
    def get_emeter_data(self,emeter,pq='voltage'):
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