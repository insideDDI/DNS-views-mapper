import pandas as pd
from sqlalchemy import create_engine, select
from sqlalchemy.ext.automap import automap_base
from sqlalchemy.orm import Session


class DataProcessor:
    def __init__(self, db_uri):
        self.Base = automap_base()
        self.engine = create_engine(db_uri)
        self.session = Session(self.engine)
        self.Base.prepare(self.engine, reflect=True)
        self.df_branchs_offices = None
        self.df_dc_environments = None
        self.df_branch_environments = None
        self.df_dc_sub_category = None
        self.dfs_vlan = dict()
        self.dfs = []
        self.dfs_vlan_1 = []
        self.dfs_vlan_2 = []

    def process_data(self):
        for cl in self.Base.classes:
            if cl.__name__.startswith("_"):
                print(cl.__name__)
                query_temp = select(cl)
                results_temp = self.session.execute(
                        query_temp).scalars().all()
                df_temp = pd.DataFrame([r.__dict__ for r in results_temp])
                if cl.__name__ == '_branchs_offices':
                    df_temp.columns = \
                            df_temp.columns.str.replace('name_id', 'sec_name')
                    self.df_branchs_offices = df_temp
                if cl.__name__ == '_dc_environments':
                    df_temp.columns = \
                            df_temp.columns.str.replace('name', 'start_name')
                    self.df_dc_environments = df_temp
                if cl.__name__ == '_branch_environments':
                    df_temp.columns = \
                            df_temp.columns.str.replace('name', 'start_name')
                    self.df_branch_environments = df_temp
                if cl.__name__ == '_dc_sub_category':
                    df_temp.columns = \
                            df_temp.columns.str.replace('id', 'start_name')
                    self.df_dc_sub_category = df_temp
                print(df_temp)

        for c in self.Base.classes:
            if 'vlan' in c.__name__:
                if c.__name__.split("_")[0] != 'vlan' and \
                        c.__name__.split("_")[1] == 'vlan':
                    query = select(c)
                    results = self.session.scalars(query).all()
                    df = pd.DataFrame([r.__dict__ for r in results])
                    df['start_name'] = c.__name__.split('_')[0]
                    df1 = df.set_index('start_name').join(
                            self.df_branch_environments.set_index(
                                'start_name'),
                            lsuffix='_caller',
                            rsuffix='_other')
                    df1.dropna(how='all', axis=1, inplace=True)
                    df1['start_name'] = c.__name__.split('_')[0]
                    df1 = df1.set_index('start_name').join(
                            self.df_dc_sub_category.set_index('start_name'),
                            lsuffix='_caller',
                            rsuffix='_other')
                    df1.dropna(how='all', axis=1, inplace=True)
                    if '_sa_instance_state_caller' in df1:
                        df1.drop(
                                '_sa_instance_state_caller',
                                axis=1,
                                inplace=True)
                    if '_sa_instance_state_other' in df1:
                        df1.drop(
                            '_sa_instance_state_other',
                            axis=1,
                            inplace=True)
                    print(df1)
                    self.dfs_vlan_1.append(df1)

                if c.__name__.split("_")[0] != 'vlan' and \
                        c.__name__.split("_")[1] != 'vlan':
                    query = select(c)
                    # Query results
                    results = self.session.scalars(query).all()

                    df = pd.DataFrame([r.__dict__ for r in results])
                    df['start_name'] = c.__name__.split('_')[0]

                    df1 = df.set_index('start_name').join(
                            self.df_branch_environments.set_index(
                                'start_name'),
                            lsuffix='_caller',
                            rsuffix='_other')
                    df1.dropna(how='all', axis=1, inplace=True)
                    df1['sec_name'] = c.__name__.split('_')[1]

                    df3 = df1.set_index('sec_name').join(
                            self.df_branchs_offices.set_index('sec_name'),
                            lsuffix='_caller',
                            rsuffix='_other')
                    df3.dropna(how='all', axis=1, inplace=True)

                    df3['start_name'] = c.__name__.split('_')[1]

                    df2 = df3.set_index('start_name').join(
                            self.df_dc_sub_category.set_index('start_name'),
                            lsuffix='_caller',
                            rsuffix='_other')
                    df2.dropna(how='all', axis=1, inplace=True)

                    if '_sa_instance_state_caller' in df2:
                        df2.drop(
                            '_sa_instance_state_caller',
                            axis=1,
                            inplace=True)
                    if '_sa_instance_state_other' in df2:
                        df2.drop(
                                '_sa_instance_state_other',
                                axis=1,
                                inplace=True)
                    print(df2)
                    self.dfs_vlan_2.append(df2)

                if c.__name__.split("_")[1] == 'vlan':
                    print(c.__name__)

            if 'plan' in c.__name__:
                query = select(c)
                # Query results
                results = self.session.execute(query).scalars().all()
                df = pd.DataFrame([r.__dict__ for r in results])
                df['start_name'] = c.__name__.split('_')[0]

                df1 = df.set_index('start_name').join(
                        self.df_branchs_offices.set_index('sec_name'),
                        lsuffix='_caller',
                        rsuffix='_other')
                df1.dropna(how='all', axis=1, inplace=True)

                df1 = df.set_index('start_name').join(
                        self.df_dc_environments.set_index('start_name'),
                        lsuffix='_caller',
                        rsuffix='_other')
                df1.dropna(how='all', axis=1, inplace=True)

                df1 = df.set_index('start_name').join(
                        self.df_branch_environments.set_index('start_name'),
                        lsuffix='_caller',
                        rsuffix='_other')
                df1.dropna(how='all', axis=1, inplace=True)

                if '_sa_instance_state_caller' in df1:
                    df1.drop('_sa_instance_state_caller', axis=1, inplace=True)
                if '_sa_instance_state_other' in df1:
                    df1.drop('_sa_instance_state_other', axis=1, inplace=True)
                print(df1)
                self.dfs.append(df1)
            else:
                print(c.__name__)

        output = pd.concat(self.dfs_vlan_1)
        output2 = pd.concat(self.dfs_vlan_2)
        output3 = pd.concat(self.dfs)
        output.to_excel('all_vlans_short_export.xlsx')
        output2.to_excel('all_vlans_long_export.xlsx')
        output3.to_excel('all_plan_export.xlsx')


db_uri = 'mysql+pymysql://root:password@localhost/arrakis'
processor = DataProcessor(db_uri)
processor.process_data()
