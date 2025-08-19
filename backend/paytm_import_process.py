import pandas as pd
from dotenv import load_dotenv
import os
import uuid
from configs.settings import *

folder_path = "/Users/ishaanarora/projects/expense_manager/data/raw/paytm/"
file = [f for f in os.listdir(folder_path) if f.endswith(('.xlsx', '.xls'))]
paytm_file_path = os.path.join(folder_path, file[0])
paytm = pd.read_excel(paytm_file_path,sheet_name = "Passbook Payment History")

paytm = paytm[["Date","Time","Transaction Details","Amount","UPI Ref No.","Remarks","Tags","Comment"]]
paytm.loc[:,"Tags"] = paytm.loc[:,"Tags"].str[3:].str.strip()
paytm.loc[:,"Amount"] = paytm.loc[:,"Amount"].str.strip().str.replace(",",'')
paytm.Amount = paytm.Amount.astype("float64")

def get_uuids(x):
    x = str(uuid.uuid4())
    return x

def generate_uuids(df):
    df.loc[:,"uuid"] = pd.Series()
    df.loc[:,"uuid"] = df["uuid"].apply(lambda x: get_uuids(x))
    df.loc[:,"uuid"] = "PAYT_" + df["uuid"]
    return df[["uuid","Date","Time","Transaction Details","Amount","UPI Ref No.","Remarks","Tags","Comment"]]

paytm = generate_uuids(paytm)
paytm["datetime"] = paytm["Date"] + ' ' +  paytm["Time"]
paytm["datetime"] = pd.to_datetime(paytm["datetime"], dayfirst=True)
paytm.drop(columns=["Date","Time"],inplace=True)

prev_version_file = f"./data/processed/paytm/paytm_{PREV_DATE}.parquet"
if os.path.exists(prev_version_file):
    prev = pd.read_parquet(prev_version_file)
else:
    prev = pd.DataFrame()
paytm = pd.concat([paytm, prev],axis=0,ignore_index=True)
paytm.drop_duplicates(subset = ["Amount","Transaction Details","Remarks","Tags","UPI Ref No.","Comment"],keep="last", inplace=True)
paytm = paytm[["uuid","datetime","Amount","Transaction Details","Remarks","Tags","UPI Ref No.","Comment"]]
paytm.reset_index(drop=True,inplace=True)
paytm.to_parquet(f"./data/processed/paytm/paytm_{CURRENT_DATE}.parquet", index= False)
if os.path.exists(prev_version_file):
    os.remove(prev_version_file)
else:
    print("File does not exist")