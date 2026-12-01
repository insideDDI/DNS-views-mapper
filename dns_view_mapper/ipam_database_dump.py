"""Single-file processing script to dump database data and store results in
CSV format for further processing."""
import datetime
import ipaddress
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from pydantic import BaseSettings, SecretStr, BaseModel
from sqlalchemy import Select, select
from sqlalchemy import create_engine
from sqlalchemy.ext.automap import automap_base
from sqlalchemy.orm import Session

import logger

logger.configure()


def yaml_config_settings_source(settings: BaseSettings) -> dict[str, Any]:
    """Load config from YAML.

    Parameters
    ----------
    settings: Class instance

    Returns
    -------
    Configuration key-value pairs
    """

    return yaml.safe_load(Path(settings.__config__.filename).read_text())


class Settings(BaseSettings):
    """Load settings."""

    username: str
    password: SecretStr
    host: str
    database: str
    export_format: str = "csv"
    export_file_prefix: str = "database-dump"

    @property
    def mysql_dsn(self):
        """Generate mysql connection string."""
        return (
            f"mysql+pymysql://{self.username}"
            f":{self.password.get_secret_value()}"
            f"@{self.host}"
            f"/{self.database}"
        )

    class Config:
        filename: str = "config.yaml"

        @classmethod
        def customise_sources(
            cls,
            init_settings,
            env_settings,
            file_secret_settings,
        ):
            return (
                yaml_config_settings_source,
                init_settings,
                file_secret_settings,
                env_settings,
            )


Base = automap_base()

settings = Settings()
engine = create_engine(settings.mysql_dsn, echo=False)
session = Session(engine)
Base.prepare(autoload_with=engine)

loc = []
dfs = []
dfs_vlan = dict()


# Step 1 - extract the main index table with plans


class Network(BaseModel):
    network: ipaddress.IPv4Network
    network_id: int
    network_address: str
    netmask: str
    masklen: int
    created: str
    modified: str
    id: str
    name: str
    description: str
    allocation: str
    category: str
    entity: str
    mpls_vpn: str = ""
    acl = ""
    table_name: str = ""
    duplicate: bool = False
    conflict: bool = False
    location_code: str = ""
    notes: str = ""


query = Select(Base.classes._tables_index)
all_plans = session.scalars(query).all()
logging.info(f"{len(all_plans)} plans")
plans_list = []
for plan in all_plans:
    if not plan.network:
        logging.warning(f"No network for {plan.__dict__}")
        continue

    try:
        netaddr = ipaddress.IPv4Network(f"{plan.network}/{plan.mask}")
        network = Network(
            network=netaddr,
            network_address=str(netaddr.network_address),
            netmask=str(netaddr.netmask),
            masklen=netaddr.prefixlen,
            network_id=int(netaddr.network_address),
            created=plan.creation_date,
            modified=plan.modification_date,
            id=plan.id,
            name=plan.description,
            description=plan.note,
            allocation=plan.category,
            category=plan.sub_category,
            entity=plan.link,
            mpls_vpn="",
            acl=plan.RW_access,
            table_name=plan.table_id,
        )
    except Exception as e:
        logging.error(f"Error processing {plan.__dict__}: {e}")
        continue
    plans_list.append(network)
logging.info(f"{len(plans_list)} plans")

plans_list.sort(key=lambda x: x.network_id)
# Iterate over all tables and extract data from plans
discarded = []
sub_plans = []
for plan in plans_list:
    # Check if the table is linked and is a container
    if "plan" in plan.table_name:
        logging.info(f"Processing {plan.table_name}")

        # Plan table results
        try:
            query = Select(Base.classes[plan.table_name])
            results = session.scalars(query).all()
        except Exception as e:
            logging.error(f"Error processing {plan.__dict__}: {e}")
            discarded.append(dict(obj=plan.__dict__, msg=e))
            continue
        for r in results:
            try:
                netaddr = ipaddress.IPv4Network(f"{r.network}/{r.mask}")
                network = Network(
                    network=netaddr,
                    network_address=str(netaddr.network_address),
                    netmask=str(netaddr.netmask),
                    masklen=netaddr.prefixlen,
                    network_id=int(netaddr.network_address),
                    created="",
                    modified="",
                    id=r.id,
                    name=r.where_used,
                    description=r.comment,
                    allocation=plan.allocation,
                    category=plan.category,
                    entity=plan.entity,
                    mpls_vpn=r.mpls_vpn,
                    acl=plan.acl,
                    table_name="",
                )
                sub_plans.append(network)
            except Exception as e:
                logging.error(f"Error processing {r.__dict__}: {e}")
                discarded.append(dict(obj=r.__dict__, msg=e))
                continue

# Concatenate and sort the results
plans_list.sort(key=lambda x: x.network_id)
sub_plans.sort(key=lambda x: x.network_id)
plans_dict = dict()
duplicates = 0
for k in plans_list:
    plans_dict[str(k.network)] = k
