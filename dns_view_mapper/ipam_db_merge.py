"""Merge IPAM and Location data"""
import argparse
import ipaddress

import numpy as np
import pandas as pd


class IpamDbMerge:
    def __init__(
        self,
        ipam_df: pd.DataFrame,
        location_df: pd.DataFrame,
        entities: pd.DataFrame,
    ):
        self.ipam_df = ipam_df
        self.location_df = location_df
        self.location_df = self.location_df.rename(
            columns={
                "Unnamed: 9": "country_name",
                "parent": "location_parent",
                "Site ID ": "site_id",
            }
        )
        self.location_df.code.astype(str)
        # Remove duplicates in location_df.code
        self.location_df = self.location_df.drop_duplicates(subset=["code"])
        self.location_df = self.location_df[
            [
                "code",
                "ID",
                "name",
                "parent ID",
                "country_name",
                "Country ISO code",
                "City",
                "site_id",
            ]
        ]
        self.entities = entities[["entity code", "entity name arrakis"]]
        self.blocks = pd.DataFrame()
        self.vlan_ranges = pd.DataFrame()
        self.vlans = pd.DataFrame()

    def network_address_int(self, network_address):
        return int(ipaddress.ip_network(network_address).network_address)

    def network_broadcast_int(self, network_address):
        return int(ipaddress.ip_network(network_address).broadcast_address)

    def find_parent_network(self, network_address: str):
        network = ipaddress.ip_network(network_address)
        parent_network = self.ipam_df[
            (
                self.ipam_df["network_address_int"]
                <= int(network.network_address)
            )
            & (
                self.ipam_df["network_broadcast_int"]
                > int(network.broadcast_address)
            )
        ]
        if parent_network.empty:
            return None
        else:
            # order by network size descending
            parent_network = parent_network.sort_values(
                "masklen", ascending=False
            )
            return parent_network.iloc[0].network

    def find_vlan(self, network_table_name: str):
        if pd.isna(network_table_name):
            return np.nan
        else:
            if "vlan_" in network_table_name:
                vlan = network_table_name.split("_")[-1]
                return int(vlan)
            else:
                return np.nan
            # abc_cde_vlan_0123 -> 123

    def vlan_ranges_generator(self):
        # Generate a vlan range per site, range from 1 to 4095
        vlan_ranges = []
        # Filter all sites that don't have child sites
        sites = self.location_df[
            ~self.location_df["ID"].isin(self.location_df["parent ID"])
        ]
        for index, site in sites.iterrows():
            vlan_ranges.append(
                dict(
                    site_id=site["code"],
                    site_name=site["name"],
                    vlan_range_start=1,
                    vlan_range_end=4095,
                )
            )
        self.vlan_ranges = pd.DataFrame(vlan_ranges)

    def vlan_generator(self):
        # Find all ipam networks with a vlan
        vlans = self.ipam_df[~pd.isna(self.ipam_df["vlan"])]
        vlans = vlans[["location_code", "vlan", "network", "name"]]
        vlans.location_code = vlans.location_code.str.split("|").str[-1]
        self.vlans = vlans

    def network_blocks(self):
        # All public networks and all networks larger than /8
        public_networks = self.ipam_df[
            (~self.ipam_df["is_private"]) | (self.ipam_df["masklen"] <= 8)
        ]
        blocks = []
        for index, row in public_networks.iterrows():
            network = ipaddress.ip_network(row["network"])
            network = network.supernet(new_prefix=8)
            blocks.append(dict(network=str(network), name=row["name"]))
        # Append RFC1918 networks as blocks
        blocks.append(
            dict(
                network="192.168.0.0/16",
                name="RFC1918 Private Network",
            )
        )
        blocks.append(
            dict(
                network="172.16.0.0/12",
                name="RFC1918 Private Network",
            )
        )
        blocks.append(
            dict(
                network="100.64.0.0/10",
                name="RFC1918 Private Network",
            )
        )
        self.blocks = pd.DataFrame(blocks).drop_duplicates(subset=["network"])

    def is_network_private(self, network_address: str):
        network = ipaddress.ip_network(network_address)
        return network.is_private

    def merge_data(self):
        # Convert the network_address to an integer
        self.ipam_df["network_address_int"] = self.ipam_df["network"].apply(
            self.network_address_int
        )
        self.ipam_df["network_broadcast_int"] = self.ipam_df["network"].apply(
            self.network_broadcast_int
        )

        # Find the parent network for each network
        self.ipam_df["parent_network"] = self.ipam_df["network"].apply(
            self.find_parent_network
        )
        # Discover the VLAN from the network_table_name
        self.ipam_df["vlan"] = self.ipam_df["table_name"].apply(self.find_vlan)
        self.ipam_df["vlan"].astype(int, errors="ignore")
        self.ipam_df["is_terminal"] = self.ipam_df.table_name.str.contains(
            "vlan"
        )

        locations_split = self.ipam_df.location_code.str.split(
            "|", expand=True
        )
        location_most_specific = (
            self.ipam_df.location_code.str.split("|")
            .str[-1]
            .rename("location_code_most_specific")
        )
        self.ipam_df = pd.concat(
            [self.ipam_df, locations_split], axis=1
        ).rename(
            columns={
                0: "location_code_1",
                1: "location_code_2",
                2: "location_code_3",
            }
        )
        self.ipam_df = pd.concat(
            [self.ipam_df, location_most_specific], axis=1
        )

        # Fill NaN with "undefined"
        self.ipam_df["location_code_1"] = self.ipam_df[
            "location_code_1"
        ].fillna("undefined")
        self.ipam_df["location_code_2"] = self.ipam_df[
            "location_code_2"
        ].fillna("undefined")
        self.ipam_df["location_code_3"] = self.ipam_df[
            "location_code_3"
        ].fillna("undefined")
        self.ipam_df["location_code_most_specific"] = self.ipam_df[
            "location_code_most_specific"
        ].fillna("undefined")

        # Merge the IPAM and Location data by all 3 location codes
        # self.ipam_df = pd.merge(
        #     self.ipam_df,
        #     self.location_df,
        #     how="left",
        #     left_on="location_code_1",
        #     right_on="code",
        #     suffixes=("", "_loc1"),
        # )
        #
        # self.ipam_df = pd.merge(
        #     self.ipam_df,
        #     self.location_df,
        #     how="left",
        #     left_on="location_code_2",
        #     right_on="code",
        #     suffixes=("", "_loc2"),
        # )
        # self.ipam_df = pd.merge(
        #     self.ipam_df,
        #     self.location_df,
        #     how="left",
        #     left_on="location_code_3",
        #     right_on="code",
        #     suffixes=("", "_loc3"),
        # )
        self.ipam_df = pd.merge(
            self.ipam_df,
            self.location_df,
            how="left",
            left_on="location_code_most_specific",
            right_on="code",
            suffixes=("", "_location"),
        )
        # rename parent ID, country_name, Country ISO code, City, site_id and
        # append _loc1 to the column name
        self.ipam_df.rename(
            columns={
                "parent ID": "parent ID_loc1",
                "ID": "ID_loc1",
                "code": "code_loc1",
                "country_name": "country_name_loc1",
                "Country ISO code": "Country ISO code_loc1",
                "City": "City_loc1",
                "site_id": "site_id_loc1",
            },
            inplace=True,
        )
        # From previous merge, the rightmost location is the most specific
        # Iterate over columns sets to find the most specific location
        location_columns = [
            "ID",
            "name",
            "parent ID",
            "country_name",
            "Country ISO code",
            "City",
            "site_id",
        ]
        # for i in range(1, 3):
        #     for column in location_columns:
        #         self.ipam_df[column] = self.ipam_df[
        #             f"{column}_loc{i}"
        #         ].combine_first(self.ipam_df[column])

        # Check if the network is private
        self.ipam_df["is_private"] = self.ipam_df["network"].apply(
            self.is_network_private
        )
        # Merge entities by "entity code" column
        self.ipam_df = pd.merge(
            self.ipam_df,
            self.entities,
            how="left",
            left_on="entity",
            right_on="entity name arrakis",
        )
        self.ipam_df["entity code"] = self.ipam_df["entity code"].fillna(
            "undefined"
        )
        # Extract all public networks and all networks larger than /8
        # to a separate dataframe
        self.network_blocks()
        # Remove networks with masklen <= 8 from ipam
        self.ipam_df = self.ipam_df[self.ipam_df["masklen"] > 8]
        self.vlan_ranges_generator()
        self.vlan_generator()
        print("completed")


