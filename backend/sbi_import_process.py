import pandas as pd
from dateutil.parser import parse
import pdfplumber
import uuid
import os
from configs.settings import *

folder_path = "/Users/ishaanarora/projects/expense_manager/data/raw/sbi/"
file = [f for f in os.listdir(folder_path) if f.endswith(('.pdf'))]
sbi_file_path = os.path.join(folder_path, file[0])
pdf = pdfplumber.open(sbi_file_path)
combined_text = ""
for page in pdf.pages:
    if combined_text:
        combined_text += "\n**\n"
    combined_text += page.extract_text() 

def is_a_date(string):
    try:
        parse(string)
        return True
    except (ValueError, TypeError):
        return False

def find_first_line(combined_text):
    transactions_list = combined_text.split('\n')
    i = 1
    while not is_a_date(transactions_list[i][:11]):
        i += 1
    return i

def process_transaction_lines(transaction_lines):
    transactions = []
    i=0
    while i < len(transaction_lines):
        line = transaction_lines[i]
        if is_a_date(line[:11]):
            transactions.append(line)
        elif line == "**":
            i = i
        else:
            if is_a_date(transaction_lines[i+1][:11]):
                mid_word = transaction_lines[i] + " " + transaction_lines[i+2]
                if (('Debit' in transaction_lines[i+1]) | ('Credit' in transaction_lines[i+1])):
                    tra = transaction_lines[i+1]
                    tra_li = tra.split(' ')
                    tra_li.insert(1, mid_word)
                    tra_main = ' '.join(tra_li)
                    transactions.append(tra_main)
                else:
                    tra = transaction_lines[i+1]
                    tra_li = tra.split(' ')
                    tra_li.insert(-1, mid_word)
                    tra_main = ' '.join(tra_li)
                    transactions.append(tra_main)

            elif transaction_lines[i+1] == "**":
                mid_word = transaction_lines[i]
                if (('Debit' in transaction_lines[i+2]) | ('Credit' in transaction_lines[i+2])):
                    tra = transaction_lines[i+2]
                    tra_li = tra.split(' ')
                    tra_li.insert(1, mid_word)
                    tra_main = ' '.join(tra_li)
                    transactions.append(tra_main)
                else:
                    tra = transaction_lines[i+2]
                    tra_li = tra.split(' ')
                    tra_li.insert(-2, mid_word)
                    tra_main = ' '.join(tra_li)
                    transactions.append(tra_main)
            i += 2
        i += 1
    return transactions

transaction_lines = combined_text.split("\n")[find_first_line(combined_text):]
transactions = process_transaction_lines(transaction_lines)

def covnvert_trans_list_to_df(transactions):
    df = pd.DataFrame(columns=["Date","Description","Type","Amount"])
    for transaction in transactions:
        details = transaction.split(' ')
        date = details.pop(0)
        amount = details.pop(-1)
        amount = str(amount).replace(",","")
        if (('Debit' in transaction) | ('Credit' in transaction)):
            type = details.pop(-1)
        else:
            type = details.pop(-1)
            type = details.pop(-1) + " " + type
        desc = str(' '.join(details))
        df.loc[len(df)] = [date,str(desc),str(type),float(amount)]
    return df

transactions = covnvert_trans_list_to_df(transactions)

prev_path = f"../data/processed/sbi_cc/sbi_13-07-2025.parquet"

if os.path.exists(prev_path):
    sbi_prev = pd.read_parquet(prev_path)
else:
    print("No file exists")
    sbi_prev = pd.DataFrame()

transactions["Date"] = pd.to_datetime(transactions["Date"],dayfirst=True)
transactions = transactions[transactions["Type"] == "Debit"]
transactions.reset_index(drop=True,inplace=True)
def get_uuids(x):
    x = str(uuid.uuid4())
    return x

def generate_uuids(df):
    df.loc[:,"uuid"] = pd.Series()
    df.loc[:,"uuid"] = df["uuid"].apply(lambda x: get_uuids(x))
    df.loc[:,"uuid"] = "SBI_" + df["uuid"]
    return df[["uuid","Date","Description","Amount","Type"]]

transactions = generate_uuids(transactions)
sbi = pd.concat([transactions,sbi_prev],axis=0,ignore_index=True)
sbi["Date"] = sbi["Date"].astype("str")
sbi.drop_duplicates(subset = ["Date","Description","Amount","Type"], keep="last", inplace=True)
sbi["Date"] = pd.to_datetime(sbi["Date"],yearfirst=True)
sbi.to_parquet(f"./data/processed/sbi_cc/sbi_{CURRENT_DATE}.parquet", index= False)
if os.path.exists(prev_path):
    os.remove(prev_path)
else:
    print("File does not exist")