for s in sub_plans:
    # Identify if the network exists in the main list
    plan_cidr = str(s.network)
    if plan_cidr in plans_dict.keys():
        # Conflict detected, discard the sub-plan, save data into the main
        # entry as notes
        duplicates += 1
        for fieldname in [
            "name",
            "description",
            "allocation",
            "category",
            "entity",
            "mpls_vpn",
        ]:
            # Update empty fields
            if not plans_dict[plan_cidr].__dict__[fieldname]:
                plans_dict[plan_cidr].__dict__[fieldname] = s.__dict__[
                    fieldname
                ]
            # Append non-empty fields to notes
            elif s.__dict__[fieldname]:
                msg = s.__dict__[fieldname].replace("|", "_")
                plans_dict[plan_cidr].notes += f"{fieldname}=" f"{msg}|"
    else:
        plans_dict[str(s.network)] = s


def detect_location_code(code: str):
    query = Select(Base.classes._dc_environments).where(
        Base.classes._dc_environments.name == code
    )

    results = session.scalars(query).all()

    # query2 = Select(Base.classes._branch_environments).where(


plans_list_out = [v for k, v in plans_dict.items()]
plans_list_out.sort(key=lambda x: x.network_id)
for p in plans_list_out:
    # Expand the table name into location codes
    if p.table_name:
        if "vlan" in p.table_name:
            ind = p.table_name.split("_").index("vlan")
            p.location_code = "|".join(p.table_name.split("_")[0:ind])
        if "plan" in p.table_name:
            ind = p.table_name.split("_").index("plan")
            p.location_code = "|".join(p.table_name.split("_")[0:ind])


logging.info(f"{len(plans_list)} indexed plans")
logging.info(f"{duplicates} duplicate rows")
logging.info(f"{len(plans_list_out)} total plans")
logging.info(f"{len(discarded)} discarded plans")
with open("discarded.json", "w") as f:
    f.write(json.dumps(discarded, indent=4, sort_keys=True, default=str))

# Check for duplicates
# for i in range(1,len(plans_list) - 1):
#     if plans_list[i].network == plans_list[i - 1].network:
#         plans_list[i].duplicate = True
#         , 'acl']:
#             if plans_list[i].__dict__[fieldname]:
#                 if plans_list[i-1].__dict__[fieldname]:
#                     if plans_list[i].__dict__[fieldname] != plans_list[i - 1].__dict__[fieldname]:
#                         plans_list[i].conflict = True
#                         logging.warning(f'Conflict on {fieldname} for {plans_list[i].network}')
#                 else:
#                     # Propagate the value up a level
#                     plans_list[i - 1].__dict__[fieldname] = plans_list[i].__dict__[fieldname]
#                     logging.info(f"Reconciled {fieldname} for {plans_list[i].network}")

# filtered_plans_list = dict()
# # Resolve conflicts
# for i in range(0, len(plans_list)):
#     # Iterate over following rows with the same network id
#     j = i
#     while True:
#         # Discard duplicates in case it matches the previous row
#         if i > 0 and plans_list[i].network == plans_list[i-1].network:
#             break
#         j += 1
#         if j >= len(plans_list):
#             break
#         if plans_list[i].network_id != plans_list[j].network_id:
#             # No conflict
#             filtered_plans_list.append(plans_list[i])
#             break
#         if plans_list[j].network == plans_list[i].network:
#             for fieldname in ['name', 'description', 'allocation', 'category', 'entity', 'mpls_vpn', 'acl']:
#                 if plans_list[j].__dict__[fieldname]:
#                     if plans_list[i].__dict__[fieldname]:
#                         if plans_list[j].__dict__[fieldname] != plans_list[i].__dict__[fieldname]:
#                             plans_list[i].conflict = True
#                             logging.warning(f'Conflict on {fieldname} for {plans_list[i].network}')
#                     else:
#                         # Propagate the value up a level
#                         plans_list[i].__dict__[fieldname] = plans_list[j].__dict__[fieldname]
#                         logging.info(f"Reconciled {fieldname} for {plans_list[i].network}")


# Export to CSV using pandas
df = pd.DataFrame([r.__dict__ for r in plans_list_out])
df.sort_values(by=["network_id", "masklen"], inplace=True)

# Split


time_format = datetime.datetime.now().strftime("%Y-%m-%d-%H-%M-%S")
df.to_csv(f"{settings.database}-{time_format}.csv", index=False)
df.to_excel(f"{settings.database}-{time_format}.xlsx", index=False)


for cl in Base.classes:
    logging.info("Processing <<underscore>> tables")
    if cl.__name__.startswith("_"):
        print(cl.__name__)
        query_temp = select(cl)
        results_temp = session.scalars(query_temp).all()
        df_temp = pd.DataFrame([r.__dict__ for r in results_temp])
        if cl.__name__ == "_branchs_offices":
            df_temp.columns = df_temp.columns.str.replace(
                "name_id", "sec_name"
            )
            df_branchs_offices = df_temp
        if cl.__name__ == "_dc_environments":
            df_temp.columns = df_temp.columns.str.replace("name", "start_name")
            df_dc_environments = df_temp
        if cl.__name__ == "_branch_environments":
            df_temp.columns = df_temp.columns.str.replace("name", "start_name")
            df_branch_environments = df_temp
        if cl.__name__ == "_dc_sub_category":
            df_temp.columns = df_temp.columns.str.replace("id", "start_name")
            df_dc_sub_category = df_temp


