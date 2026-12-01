"""Export to Excel"""

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Query
from pathlib import Path
import pandas as pd
from models import session, DnsServer, IPAddress, DnsView, Zone, ZoneIPAddress


class ExcelWrapper:
    """Excel Wrapper."""

    def __init__(self, server_id: int):
        """Initialize."""
        self.server_id = server_id
        self.db = session

    def export(self) -> pd.DataFrame:
        """Export to Excel."""
        query = (
            select(
                DnsServer.name,
                DnsView.name,
                Zone.name,
                Zone.zone_type,
                ZoneIPAddress.address,
                ZoneIPAddress.type,
            )
            .join(
                DnsView,
                DnsServer.id == DnsView.server_id,
                isouter=False,
            )
            # .join(
            #     IPAddress,
            #     IPAddress.server_id == DnsServer.id,
            #     isouter=False,
            # )
            .join(
                Zone,
                Zone.dns_view_id == DnsView.id,
                isouter=False,
            )
            .join(
                ZoneIPAddress,
                ZoneIPAddress.zone_id == Zone.id,
                isouter=False,
            )
            .filter(DnsServer.id == self.server_id)
        )

        results = self.db.execute(query)
        # output = []
        # for row in results:
        #     # Flatten the row into columns
        #     output.append(
        #         {
        #             **row[0].__dict__,
        #             **row[1].__dict__,
        #             **row[2].__dict__,
        #             **row[3].__dict__,
        #         }
        #     )
        #     print(output[-1])
        return pd.DataFrame.from_records(
            results,
            columns=[
                "DnsServer.name",
                "DnsView.name",
                "Zone.name",
                "Zone.zone_type",
                "ZoneIPAddress.address",
                "ZoneIPAddress.type",
            ],
        )

    def zones_forwarders(self):
        """Export DNS zones and forwarders.

        Export all zones from excel with the conditions:
        - Master servers for each zone
          - Exclude subzones if the parent zone is already present on the
          same server
        - Forwarders for each zone if master server is not present
        """
        query = (
            select(
                DnsServer.name,
                DnsView.name,
                Zone.name,
                Zone.zone_type,
                ZoneIPAddress.address,
                ZoneIPAddress.type,
            )
            .join(
                DnsView,
                DnsServer.id == DnsView.server_id,
                isouter=False,
            )
            .join(
                Zone,
                Zone.dns_view_id == DnsView.id,
                isouter=False,
            )
            .join(
                ZoneIPAddress,
                ZoneIPAddress.zone_id == Zone.id,
                isouter=False,
            )
        )
        results = self.db.execute(query)
        return pd.DataFrame.from_records(
            results,
            columns=[
                "DnsServer.name",
                "DnsView.name",
                "Zone.name",
                "Zone.zone_type",
                "ZoneIPAddress.address",
                "ZoneIPAddress.type",
            ],
        )


