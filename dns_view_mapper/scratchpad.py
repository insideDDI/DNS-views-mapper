import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy import select
from sqlalchemy.ext.automap import automap_base
from sqlalchemy.orm import Session

Base = automap_base()
engine = create_engine("mysql+pymysql://root:qw3rty@127.0.0.1/arrakis")
session = Session(engine)
Base.prepare(autoload_with=engine)

dfs = []
for c in Base.classes:

    if 'plan' in c.__name__:
        # print(session.query(c).count())
        query = select(c)
        # Query results
        results = session.scalars(query).all()

        df = pd.DataFrame([r.__dict__ for r in results])
        dfs.append(df)
    elif 'vlan' in c.__name__:
        pass
    else:
        print(c.__name__)


output = pd.concat(dfs)
output.to_excel('all_networks_export.xlsx')