dfs_vlan_1 = list()
dfs_vlan_2 = list()
for c in Base.classes:
    logging.info("Processing <<vlan>> tables")
    if "vlan" in c.__name__:
        # VLAN table processing
        location_code = c.__name__.split("_")
    if "vlan" in c.__name__:
        if (
            c.__name__.split("_")[0] != "vlan"
            and c.__name__.split("_")[1] == "vlan"
        ):
            query = select(c)
            # Query results
            results = session.scalars(query).all()

            df = pd.DataFrame([r.__dict__ for r in results])
            df["start_name"] = c.__name__.split("_")[0]

            df1 = df.set_index("start_name").join(
                df_branch_environments.set_index("start_name"),
                lsuffix="_caller",
                rsuffix="_other",
            )
            df1.dropna(how="all", axis=1, inplace=True)

            df1["start_name"] = c.__name__.split("_")[0]

            df1 = df1.set_index("start_name").join(
                df_dc_sub_category.set_index("start_name"),
                lsuffix="_caller",
                rsuffix="_other",
            )
            df1.dropna(how="all", axis=1, inplace=True)

            if "_sa_instance_state_caller" in df1:
                df1.drop("_sa_instance_state_caller", axis=1, inplace=True)
            if "_sa_instance_state_other" in df1:
                df1.drop("_sa_instance_state_other", axis=1, inplace=True)

            dfs_vlan_1.append(df1)

        if (
            c.__name__.split("_")[0] != "vlan"
            and c.__name__.split("_")[1] != "vlan"
        ):
            query = select(c)
            # Query results
            results = session.scalars(query).all()

            df = pd.DataFrame([r.__dict__ for r in results])
            df["start_name"] = c.__name__.split("_")[0]

            df1 = df.set_index("start_name").join(
                df_branch_environments.set_index("start_name"),
                lsuffix="_caller",
                rsuffix="_other",
            )
            df1.dropna(how="all", axis=1, inplace=True)

            df1["sec_name"] = c.__name__.split("_")[1]

            df3 = df1.set_index("sec_name").join(
                df_branchs_offices.set_index("sec_name"),
                lsuffix="_caller",
                rsuffix="_other",
            )
            df3.dropna(how="all", axis=1, inplace=True)

            df3["start_name"] = c.__name__.split("_")[1]

            df2 = df3.set_index("start_name").join(
                df_dc_sub_category.set_index("start_name"),
                lsuffix="_caller",
                rsuffix="_other",
            )
            df2.dropna(how="all", axis=1, inplace=True)

            if "_sa_instance_state_caller" in df2:
                df2.drop("_sa_instance_state_caller", axis=1, inplace=True)
            if "_sa_instance_state_other" in df2:
                df2.drop("_sa_instance_state_other", axis=1, inplace=True)

            dfs_vlan_2.append(df2)

        if c.__name__.split("_")[1] == "vlan":
            print(c.__name__)

    elif "plan" in c.__name__:
        name_list = c.__name__.split("_")
        query = select(c)
        # Query results
        results = session.scalars(query).all()

        df = pd.DataFrame([r.__dict__ for r in results])
        df["start_name"] = c.__name__.split("_")[0]

        df1 = df.set_index("start_name").join(
            df_branchs_offices.set_index("sec_name"),
            lsuffix="_caller",
            rsuffix="_other",
        )
        df1.dropna(how="all", axis=1, inplace=True)

        df1 = df.set_index("start_name").join(
            df_dc_environments.set_index("start_name"),
            lsuffix="_caller",
            rsuffix="_other",
        )
        df1.dropna(how="all", axis=1, inplace=True)

        df1 = df.set_index("start_name").join(
            df_branch_environments.set_index("start_name"),
            lsuffix="_caller",
            rsuffix="_other",
        )
        df1.dropna(how="all", axis=1, inplace=True)

        if "_sa_instance_state_caller" in df1:
            df1.drop("_sa_instance_state_caller", axis=1, inplace=True)
        if "_sa_instance_state_other" in df1:
            df1.drop("_sa_instance_state_other", axis=1, inplace=True)

        dfs.append(df1)
    else:
        print(c.__name__)

logging.info("Gathering output")
output = pd.concat(dfs_vlan_1)
output2 = pd.concat(dfs_vlan_2)
all_vlans = pd.concat(dfs_vlan_1 + dfs_vlan_2)
output3 = pd.concat(dfs)

output.to_csv(f"{settings.export_file_prefix}short.{settings.export_format}")
output2.to_csv(f"{settings.export_file_prefix}long.{settings.export_format}")
all_vlans.to_csv(
    f"{settings.export_file_prefix}all_vlan.{settings.export_format}"
)
output3.to_csv(f"{settings.export_file_prefix}plan.{settings.export_format}")