def main():
    """Main."""
    output_dir = Path("output")

    if not output_dir.exists():
        output_dir.mkdir()
    all_servers = session.query(DnsServer)
    combined = pd.DataFrame()
    for server in all_servers:
        ew = ExcelWrapper(server.id)
        df = ew.export()
        # Strip whitespace from first column
        df["DnsServer.name"] = df["DnsServer.name"].str.strip()
        # Convert DnsServer.name to lowercase
        df["DnsServer.name"] = df["DnsServer.name"].str.lower()
        df["Zone.name"] = df["Zone.name"].str.lower()
        # df["Zone.zone_type"] = df["Zone.zone_type"].str.lower()

        combined = pd.concat([combined, df])

        df.to_excel(
            output_dir / Path(f"server_{server.id}_{server.name.strip()}.xlsx")
        )
    combined.reset_index(drop=True, inplace=True)
    print(combined)
    zones_split = (
        combined["Zone.name"]
        .str.strip(".")
        .str.rsplit(".")
        .apply(lambda x: x[::-1])
        .str.join(".")
        .str.split(".", expand=True)
    )
    combined = pd.concat(
        [
            combined,
            zones_split,
        ],
        axis=1,
    )
    combined.to_excel(output_dir / Path("combined.xlsx"))

    # Drop all rows with 'arpa' in column "0"
    combined = combined[~combined[0].str.contains("arpa")]
    # Drop '.' from column "0"
    combined[0] = combined[0].str.replace(".", "")
    combined["Zone.zone_type"] = combined["Zone.zone_type"].astype("str")
    # Fill None in columns 0 through 7 with empty string
    combined.fillna("", inplace=True)
    # Sort by columns 0 through 7
    combined = combined.sort_values(
        [
            0,
            1,
            2,
            3,
            4,
            5,
            6,
            7,
            "Zone.zone_type",
            "DnsView.name",
        ],
        ascending=[
            True,
            True,
            True,
            True,
            True,
            True,
            True,
            True,
            True,
            True,
        ],
    )
    # Discover parent zones for each row is one exists
    # For each zone, split by '.' and reverse the list
    # Iterate by rows
    combined["parent_zone"] = ""
    combined["parent_zone_exists"] = False
    combined["parent_zone_on_same_server"] = False
    combined["fwd_has_master"] = False

    # Drop rows with zone IP address as loopback
    combined = combined[~(combined["ZoneIPAddress.address"] == "127.0.0.1")]

    print(combined)
    for index, row in combined.iterrows():
        # print(row)
        # Find the parent zone
        parent_zones_inverted_list = row["Zone.name"].split(".")[::-1]
        # print(parent_zones_inverted_list)
        if len(parent_zones_inverted_list) > 2:
            for i in range(1, len(parent_zones_inverted_list) - 1):
                parent_zone = ".".join(parent_zones_inverted_list[::-1][i:])
                # print(parent_zone)
                # Check if parent zone exists
                if parent_zone in combined["Zone.name"].values:
                    # Save the parent zone in "parent_zone" column
                    combined.at[index, "parent_zone"] = parent_zone
                    combined.at[index, "parent_zone_exists"] = True
                    break

    # For each "master" zone, if the parent zone exists, check if the
    # parent zone is on the same server. If it is, set the
    # "parent_zone_on_same_server" column to True
    master_zones = combined[
        (combined["Zone.zone_type"] == "ZoneType.master")
        & (combined["parent_zone_exists"] == True)
    ]

    for index, row in master_zones.iterrows():
        parent_zones_df = combined[
            (combined["Zone.name"] == row["parent_zone"])
            & (combined["Zone.zone_type"] == "ZoneType.master")
        ]
        for parent_zone_index, parent_zone_row in parent_zones_df.iterrows():
            # Check if the server of the current zone exists in any of the
            # parent zones' servers
            if row["DnsServer.name"] == parent_zone_row["DnsServer.name"]:
                combined.at[index, "parent_zone_on_same_server"] = True
                break
    # For each forward zone, if either master or slave exists, set the
    # "has_master" column to True
    forward_zones = combined[
        (combined["Zone.zone_type"] == "ZoneType.forward")
    ]
    for index, row in forward_zones.iterrows():
        parent_zones_df = combined[
            (combined["Zone.name"] == row["Zone.name"])
            & (
                (combined["Zone.zone_type"] == "ZoneType.master")
                | (combined["Zone.zone_type"] == "ZoneType.slave")
            )
        ]
        if not parent_zones_df.empty:
            combined.at[index, "fwd_has_master"] = True
    print(combined)
    # drop columns 0 to 7
    combined.drop(
        columns=[0, 1, 2, 3, 4, 5, 6, 7],
        inplace=True,
    )
    combined.to_excel(output_dir / Path("combined-filtered-zones.xlsx"))

    # Filter out "master" zones that don't have a parent zone on the same server
    filtered_master_zones = combined[
        (combined["Zone.zone_type"] == "ZoneType.master")
        & (combined["parent_zone_on_same_server"] == False)
    ]
    # Append forwarders that don't have a master zone
    filtered_forward_zones = combined[
        (combined["Zone.zone_type"] == "ZoneType.forward")
        & (combined["fwd_has_master"] == False)
    ]

    filtered_zones = pd.concat(
        [
            filtered_master_zones,
            filtered_forward_zones,
        ]
    )
    # Drop duplicates on "Zone.name" and "ZoneIPAddress.address"
    filtered_zones = filtered_zones.drop_duplicates(
        subset=[
            "Zone.name",
            "ZoneIPAddress.address",
        ]
    )
    # Group by Zone.name, the records joined by ';'
    filtered_zones = filtered_zones.groupby("Zone.name", as_index=False)
    filtered_zones = filtered_zones[
        [
            "ZoneIPAddress.address",
            "Zone.zone_type",
        ]
    ].agg(";".join)
    # split the zone_type column by ';' and store just the first value
    filtered_zones["Zone.zone_type"] = (
        filtered_zones["Zone.zone_type"].str.split(";").apply(lambda x: x[0])
    )
    filtered_zones.to_excel(output_dir / Path("export_filtered_zones.xlsx"))
    # Filter by zone_type into separate dataframes
    filtered_zones[
        filtered_zones["Zone.zone_type"] == "ZoneType.forward"
    ].to_excel(output_dir / Path("export_filtered_zones_forward.xlsx"))
    filtered_zones[
        filtered_zones["Zone.zone_type"] != "ZoneType.forward"
    ].to_excel(output_dir / Path("export_filtered_zones_master.xlsx"))


def _csv_first_element(series: pd.Series) -> str:
    """Return the first element of a CSV string."""
    return series.str.split(";").str[0]


if __name__ == "__main__":
    main()
