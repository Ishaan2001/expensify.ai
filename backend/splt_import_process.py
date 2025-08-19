import pandas as pd
import os
import uuid
from configs.settings import *
import numpy as np

folder_path = "/Users/ishaanarora/projects/expense_manager/data/raw/splitwise/"
file = [f for f in os.listdir(folder_path) if f.endswith(('.csv'))]
splt_file_path = os.path.join(folder_path, file[0])
splt = pd.read_csv(splt_file_path)
prev_path = f"./data/processed/splitwise/splitwise_{PREV_DATE}.parquet"

if os.path.exists(prev_path):
    splt_prev = pd.read_parquet(prev_path)
else:
    print("No file exists")
    splt_prev = pd.DataFrame()

splt["Date"] = pd.to_datetime(splt["Date"],yearfirst=True)

def get_uuids(x):
    x = str(uuid.uuid4())
    return x

def generate_uuids(df):
    df["uuid"] = pd.Series()
    df["uuid"] = df["uuid"].apply(lambda x: get_uuids(x))
    df["uuid"] = "SPLT_" + df["uuid"]
    return df

splt = generate_uuids(splt)
splt.sort_values(["Date"],ascending=False,inplace=True,ignore_index=True)
splt = splt.iloc[1:,:]

splt.rename(columns = {"Ishaan Arora": "Amount"},inplace=True)
splt.drop(columns=["priyanshugupta249"],inplace=True)

splt.loc[:,"Amount"] = splt.loc[:,"Amount"].astype("float")
splt.loc[:,"Cost"] = splt.loc[:,"Cost"].astype("float")

splt = splt[~(splt["Description"].str.contains("Ishaan A. paid priyanshugupta249")) & ~(splt["Description"].str.contains("priyanshugupta249 paid Ishaan A."))]
splt["paid_by_me"] = np.where(splt["Amount"]>0,True,False)
splt = splt[splt["Amount"] != splt["Cost"]]
splt = splt[['uuid','Date','Amount','Category','Description','Cost','paid_by_me']]
splt = pd.concat([splt,splt_prev],axis=0,ignore_index=True)
splt["Date"] = splt["Date"].astype("str")
splt.drop_duplicates(subset = ["Date","Amount","Description","Category","Cost"], keep="last", inplace=True)
splt["Date"] = pd.to_datetime(splt["Date"],yearfirst=True)

splt.to_parquet(f"./data/processed/splitwise/splitwise_{CURRENT_DATE}.parquet")
if os.path.exists(prev_path):
    os.remove(prev_path)
else:
    print("File does not exist")