def main():
    parser = argparse.ArgumentParser(
        description="Merge IPAM and Location data"
    )
    parser.add_argument(
        "--ipam",
        help="IPAM data file",
        required=True,
    )
    parser.add_argument(
        "--location",
        help="Location data file",
        required=True,
    )
    args = parser.parse_args()
    ipam_df = pd.read_excel(args.ipam)
    location_df = pd.read_excel(args.location, sheet_name="locations")
    entities = pd.read_excel(args.location, sheet_name="entities_mapping")
    merger = IpamDbMerge(ipam_df, location_df, entities)
    merger.merge_data()
    merger.ipam_df.to_csv("merged_ipam_location.csv", index=False)
    excel_writer = pd.ExcelWriter("merged_ipam_location.xlsx")
    merger.ipam_df.to_excel(excel_writer, index=False, sheet_name="IPAM")
    merger.blocks.to_excel(excel_writer, index=False, sheet_name="Blocks")
    merger.vlan_ranges.to_excel(
        excel_writer, index=False, sheet_name="VLAN Ranges"
    )
    merger.vlans.to_excel(excel_writer, index=False, sheet_name="VLANs")
    excel_writer.save()
    # merged_df.to_csv("merged_ipam_location.csv", index=False)


if __name__ == "__main__":
    main()
