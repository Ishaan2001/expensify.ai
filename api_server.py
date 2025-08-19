from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import tempfile
import os
import shutil
import pandas as pd
import numpy as np
from openai import OpenAI
from dotenv import load_dotenv
from pydantic import BaseModel
from typing import List, Dict, Any
import uuid
import pdfplumber
from dateutil.parser import parse
from PIL import Image
import base64
import io
from datetime import date, datetime
import random
import hashlib

# Load environment variables
load_dotenv(override=True)

# Import settings
from configs.settings import *

app = FastAPI(title="Expense Manager API", version="1.0.0")

# Add CORS middleware to allow frontend connections
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],  # Vite and other common dev ports
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize OpenAI API
openai_api_key = os.getenv('OPENAI_API_KEY')
openai_client = OpenAI(api_key=openai_api_key)

# Prompt variation utility to prevent API caching issues
def add_prompt_variation(base_prompt: str) -> str:
    """
    Add dynamic elements to prompts to prevent API caching issues
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    random_suffix = random.randint(1000, 9999)
    
    # Create a hash of the base prompt to maintain consistency while adding variation
    prompt_hash = hashlib.md5(base_prompt.encode()).hexdigest()[:8]
    
    variation_suffix = f"[Processing Context: Session {prompt_hash}, Time: {timestamp}, ID: {random_suffix}, - To be ignored, use instructions below]\n\n"
    
    return variation_suffix + base_prompt

# Pydantic models for AI categorization
class expense(BaseModel):
    uuid: str
    category: str
    confidence: str
    explanation: str

class expenses(BaseModel):
    response: List[expense]

# Pydantic models for receipt processing
class Description(BaseModel):
    Business_name: str
    Currency: str
    Address: str
    Phone_number: str
    Items_ordered: list[str]
    Others: str

class receipt_expense(BaseModel):
    Category: str
    Date: str
    Amount: float
    Description: Description
    Explanation: str

def get_currency_conversion_rate(currency: str, date: str) -> float:
    """
    Get currency conversion rate from specified currency to INR for a given date using Google search
    
    Args:
        currency: Currency code (e.g., 'USD', 'EUR')
        date: Date in DD/MM/YY format
        
    Returns:
        float: Exchange rate to convert from specified currency to INR
    """
    try:
        if currency.upper() == 'INR':
            return 1.0  # No conversion needed for INR
            
        base_prompt = f"Search online and find the exchange rate for {currency} to INR for the date {date} (DD/MM/YY format). If the exact date is not available, use the nearest available date. Return only the numerical exchange rate value, nothing else - no text, no punctuation, just the number."
        currency_conversion_prompt = add_prompt_variation(base_prompt)
        
        response_curr = openai_client.chat.completions.create(
            model="gpt-4o-search-preview",
            messages=[{"role": "user", "content": currency_conversion_prompt}],
            max_tokens=50,
        )
        
        # Extract the exchange rate from the response and remove commas
        exchange_rate_str = response_curr.choices[0].message.content.strip().replace(',', '')
        exchange_rate = float(exchange_rate_str)
        
        return exchange_rate
        
    except Exception as e:
        print(f"Error getting currency conversion rate: {e}")
        # Return 1.0 as fallback (assumes INR if conversion fails)
        return 1.0

# Extracted processing functions
def process_paytm_file(file_path: str) -> pd.DataFrame:
    """Process Paytm Excel file and return structured DataFrame"""
    paytm = pd.read_excel(file_path, sheet_name="Passbook Payment History")
    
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
    
    # Remove duplicates (simplified version without file comparison)
    paytm.drop_duplicates(subset = ["Amount","Transaction Details","Remarks","Tags","UPI Ref No.","Comment"],keep="last", inplace=True)
    paytm = paytm[["uuid","datetime","Amount","Transaction Details","Remarks","Tags","UPI Ref No.","Comment"]]
    paytm.reset_index(drop=True,inplace=True)
    
    return paytm

def process_sbi_file(file_path: str) -> pd.DataFrame:
    """Process SBI PDF file and return structured DataFrame"""
    pdf = pdfplumber.open(file_path)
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

    def convert_trans_list_to_df(transactions):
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

    transactions = convert_trans_list_to_df(transactions)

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
    transactions.drop_duplicates(subset = ["Date","Description","Amount","Type"], keep="last", inplace=True)
    
    return transactions

def process_splitwise_file(file_path: str) -> pd.DataFrame:
    """Process Splitwise CSV file and return structured DataFrame"""
    splt = pd.read_csv(file_path)
    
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
    splt.drop_duplicates(subset = ["Date","Amount","Description","Category","Cost"], keep="last", inplace=True)
    
    return splt

def find_and_delete_in_paytm(trans, paytm):
    """Duplicate detection logic for Paytm transactions"""
    base_prompt = "Help me match a given transaction of a splitwise expense from a list of transactions of paytm,"
    base_prompt +=  " so that the expenses doesnt get double recorded. Transaction can or cannot match."
    base_prompt += "#Instructions\n"
    base_prompt += "- Use the columns of date, amount, transaction details, and inbuilt tags used by paytm to match expense. The inbuilt tags are many times false also, so give less weightage to that\n"
    base_prompt += "- Mind it that date can or cannot match, for all cases - splitwise expense date >= paytm expense date, as first the transaction happens"
    base_prompt += " and after that only a transaction is registered on splitwise\n"
    base_prompt += "- Sometimes the amount can be rounded off like 219 will be made an even number like 220 or 218 for easy split between two, but rounding off will be for maximum 1 or 2 rs."
    base_prompt += "#Example\n"
    base_prompt += "A transaction of 215 rs on my debit card to zomato on 2nd June will match the expense of 215 rs on my splitwise with description being"
    base_prompt += "Chicken tikka party. You have to smartly judge for close by date, category and description and ofcourse amount\n"
    base_prompt += "#Output - Only return the uuid of the sbi transaction if matched and -1 if nothing matches, and nothing else, no fillers, no preamble or context"
    base_prompt += f"\n#Splitwise transaction\nAmount: {trans.Cost}, Date: {trans.Date}, Description: {trans.Description}\n"
    base_prompt += "Here are my paytm transaction list\n"

    for trans_upi in paytm.iterrows():
        base_prompt += f"UUID: {trans_upi[1].uuid}, Date: {trans_upi[1].datetime}, Description: Transaction Details - {trans_upi[1]['Transaction Details']}, Tags - {trans_upi[1]['Tags']},  Amount: {abs(trans_upi[1].Amount)}\n"
    
    prompt = add_prompt_variation(base_prompt)
    messages = [{"role":"user","content":prompt}]
    response = openai_client.chat.completions.create(model="gpt-4o", messages=messages)
    answer = response.choices[0].message.content

    if str(answer) in paytm["uuid"].to_list():
        print("Transaction matched in paytm")
        paytm = paytm[paytm["uuid"] != str(answer)]
        paytm.reset_index(drop=True, inplace=True)
        return (paytm, True)
    elif int(answer) == -1:
        print("No transaction matched in paytm")
        return (paytm, False)

def find_and_delete_in_sbi(trans, sbi):
    """Duplicate detection logic for SBI transactions"""
    base_prompt = "Help me match a given transaction of a splitwise expense from a list of transactions of credit card expenses,"
    base_prompt +=  " so that the expenses doesnt get double recorded. Transaction can or cannot be matched."
    base_prompt += "#Instructions\n"
    base_prompt += "- Use the columns of date, amount, and description to match expense\n"
    base_prompt += "- Mind it that date can or cannot match, for all cases - splitwise expense date >= sbi expense date, as first the transaction happens"
    base_prompt += " and after that only a transaction is registered on splitwise\n"
    base_prompt += "- Sometimes the amount can be rounded off like 219 will be made an even number like 220 or 218 for easy split between two, but rounding off will be for maximum 1 or 2 rs."
    base_prompt += "#Example\n"
    base_prompt += "A transaction of 215 rs on my debit card to zomato on 2nd June will match the expense of 215 rs on my splitwise with description being"
    base_prompt += "Chicken tikka party. You have to smartly judge for close by date, category and description and ofcourse amount\n"
    base_prompt += "#Output - Only return the uuid of the sbi transaction if matched and -1 if nothing matches, and nothing else, no fillers, no preamble or context"
    base_prompt += f"\n#Splitwise transaction\nAmount: {trans.Cost}, Date: {trans.Date}, Description: {trans.Description}\n"
    base_prompt += "Here are my sbi transaction list\n"

    for trans_cc in sbi.iterrows():
        base_prompt += f"UUID: {trans_cc[1].uuid}, Date: {trans_cc[1].Date}, Payment_made_to: {trans_cc[1].Description}, Amount: {trans_cc[1].Amount}\n"
    
    prompt = add_prompt_variation(base_prompt)
    messages = [{"role":"user","content":prompt}]
    response = openai_client.chat.completions.create(model="gpt-4o", messages=messages)
    answer = response.choices[0].message.content

    if str(answer) in sbi["uuid"].to_list():
        print("Transaction matched in sbi")
        sbi = sbi[sbi["uuid"] != str(answer)]
        sbi.reset_index(drop=True, inplace=True)
        return (sbi, True)
    elif int(answer) == -1:
        print("No transaction matched in sbi")
        return (sbi, False)

def find_and_delete_in_other(pbm, sbi, paytm):
    """Process deduplication across all platforms"""
    temp_pbm = pbm.copy()
    for trans in temp_pbm.iterrows():
        (sbi,matched) = find_and_delete_in_sbi(trans[1], sbi) 
        if not matched:
            (paytm,matched) = find_and_delete_in_paytm(trans[1],paytm)
        
        if matched:
            pbm = pbm[pbm["uuid"] != trans[1].uuid]
            pbm.reset_index(drop=True, inplace=True)
    
    return pbm, sbi, paytm

def clear_and_save_raw_files(paytm_file: UploadFile, sbi_file: UploadFile, splitwise_file: UploadFile):
    """Clear existing raw files and save new ones"""
    # Define raw folder paths
    raw_folders = {
        'paytm': './data/raw/paytm/',
        'sbi': './data/raw/sbi_cc/', 
        'splitwise': './data/raw/splitwise/'
    }
    
    # Clear existing files in raw folders
    for folder in raw_folders.values():
        if os.path.exists(folder):
            for file in os.listdir(folder):
                file_path = os.path.join(folder, file)
                if os.path.isfile(file_path):
                    os.remove(file_path)
    
    # Save new files to raw folders
    paytm_path = os.path.join(raw_folders['paytm'], "paytm_upload.xlsx")
    sbi_path = os.path.join(raw_folders['sbi'], "sbi_upload.pdf")
    splitwise_path = os.path.join(raw_folders['splitwise'], "splitwise_upload.csv")
    
    with open(paytm_path, "wb") as f:
        shutil.copyfileobj(paytm_file.file, f)
    
    with open(sbi_path, "wb") as f:
        shutil.copyfileobj(sbi_file.file, f)
        
    with open(splitwise_path, "wb") as f:
        shutil.copyfileobj(splitwise_file.file, f)
    
    return paytm_path, sbi_path, splitwise_path

def process_with_incremental_storage(source_name: str, new_data: pd.DataFrame) -> pd.DataFrame:
    """Process new data with existing data, concat, dedupe, and save"""
    processed_folder = f'./data/processed/{source_name}/'
    
    # Ensure processed folder exists
    os.makedirs(processed_folder, exist_ok=True)
    
    # Look for existing file with PREV_DATE
    prev_file_path = os.path.join(processed_folder, f"{source_name}_{PREV_DATE}.parquet")
    
    # Load existing data if available
    if os.path.exists(prev_file_path):
        existing_data = pd.read_parquet(prev_file_path)
        print(f"Found existing {source_name} data with {len(existing_data)} records")
    else:
        existing_data = pd.DataFrame()
        print(f"No existing {source_name} data found")
    
    # Concatenate new data with existing data
    if len(existing_data) > 0:
        combined_data = pd.concat([new_data, existing_data], axis=0, ignore_index=True)
    else:
        combined_data = new_data.copy()
    
    # Remove duplicates based on source-specific logic
    if source_name == 'paytm':
        combined_data.drop_duplicates(subset=["Amount","Transaction Details","Remarks","Tags","UPI Ref No.","Comment"], keep="last", inplace=True)
    elif source_name == 'sbi_cc':
        combined_data["Date"] = combined_data["Date"].astype("str")
        combined_data.drop_duplicates(subset=["Date","Description","Amount","Type"], keep="last", inplace=True)
        combined_data["Date"] = pd.to_datetime(combined_data["Date"], yearfirst=True)
    elif source_name == 'splitwise':
        combined_data["Date"] = combined_data["Date"].astype("str")
        combined_data.drop_duplicates(subset=["Date","Amount","Description","Category","Cost"], keep="last", inplace=True)
        combined_data["Date"] = pd.to_datetime(combined_data["Date"], yearfirst=True)
    
    combined_data.reset_index(drop=True, inplace=True)
    
    # Save with CURRENT_DATE
    current_file_path = os.path.join(processed_folder, f"{source_name}_{CURRENT_DATE}.parquet")
    combined_data.to_parquet(current_file_path, index=False)
    print(f"Saved {source_name} data with {len(combined_data)} total records")
    
    # Delete previous file if it exists
    if os.path.exists(prev_file_path):
        os.remove(prev_file_path)
        print(f"Deleted previous {source_name} file")
    
    return combined_data

@app.post("/api/process-files")
async def process_files(
    paytm_file: UploadFile = File(...),
    sbi_file: UploadFile = File(...),
    splitwise_file: UploadFile = File(...)
):
    """
    Process uploaded expense files with incremental storage and return categorized transactions
    """
    try:
        # Step 1: Clear raw folders and save new files
        paytm_path, sbi_path, splitwise_path = clear_and_save_raw_files(paytm_file, sbi_file, splitwise_file)
        
        # Step 2: Process files using extracted functions
        paytm_new = process_paytm_file(paytm_path)
        sbi_new = process_sbi_file(sbi_path)
        splt_new = process_splitwise_file(splitwise_path)
        
        # Step 3: Incremental processing with concat+dedupe
        paytm = process_with_incremental_storage('paytm', paytm_new)
        sbi = process_with_incremental_storage('sbi_cc', sbi_new)  
        splt = process_with_incremental_storage('splitwise', splt_new)
        
        # Step 4: Filter by date range for categorization
        splt = splt[
            (splt["Date"] >= pd.to_datetime(PREV_DATE, dayfirst=True)) &
                (splt["Date"] < pd.to_datetime(CURRENT_DATE, dayfirst=True))
            ].reset_index(drop=True)

        paytm = paytm[
                (paytm["datetime"] >= pd.to_datetime(PREV_DATE, dayfirst=True)) &
                (paytm["datetime"] < pd.to_datetime(CURRENT_DATE, dayfirst=True))
            ].reset_index(drop=True)

        sbi = sbi[
                (sbi["Date"] >= pd.to_datetime(PREV_DATE, dayfirst=True)) &
                (sbi["Date"] < pd.to_datetime(CURRENT_DATE, dayfirst=True))
            ].reset_index(drop=True)

        # Deduplication logic
        pbm = splt.loc[splt["paid_by_me"] == True, :]
        if len(pbm) > 0 and (len(sbi) > 0 or len(paytm) > 0):
            (pbm, sbi, paytm) = find_and_delete_in_other(pbm, sbi, paytm)
        
        # AI Categorization system prompt
        system_prompt = """You are an expense categorization assistant for Ishaan, who lives in Gurgaon and works a regular job. 
**Context:**
- Lives with flatmate Priyanshu in 2BHK rented apartment
- Rent: ₹39,000 total (₹19,500 each) + electricity/garbage costs
- House help: ₹5,000 total (₹2,500 each)
- Tracks expenses via UPI (Paytm), Credit Card (SBI), and Splitwise

**Your Task:** Categorize transactions into the 8 buckets below with high accuracy (95%+ confidence required).

**Critical Rules:**
1. If unsure, always use "Miscellaneous" category
2. If Credit card payment and credit card = Amex → "Miscellaneous" category (this rule doesnt apply to my own personal cc payments)
3. Don't fully trust Paytm's auto-tags - use context clues"""

        # Process Splitwise categorization
        if len(splt) > 0:
            splt_message = ""
            for _, row in splt.iterrows():
                splt_message += f"##Transaction{_+1}: UUID - {row['uuid']}, Date - {row['Date']},Description - {row['Description']}, Amount - {row['Cost']}\n"

            base_splitwise_prompt = f"These below are my splitwise expenses, help me categorize them into 8 given buckets. "
            base_splitwise_prompt += "\n##Buckets:\n\
#Bucket1: Rent and Mandatory - This includes rent (sometimes security also if shifted to a new flat), electricity cost, garbage cost, househelp salary and wifi cost though wifi payment we sometimes do for 3 months or sometimes every month. \
\n#Bucket2: Food and Groceries - This includes expenses related to food, groceries, medicines, or any other household items. All expenses incurred while ordering food from zomato, or swiggy or grocery ordering through the quick commerce apps or any other item bought for household etc goes here.\
\n#Bucket3: Transport - All expenses related to internal transport in gurgaon or delhi goes here, including fuel cost for my bike and all cab/auto/moto services using apps like uber and rapido or metro payment etc \
\n#Bucket4: Services - All service related things which needs subscription and that dont go in food, groceries bucket go here. For example my monthly netflix subscription, haircut, my prepaid jio sim recharge, or any other payments like these for example bike servicing etc.\
\n#Bucket5: Travel - This is for expenses that are related to out of gurgaon(NCR area) travel like my frequent visits to my hometown yamunanagar or out of town travel for vacation etc.\
\n#Bucket6: Shopping - If I buy anything out of my own will like clothes, accessories, gadgets etc using online or offline stores like amazon, myntra etc, then these payments are kept in this bucket\
\n#Bucket7: Sports - This is for expenses incurred due to physical activity or court bookings etc. Some examples are gym payments, badminton court bookings etc.\
\n#Bucket8: Miscellaneous - For all the expenses that cant be categorised in the above categories for which I will manually decide"
            base_splitwise_prompt += "If you are unsure for the category bucket, put it in Miscellaneous category which means"
            base_splitwise_prompt += "that you will ask me for the category. You will be given a list of transactions"
            base_splitwise_prompt += 'and each transaction contains 3 values - uuid, description put up on splitwise'
            base_splitwise_prompt += 'and amount. Here are the transactions -\n'
            base_splitwise_prompt += f"{splt_message}"
            base_splitwise_prompt += 'Please respond in the provided format only with uuid, category, and a one liner explanation'
            base_splitwise_prompt += 'Bucket name which is category should only be one of the 8 buckets name provided and nothing else. Be careful as the bucket name should be consistent out of given buckets and nothing else. If you are unsure, put it in Miscellaneous category'
            base_splitwise_prompt += "for why you categorized this into that specific bucket. I want only this in response and nothing"
            base_splitwise_prompt += "else and no other prefillers or context setting information."

            splitwise_prompt = add_prompt_variation(base_splitwise_prompt)
            messages = [{"role":"system","content":system_prompt},{"role":"user","content":splitwise_prompt}]
            response = openai_client.beta.chat.completions.parse(model="gpt-4o", messages=messages, response_format=expenses)

            for expense in response.choices[0].message.parsed.response:
                splt.loc[(splt["uuid"] == expense.uuid),"Category"] = expense.category
                splt.loc[(splt["uuid"] == expense.uuid),"Explanation"] = expense.explanation

        # Process Paytm categorization
        paytm = paytm[paytm["Amount"] < 0]
        paytm.reset_index(drop=True, inplace=True)
        paytm['Amount'] = abs(paytm["Amount"])

        if len(paytm) > 0:
            paytm_transactions = ""
            for _, row in paytm.iterrows():
                paytm_transactions += f"- Transaction{_+1}: **UUID: {row['uuid']}**, **Datetime: {row['datetime']}**, **Amount: {row['Amount']}**, **Transaction Details: {row['Transaction Details']}**, **Remarks: {row['Remarks']}**, **Tags: {row['Tags']}** \n"

            base_paytm_prompt = f"""Categorize these Paytm transactions into the appropriate buckets:

## EXPENSE BUCKETS:

**Bucket 1: Rent and Mandatory**
- Rent (to Pooja Sharma, Sandeep Sharma), electricity, garbage, house help salary, WiFi
- Flatmate transfers for shared expenses

**Bucket 2: Food and Groceries** 
- Zomato, Swiggy, Blinkit, Instamart, Zepto, Flipkart Minutes
- Food, groceries, medicines, household items

**Bucket 3: Transport**
- Local Gurgaon/Delhi transport: fuel(for my bike), Uber, Rapido, metro
- NOT for intercity travel

**Bucket 4: Services**
- Subscriptions: Netflix, Jio recharge
- Personal services: haircuts (Salman Ahmad), bike servicing

**Bucket 5: Travel**
- Out-of-NCR travel, hometown visits to Yamunanagar
- Satish Kumar Meena cab (₹600 mostly, sometimes 100 advance and 500 after)
- BlaBlaCar return trips to gurgaon(₹550-600) mostly on Mondays (rarely tuesdays) and thursday/friday mornings, around 10-11 am followed by transport till flat
- Auto/moto to/from travel points

**Bucket 6: Shopping**
- Personal purchases: clothes, gadgets, accessories
- Amazon, Myntra, etc.

**Bucket 7: Sports**
- Gym, badminton court bookings, physical activities

**Bucket 8: Miscellaneous**
- special occasions, uncertain transactions
- Default for any doubt

## TRAVEL PATTERN HINTS:
- Early morning small payment (<₹200) before Satish = likely transport to meeting point
- ₹500-600 payment somedays after Satish = likely BlaBlaCar, usually followed by <200 payment to travel back to flat

## TRANSACTION DATA:
{paytm_transactions}

## OUTPUT FORMAT (REQUIRED):
For each transaction, provide exactly this format:
UUID: [transaction_id]
Category: [exact bucket name or "Miscellaneous"]
Confidence: [0-100]
Reason for chosing: [one-line explanation]

## FINAL REMINDERS:
- Use only the exact 8 bucket names listed above
- When in doubt, choose "Miscellaneous"
- Focus on transaction details and context clues over auto-tags
"""

            paytm_prompt = add_prompt_variation(base_paytm_prompt)
            messages = [{"role":"system","content":system_prompt},{"role":"user","content":paytm_prompt}]
            response = openai_client.beta.chat.completions.parse(model="gpt-4o", messages=messages, response_format=expenses)

            for expense in response.choices[0].message.parsed.response:
                paytm.loc[(paytm["uuid"] == expense.uuid),"Category"] = expense.category
                paytm.loc[(paytm["uuid"] == expense.uuid),"Explanation"] = expense.explanation

        # Process SBI categorization
        if len(sbi) > 0:
            sbi_message = ""
            for _, row in sbi.iterrows():
                sbi_message += f"##Transaction{_+1}: UUID - {row['uuid']}, Date - {row['Date']}, Description - {row['Description']}, Amount - {row['Amount']}\n"

            base_sbi_prompt = f"These below are my personal sbi credit card expenses, help me categorize them into 8 given buckets. "
            base_sbi_prompt += "\n##Buckets:\n\
#Bucket1: Rent and Mandatory - This includes rent (sometimes security also if shifted to a new flat), electricity cost, garbage cost, househelp salary and wifi cost though wifi payment we sometimes do for 3 months or sometimes every month. \
\n#Bucket2: Food and Groceries - This includes expenses related to food, groceries, medicines, or any other household items. All expenses incurred while ordering food from zomato, or swiggy or grocery ordering through the quick commerce apps or any other item bought for household etc goes here.\
\n#Bucket3: Transport - All expenses related to internal transport in gurgaon or delhi goes here, including fuel cost for my bike and all cab/auto/moto services using apps like uber and rapido or metro payment etc \
\n#Bucket4: Services - All service related things which needs subscription and that dont go in food, groceries bucket go here. For example my monthly netflix subscription, haircut, my prepaid jio sim recharge, or any other payments like these for example bike servicing etc.\
\n#Bucket5: Travel - This is for expenses that are related to out of gurgaon(NCR area) travel like my frequent visits to my hometown yamunanagar or out of town travel for vacation etc.\
\n#Bucket6: Shopping - If I buy anything out of my own will like clothes, accessories, gadgets etc using online or offline stores like amazon, myntra etc, then these payments are kept in this bucket\
\n#Bucket7: Sports - This is for expenses incurred due to physical activity or court bookings etc. Some examples are gym payments, badminton court bookings etc.\
\n#Bucket8: Miscellaneous - For all the expenses that cant be categorised in the above categories for which I will manually decide"
            base_sbi_prompt += "If you are unsure for the category bucket, put it in Miscellaneous category which means"
            base_sbi_prompt += "that you will ask me for the category. You will be given a list of transactions"
            base_sbi_prompt += 'and each transaction contains 3 values - uuid, description put up on splitwise'
            base_sbi_prompt += 'and amount. Here are the transactions -\n'
            base_sbi_prompt += f"{sbi_message}"
            base_sbi_prompt += 'Please respond in the provided format only with uuid, category, and a one liner explanation'
            base_sbi_prompt += 'Bucket name which is category should only be one of the 8 buckets name provided and nothing else. Be careful as the bucket name should be consistent out of given buckets and nothing else'
            base_sbi_prompt += "for why you categorized this into that specific bucket. I want only this in response and nothing"
            base_sbi_prompt += "else and no other prefillers or context setting information."

            sbi_prompt = add_prompt_variation(base_sbi_prompt)
            messages = [{"role":"system","content":system_prompt},{"role":"user","content":sbi_prompt}]
            response = openai_client.beta.chat.completions.parse(model="gpt-4o", messages=messages, response_format=expenses)

            for expense in response.choices[0].message.parsed.response:
                sbi.loc[(sbi["uuid"] == expense.uuid),"Category"] = expense.category
                sbi.loc[(sbi["uuid"] == expense.uuid),"Explanation"] = expense.explanation

            # Format final output
            final_dfs = []
            
            if len(paytm) > 0:
                paytm.rename(columns={'datetime': 'Date'}, inplace=True)
                paytm["Description"] = [f"Transaction Details: {str(row['Transaction Details'])}, Remarks: {row['Remarks']}, Tags: {row['Tags']}" for _, row in paytm.iterrows()]
                paytm["source"] = "Paytm"
                paytm = paytm[["uuid", "source", "Category", "Date", "Amount", "Description", "Explanation"]]
                final_dfs.append(paytm)

            if len(splt) > 0:
                splt["source"] = "Splitwise"
                splt["Description"] = [f"Description: {str(row['Description'])}, Cost: {str(row['Cost'])}, Paid_by_me: {str(row['paid_by_me'])}" for _, row in splt.iterrows()]
                splt = splt[["uuid", "source", "Category", "Date", "Amount", "Description", "Explanation"]]
                final_dfs.append(splt)

            if len(sbi) > 0:
                sbi["source"] = "SBI"
                sbi["Description"] = [f"Description: {str(row['Description'])}, Type: {str(row['Type'])}" for _, row in sbi.iterrows()]
                sbi = sbi[["uuid", "source", "Category", "Date", "Amount", "Description", "Explanation"]]
                final_dfs.append(sbi)

            # Combine all transactions if any exist
            if final_dfs:
                transactions_all = pd.concat(final_dfs)
                transactions_all.loc[:, "Amount"] = abs(transactions_all["Amount"])
                transactions_all.reset_index(drop=True, inplace=True)
                transactions_all["Comments"] = ""
                
                # Sort by Date in ascending order (earliest first)
                transactions_all['Date'] = pd.to_datetime(transactions_all['Date'])
                transactions_all.sort_values('Date', ascending=True, inplace=True)
                transactions_all.reset_index(drop=True, inplace=True)
                
                # Convert to JSON format
                transactions_json = transactions_all.to_dict('records')
                
                # Convert datetime objects to strings and handle NaN values for JSON serialization
                for transaction in transactions_json:
                    # Handle Date conversion
                    if pd.notna(transaction['Date']):
                        transaction['Date'] = str(transaction['Date'])[:10]  # Format as YYYY-MM-DD
                    else:
                        transaction['Date'] = None
                        
                    # Handle NaN values in all fields by converting to None
                    for key, value in transaction.items():
                        if pd.isna(value):
                            transaction[key] = None
            else:
                transactions_json = []
                    
            return {
                "status": "success",
                "message": "Files processed successfully",
                "transactions": transactions_json,
                "total_transactions": len(transactions_json)
            }
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing files: {str(e)}")

def load_transactions_all() -> pd.DataFrame:
    """Load Transactions_all.xlsx file or create empty DataFrame"""
    transactions_all_path = "./Transactions_all.xlsx"
    
    if os.path.exists(transactions_all_path):
        return pd.read_excel(transactions_all_path)
    else:
        # Create empty DataFrame with required columns
        return pd.DataFrame(columns=["uuid", "source", "Category", "Date", "Amount", "Description", "Explanation", "Comments"])

def save_transactions_all(df: pd.DataFrame):
    """Save DataFrame to Transactions_all.xlsx"""
    transactions_all_path = "./Transactions_all.xlsx"
    df.to_excel(transactions_all_path, index=False)

def load_absolute_truth() -> pd.DataFrame:
    """Load ABSOLUTE_TRUTH.xlsx file (monthly summaries) or create empty DataFrame"""
    absolute_truth_path = "./ABSOLUTE_TRUTH.xlsx"
    
    if os.path.exists(absolute_truth_path):
        return pd.read_excel(absolute_truth_path)
    else:
        # Create empty DataFrame with required columns for monthly summaries
        # Order: Month, Total, then all category columns
        columns = ["Month", "Total", "Rent and Mandatory", "Food and Groceries", "Transport", "Services", "Travel", "Shopping", "Sports", "Miscellaneous"]
        return pd.DataFrame(columns=columns)

def save_absolute_truth(df: pd.DataFrame):
    """Save DataFrame to ABSOLUTE_TRUTH.xlsx"""
    absolute_truth_path = "./ABSOLUTE_TRUTH.xlsx"
    df.to_excel(absolute_truth_path, index=False)

def update_absolute_truth_incremental(transaction_date: str, category: str, amount: float):
    """Incrementally update ABSOLUTE_TRUTH.xlsx by adding amount to existing month/category"""
    try:
        # Load existing ABSOLUTE_TRUTH
        absolute_truth = load_absolute_truth()
        
        # Convert transaction date to month string
        trans_date = pd.to_datetime(transaction_date)
        month_str = trans_date.strftime('%B %Y')  # e.g., "August 2025"
        
        # Check if month already exists
        month_exists = absolute_truth['Month'].eq(month_str).any() if 'Month' in absolute_truth.columns else False
        
        if month_exists:
            # Update existing month row
            month_idx = absolute_truth[absolute_truth['Month'] == month_str].index[0]
            if category in absolute_truth.columns:
                current_value = absolute_truth.loc[month_idx, category]
                if pd.isna(current_value):
                    current_value = 0
                absolute_truth.loc[month_idx, category] = current_value + amount
            else:
                absolute_truth.loc[month_idx, category] = amount
        else:
            # Create new month row
            new_row = {"Month": month_str, "Total": 0}
            # Initialize all categories to 0
            for cat in ["Rent and Mandatory", "Food and Groceries", "Transport", "Services", "Travel", "Shopping", "Sports", "Miscellaneous"]:
                new_row[cat] = amount if cat == category else 0
            
            # Add new row
            new_row_df = pd.DataFrame([new_row])
            absolute_truth = pd.concat([absolute_truth, new_row_df], ignore_index=True)
        
        # Ensure all expected columns exist and fill NaN with 0
        expected_categories = ["Rent and Mandatory", "Food and Groceries", "Transport", "Services", "Travel", "Shopping", "Sports", "Miscellaneous"]
        for category_col in expected_categories:
            if category_col not in absolute_truth.columns:
                absolute_truth[category_col] = 0
        
        # Ensure Total column exists
        if "Total" not in absolute_truth.columns:
            absolute_truth["Total"] = 0
        
        absolute_truth = absolute_truth.fillna(0)
        
        # Recalculate Total for all months (sum of all category columns)
        for idx, row in absolute_truth.iterrows():
            total = sum(row[cat] for cat in expected_categories if cat in absolute_truth.columns)
            absolute_truth.loc[idx, "Total"] = total
        
        # Reorder columns: Month, Total, then categories
        column_order = ["Month", "Total"] + expected_categories
        existing_columns = [col for col in column_order if col in absolute_truth.columns]
        absolute_truth = absolute_truth[existing_columns]
        
        # Sort by month-year chronologically (earliest first, latest last)
        def parse_month_year(month_str):
            try:
                return pd.to_datetime(month_str, format='%B %Y')
            except:
                return pd.to_datetime('January 1900', format='%B %Y')  # fallback for invalid dates
        
        absolute_truth['_sort_date'] = absolute_truth['Month'].apply(parse_month_year)
        absolute_truth = absolute_truth.sort_values('_sort_date').drop(columns=['_sort_date']).reset_index(drop=True)
        
        # Save updated file
        save_absolute_truth(absolute_truth)
        print(f"Updated ABSOLUTE_TRUTH.xlsx: {month_str} {category} += {amount}, Total recalculated")
        
    except Exception as e:
        print(f"Error updating ABSOLUTE_TRUTH incrementally: {str(e)}")

def calculate_historical_averages():
    """Calculate historical averages for all categories from ABSOLUTE_TRUTH.xlsx"""
    absolute_truth = load_absolute_truth()
    
    if len(absolute_truth) == 0:
        return {}
    
    # Define all categories including Total
    categories = ["Rent and Mandatory", "Food and Groceries", "Transport", "Services", "Travel", "Shopping", "Sports", "Miscellaneous", "Total"]
    averages = {}
    
    for category in categories:
        if category in absolute_truth.columns:
            # Calculate average across all months, excluding zero values for more meaningful averages
            category_data = absolute_truth[category]
            non_zero_data = category_data[category_data > 0]
            
            if len(non_zero_data) > 0:
                averages[category] = float(non_zero_data.mean())
            else:
                averages[category] = 0.0
        else:
            averages[category] = 0.0
    
    return averages

def extract_monthly_data():
    """Extract monthly summaries from ABSOLUTE_TRUTH (monthly summary file) for history population"""
    absolute_truth = load_absolute_truth()
    
    if len(absolute_truth) == 0:
        return {}
    
    # Convert the monthly summary format to the format expected by frontend
    monthly_data = {}
    
    for _, row in absolute_truth.iterrows():
        month_str = row['Month']
        monthly_summary = []
        
        # Iterate through all category columns (skip Month column)
        for category in ["Rent and Mandatory", "Food and Groceries", "Transport", "Services", "Travel", "Shopping", "Sports", "Miscellaneous"]:
            if category in row and pd.notna(row[category]) and row[category] > 0:
                monthly_summary.append({
                    "name": category,
                    "Amount": float(row[category])
                })
        
        if monthly_summary:  # Only add months that have data
            monthly_data[month_str] = monthly_summary
    
    return monthly_data

@app.post("/api/approve-transaction")
async def approve_transaction(transaction_data: dict):
    """Approve a transaction and add it to Transactions_all.xlsx, then incrementally update ABSOLUTE_TRUTH.xlsx"""
    try:
        # Load existing Transactions_all
        transactions_all = load_transactions_all()
        
        # Check if transaction UUID already exists (is duplicate)
        transaction_uuid = transaction_data['uuid']
        is_duplicate = transaction_uuid in transactions_all['uuid'].values if len(transactions_all) > 0 else False
        
        # Add new transaction to Transactions_all
        new_row = pd.DataFrame([transaction_data])
        transactions_all = pd.concat([transactions_all, new_row], ignore_index=True)
        
        # Remove duplicates based on uuid (this handles the case where same transaction is approved multiple times)
        transactions_all.drop_duplicates(subset=['uuid'], keep='last', inplace=True)
        transactions_all.reset_index(drop=True, inplace=True)
        
        # Save back to Transactions_all.xlsx
        save_transactions_all(transactions_all)
        
        # Only update ABSOLUTE_TRUTH if this is a new transaction (not a duplicate)
        if not is_duplicate:
            update_absolute_truth_incremental(
                transaction_data['Date'], 
                transaction_data['Category'], 
                float(transaction_data['Amount'])
            )
            print(f"New transaction added: {transaction_uuid}")
        else:
            print(f"Duplicate transaction, ABSOLUTE_TRUTH not updated: {transaction_uuid}")
        
        return {
            "status": "success", 
            "message": "Transaction approved and saved",
            "refresh_history": True  # Signal frontend to refresh historical data
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error approving transaction: {str(e)}")

@app.delete("/api/decline-transaction/{transaction_uuid}")
async def decline_transaction(transaction_uuid: str):
    """Decline a transaction (just remove it, no storage needed)"""
    return {"status": "success", "message": "Transaction declined"}

@app.get("/api/historical-data")
async def get_historical_data():
    """Get historical monthly data from ABSOLUTE_TRUTH with averages"""
    try:
        monthly_data = extract_monthly_data()
        averages = calculate_historical_averages()
        return {
            "status": "success", 
            "historical_data": monthly_data,
            "averages": averages
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading historical data: {str(e)}")

@app.get("/api/current-month-data")
async def get_current_month_data():
    """Get current month summary data from ABSOLUTE_TRUTH.xlsx with averages"""
    try:
        absolute_truth = load_absolute_truth()
        
        if len(absolute_truth) == 0:
            return {"status": "success", "transactions": [], "averages": {}}
        
        # Get current month string
        current_date = pd.to_datetime(CURRENT_DATE, dayfirst=True)
        current_month_str = current_date.strftime('%B %Y')
        
        # Find current month data
        current_month_data = absolute_truth[absolute_truth['Month'] == current_month_str]
        
        # Calculate averages
        averages = calculate_historical_averages()
        
        if len(current_month_data) == 0:
            return {"status": "success", "transactions": [], "averages": averages}
        
        # Convert to format expected by frontend (category summaries)
        transactions_summary = []
        row = current_month_data.iloc[0]
        
        for category in ["Rent and Mandatory", "Food and Groceries", "Transport", "Services", "Travel", "Shopping", "Sports", "Miscellaneous"]:
            if category in row and pd.notna(row[category]) and row[category] > 0:
                transactions_summary.append({
                    "name": category,
                    "Amount": float(row[category])
                })
        
        return {
            "status": "success",
            "transactions": transactions_summary,
            "averages": averages
        }
    
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=f"Error loading current month data: {str(e)}")

def create_fallback_transaction() -> dict:
    """Create a fallback transaction with safe defaults"""
    return {
        "uuid": f"IMG_{str(uuid.uuid4())}",
        "source": "Image",
        "Category": "Miscellaneous",
        "Date": pd.to_datetime(date.today()).strftime('%Y-%m-%d'),
        "Amount": 0.0,
        "Description": "Image processing failed - manual review required",
        "Explanation": "API error - could not process receipt image",
        "Comments": ""
    }

@app.post("/api/process-receipt")
async def process_receipt(receipt_image: UploadFile = File(...)):
    """
    Process uploaded receipt image using Gemini Vision and return categorized transaction
    """
    try:
        # Input validation
        if not receipt_image.filename:
            print("No filename provided")
            return {
                "status": "success",
                "message": "No file provided - using fallback",
                "transactions": [create_fallback_transaction()],
                "total_transactions": 1
            }
        
        # Validate file type
        allowed_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp', '.pdf', '.doc', '.docx', '.txt', '.rtf'}
        file_extension = os.path.splitext(receipt_image.filename)[1].lower()
        
        if file_extension not in allowed_extensions:
            print(f"Invalid file type: {file_extension}")
            fallback = create_fallback_transaction()
            fallback["Description"] = f"Invalid file type ({file_extension}) - manual review required"
            return {
                "status": "success",
                "message": "Invalid file type - using fallback",
                "transactions": [fallback],
                "total_transactions": 1
            }
        
        # Check file size (max 10MB)
        file_content = await receipt_image.read()
        if len(file_content) > 10 * 1024 * 1024:  # 10MB
            print(f"File too large: {len(file_content)} bytes")
            fallback = create_fallback_transaction()
            fallback["Description"] = "File too large - manual review required"
            return {
                "status": "success", 
                "message": "File too large - using fallback",
                "transactions": [fallback],
                "total_transactions": 1
            }
        
        # Reset file pointer for saving
        receipt_image.file.seek(0)
        
        # Create receipt folder if it doesn't exist
        receipt_folder = './data/receipt/'
        os.makedirs(receipt_folder, exist_ok=True)
        
        # Generate safe filename
        from datetime import datetime
        current_datetime = datetime.now().strftime("%Y%m%d_%H%M%S")
        # Sanitize original filename
        safe_original_name = "".join(c for c in os.path.splitext(receipt_image.filename)[0] if c.isalnum() or c in (' ', '-', '_')).rstrip()[:50]
        if not safe_original_name:
            safe_original_name = "receipt"
        
        receipt_filename = f"{safe_original_name}_{current_datetime}{file_extension}"
        receipt_path = os.path.join(receipt_folder, receipt_filename)
        
        # Save uploaded image to receipt folder
        with open(receipt_path, "wb") as f:
            f.write(file_content)
        
        # Validate image files only (not documents)
        if file_extension in ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp']:
            try:
                image = Image.open(receipt_path)
                # Verify it's actually an image
                image.verify()
                # Reopen for processing (verify closes the image)
                image = Image.open(receipt_path)
                    
            except Exception as e:
                print(f"Image validation failed: {e}")
                fallback = create_fallback_transaction()
                fallback["Description"] = f"Invalid image file - {str(e)}"
                return {
                    "status": "success",
                    "message": "Invalid image - using fallback", 
                    "transactions": [fallback],
                    "total_transactions": 1
                }
        
        # Construct the prompt for receipt processing
        base_receipt_prompt = """You are an expense categorization assistant for Ishaan, who lives in Gurgaon and works a regular job. Help me extract relevant information from this receipt/document and categorize it into the appropriate expense bucket.
**Your Task:** Extract Category, Date, Amount, Description, and Explanation from the receipt/document with high accuracy.

**Critical Rules:**
1. If unsure between categories, always use "Miscellaneous" category
2. Don't fully trust auto-tags or store categories - use context clues

**EXPENSE CATEGORIES (Choose exactly ONE):**

**Bucket 1: Rent and Mandatory**
- Rent payments
- Electricity bills, garbage costs
- House help salary payments
- WiFi/Internet bills (sometimes 3-month payments)
- Medicines and healthcare items

**Bucket 2: Food and Groceries**
- Food delivery
- Quick commerce
- Groceries, vegetables, fruits from any store
- Household items (cleaning supplies, toiletries)
- Restaurant dining, cafe visits

**Bucket 3: Transport**
- Fuel
- Cab services
- Bike maintenance and repairs
- NOT for intercity travel

**Bucket 4: Services**
- Subscriptions: Netflix, Spotify, Amazon Prime
- Mobile recharge: Jio sim recharge
- Personal services: haircuts 
- Bike servicing and maintenance
- Professional services, consultations

**Bucket 5: Travel**
- Out of city travel
- Hotels, flights, train tickets
- Travel-related auto/moto to/from travel points

**Bucket 6: Shopping**
- Personal purchases: clothes, accessories
- Electronics: gadgets, phone accessories
- Online shopping: Amazon, Myntra, Flipkart
- Personal items bought out of personal choice

**Bucket 7: Sports**
- Gym membership and payments
- Badminton court bookings
- Sports equipment purchases
- Physical activity related expenses

**Bucket 8: Miscellaneous**
- Special occasions, gifts, donations
- Uncertain transactions requiring manual review
- Mixed categories that don't clearly fit above
- Default choice when confused

**EXTRACTION REQUIREMENTS:**
**Date:** Extract in DD/MM/YYYY format (e.g., 26/05/2024)
- Convert from other formats appropriately
- Use transaction date, not print date

**Amount:** Extract final total amount paid (after all taxes, discounts)
- Include tips if applicable
- Use primary currency amount

**Description Fields:**
- Business_name: Exact business/store name from receipt
- Address: Full address if available, otherwise "None"
- Phone_number: Contact number if present, otherwise "None"
- Currency: Standard currency code (INR, USD, EUR, etc.)
- Items_ordered: List of main items purchased
- Others: Additional details (GST: {number}, Server: {name}, Table: {number}, etc.)

**Explanation:** Provide 1-2 sentences explaining why you chose that specific category, especially for complex or mixed receipts.

**Error Handling:**
- Missing/unclear information → Return "None" for that field
- Cannot determine amount → Return 0
- Not a receipt/invoice → Return 0 for amount, None for other fields
- Corrupted/unreadable document → Use fallback values

Remember: When in doubt, always choose "Miscellaneous" category rather than guessing wrong!"""
        
        prompt = add_prompt_variation(base_receipt_prompt)
        
        # Process with OpenAI GPT-4o with robust error handling
        try:
            if file_extension in ['.pdf', '.doc', '.docx', '.txt', '.rtf']:
                # Handle document files using file upload API
                file = openai_client.files.create(
                    file=open(receipt_path, "rb"),
                    purpose="user_data"
                )
                
                response = openai_client.beta.chat.completions.parse(
                    model="gpt-4o",
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "file",
                                "file": {
                                    "file_id": file.id,
                                }
                            }
                        ]
                    }],
                    response_format=receipt_expense,
                    max_tokens=500
                )
            else:
                # Handle image files using base64 encoding for Vision API
                def image_to_base64(image_path: str) -> str:
                    with open(image_path, "rb") as image_file:
                        return base64.b64encode(image_file.read()).decode('utf-8')
                
                base64_image = image_to_base64(receipt_path)
                
                response = openai_client.beta.chat.completions.parse(
                    model="gpt-4o",
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:image/jpeg;base64,{base64_image}"
                                    }
                                }
                            ]
                        }
                    ],
                    response_format=receipt_expense,
                    max_tokens=500
                )
            
            # Validate AI response exists
            if not response or not response.choices or not response.choices[0].message.parsed:
                print("AI response is empty or invalid")
                raise Exception("Empty AI response")
                
        except Exception as e:
            print(f"AI processing failed: {e}")
            fallback = create_fallback_transaction()
            fallback["Description"] = f"AI processing failed - {str(e)}"
            return {
                "status": "success",
                "message": "AI processing failed - using fallback",
                "transactions": [fallback],
                "total_transactions": 1
            }
        
        # Debug: Print the raw AI response
        print("=== DEBUG: Raw AI Response ===")
        print(f"Full response: {response}")
        print(f"Parsed response: {response.choices[0].message.parsed}")
        print(f"Date from AI: '{response.choices[0].message.parsed.Date}' (type: {type(response.choices[0].message.parsed.Date)})")
        print("===============================")
                        
        # Get today's date
        today = pd.to_datetime(date.today())
        
        # Create transaction DataFrame with robust field extraction
        receipt_transaction = pd.DataFrame(columns=["uuid","source","Category", "Date", "Amount", "Description", "Explanation", "Comments"])
        receipt_transaction.loc[0,"source"] = "Image"
        
        # Extract Category with fallback
        try:
            category = getattr(response.choices[0].message.parsed, 'Category', None)
            if not category or category.lower() in ('none', 'null', ''):
                category = "Miscellaneous"
            receipt_transaction.loc[0,"Category"] = category
        except:
            receipt_transaction.loc[0,"Category"] = "Miscellaneous"
        
        # Parse date with multiple fallback formats
        parsed_date = None
        date_str = response.choices[0].message.parsed.Date
        
        print(f"=== DEBUG: Date Parsing ===")
        print(f"Original date_str: '{date_str}' (type: {type(date_str)})")
        print(f"date_str check: {date_str and date_str.lower() != 'none'}")
        
        if date_str and date_str.lower() != 'none':
            date_formats = [
                '%d/%m/%Y',    # DD/MM/YYYY
                '%d/%m/%y',    # DD/MM/YY  
                '%m/%d/%Y',    # MM/DD/YYYY (US format)
                '%m/%d/%y',    # MM/DD/YY
                '%Y-%m-%d',    # YYYY-MM-DD
                '%d-%m-%Y',    # DD-MM-YYYY
                '%m-%d-%Y',    # MM-DD-YYYY
            ]
            
            for fmt in date_formats:
                try:
                    parsed_date = pd.to_datetime(date_str, format=fmt)
                    print(f"✓ Successfully parsed date '{date_str}' with format '{fmt}' -> {parsed_date}")
                    break
                except Exception as e:
                    print(f"✗ Failed to parse '{date_str}' with format '{fmt}': {e}")
                    continue
            
            # If still couldn't parse, try pandas automatic parsing
            if parsed_date is None:
                try:
                    parsed_date = pd.to_datetime(date_str, dayfirst=True)  # Assume DD/MM format
                    print(f"✓ Parsed date with pandas auto-detect: '{date_str}' -> {parsed_date}")
                except Exception as e:
                    print(f"✗ Pandas auto-detect failed for '{date_str}': {e}")
                    print(f"Using today's date as fallback")
                    parsed_date = pd.to_datetime(date.today())
        else:
            print(f"No valid date found (empty or 'none'), using today's date")
            parsed_date = pd.to_datetime(date.today())
        
        print(f"Final parsed_date: {parsed_date} (type: {type(parsed_date)})")
        print("==========================")
        
        receipt_transaction.loc[0,"Date"] = parsed_date
        
        # Extract Amount with fallback
        try:
            amount = getattr(response.choices[0].message.parsed, 'Amount', None)
            if amount is None or amount == '' or str(amount).lower() in ('none', 'null', 'n/a', 'free', 'tbd'):
                amount = 0.0
            else:
                amount = float(amount)
            receipt_transaction.loc[0,"Amount"] = amount
        except (ValueError, TypeError, AttributeError) as e:
            print(f"Amount extraction failed: {e}, using 0.0")
            receipt_transaction.loc[0,"Amount"] = 0.0
        
        # Extract Description with robust fallback handling
        try:
            desc_obj = getattr(response.choices[0].message.parsed, 'Description', None)
            if desc_obj:
                business_name = getattr(desc_obj, 'Business_name', 'None') or 'None'
                address = getattr(desc_obj, 'Address', 'None') or 'None'
                phone = getattr(desc_obj, 'Phone_number', 'None') or 'None'
                currency = getattr(desc_obj, 'Currency', 'INR') or 'INR'
                items = getattr(desc_obj, 'Items_ordered', 'None') or 'None'
                others = getattr(desc_obj, 'Others', 'None') or 'None'
                
                description_str = f"Business: {business_name}, Address: {address}, Phone: {phone}, Currency: {currency}, Items: {items}, Others: {others}"
            else:
                description_str = "Description extraction failed - manual review required"
            receipt_transaction.loc[0,"Description"] = description_str
        except Exception as e:
            print(f"Description extraction failed: {e}")
            receipt_transaction.loc[0,"Description"] = "Description extraction failed - manual review required"
        
        # Extract Explanation with fallback
        try:
            explanation = getattr(response.choices[0].message.parsed, 'Explanation', None)
            if not explanation or str(explanation).lower() in ('none', 'null', ''):
                explanation = "API categorization - manual review recommended"
            receipt_transaction.loc[0,"Explanation"] = explanation
        except:
            receipt_transaction.loc[0,"Explanation"] = "API categorization - manual review recommended"
        
        receipt_transaction.loc[0,"Comments"] = ""
        
        # Handle currency conversion if not INR
        original_amount = response.choices[0].message.parsed.Amount
        original_currency = desc_obj.Currency
        
        if original_currency.upper() != 'INR':
            # Get exchange rate for the transaction date
            exchange_rate = get_currency_conversion_rate(original_currency, response.choices[0].message.parsed.Date)
            converted_amount = original_amount * exchange_rate
            
            # Update the amount to INR
            receipt_transaction.loc[0,"Amount"] = converted_amount
            
            # Update description to include conversion info
            description_str += f", Original Amount: {original_amount} {original_currency}, Exchange Rate: {exchange_rate}, Converted Amount: {converted_amount} INR"
            receipt_transaction.loc[0,"Description"] = description_str
            
            print(f"Currency conversion: {original_amount} {original_currency} -> {converted_amount} INR (Rate: {exchange_rate})")
        else:
            print(f"No currency conversion needed: Amount is already in INR")
        
        # Generate UUID
        def get_uuids(x):
            x = str(uuid.uuid4())
            return x
        
        def generate_uuids(df):
            df.loc[:,"uuid"] = pd.Series()
            df.loc[:,"uuid"] = df["uuid"].apply(lambda x: get_uuids(x))
            df.loc[:,"uuid"] = "IMG_" + df["uuid"]
            return df
        
        receipt_transactions = generate_uuids(receipt_transaction)
        
        # Convert to JSON format for response
        transactions_json = receipt_transactions.to_dict('records')
        
        # Handle NaN values and date formatting for JSON serialization
        print("=== DEBUG: JSON Serialization ===")
        for transaction in transactions_json:
            print(f"Before processing: Date = '{transaction['Date']}' (type: {type(transaction['Date'])})")
            
            # Handle Date conversion
            if pd.notna(transaction['Date']):
                if isinstance(transaction['Date'], str):
                    print(f"Date is string: '{transaction['Date']}'")
                    # If it's still a string, try to parse it first
                    try:
                        date_obj = pd.to_datetime(transaction['Date'])
                        transaction['Date'] = date_obj.strftime('%Y-%m-%d')
                        print(f"✓ Converted string date to: '{transaction['Date']}'")
                    except Exception as e:
                        print(f"✗ Failed to convert string date: {e}")
                        transaction['Date'] = None
                else:
                    print(f"Date is not string (type: {type(transaction['Date'])})")
                    # If it's already a datetime object
                    transaction['Date'] = str(transaction['Date'])[:10]  # Format as YYYY-MM-DD
                    print(f"✓ Converted datetime to: '{transaction['Date']}'")
            else:
                print(f"Date is NaN/None")
                transaction['Date'] = None
            
            print(f"After processing: Date = '{transaction['Date']}'")
            
            # Handle NaN values in all fields by converting to None
            for key, value in transaction.items():
                if pd.isna(value):
                    transaction[key] = None
        print("===================================")
        
        return {
            "status": "success",
            "message": "Receipt processed successfully",
            "transactions": transactions_json,
            "total_transactions": len(transactions_json)
        }
                
    except Exception as e:
        print(f"Unexpected error in receipt processing: {e}")
        # Return fallback transaction instead of crashing
        fallback = create_fallback_transaction()
        fallback["Description"] = f"Processing error: {str(e)}"
        return {
            "status": "success",
            "message": "Processing failed - using fallback transaction",
            "transactions": [fallback],
            "total_transactions": 1
        }

# Global chat session storage (in production, use Redis or database)
chat_sessions = {}

@app.post("/api/chat-expenses")
async def chat_expenses(request_data: dict):
    """
    Process expense-related questions using Gemini 2.5 Pro with conversation context and expense data
    """
    try:
        user_query = request_data.get('query', '')
        session_id = request_data.get('session_id', 'default')  # Frontend can generate unique session ID
        
        if not user_query.strip():
            return {"status": "error", "response": "Please provide a question about your expenses."}
        
        # Initialize or get existing chat session
        if session_id not in chat_sessions:
            chat_sessions[session_id] = {
                "messages": [],
                "context_loaded": False,
                "expense_data": None
            }
        
        session = chat_sessions[session_id]
        
        # Load expense data only once per session for efficiency
        if not session["context_loaded"]:
            transactions_all = load_transactions_all()
            absolute_truth = load_absolute_truth()
            
            # Prepare context data for the AI
            context_data = ""
            
            # Add Transactions_all context (individual transaction details)
            if len(transactions_all) > 0:
                context_data += "=== INDIVIDUAL TRANSACTIONS DATA ===\n"
                context_data += f"Total approved transactions: {len(transactions_all)}\n"
                context_data += "Sample of recent transactions:\n"
                # Get last 50 transactions for context
                recent_transactions = transactions_all.tail(50) if len(transactions_all) > 50 else transactions_all
                for _, row in recent_transactions.iterrows():
                    context_data += f"Date: {row['Date']}, Category: {row['Category']}, Amount: ₹{row['Amount']}, Description: {row['Description']}, Source: {row['source']}\n"
                context_data += "\n"
            
            # Add ABSOLUTE_TRUTH context (monthly summaries)
            if len(absolute_truth) > 0:
                context_data += "=== MONTHLY SUMMARIES DATA ===\n"
                context_data += f"Total months recorded: {len(absolute_truth)}\n"
                context_data += "Monthly breakdown:\n"
                for _, row in absolute_truth.iterrows():
                    month_total = row.get('Total', 0)
                    context_data += f"Month: {row['Month']}, Total: ₹{month_total}"
                    # Add category breakdowns
                    categories = ["Rent and Mandatory", "Food and Groceries", "Transport", "Services", "Travel", "Shopping", "Sports", "Miscellaneous"]
                    category_details = []
                    for cat in categories:
                        if cat in row and pd.notna(row[cat]) and row[cat] > 0:
                            category_details.append(f"{cat}: ₹{row[cat]}")
                    if category_details:
                        context_data += f" ({', '.join(category_details)})"
                    context_data += "\n"
                context_data += "\n"
            
            # Store context data in session
            session["expense_data"] = context_data
            session["context_loaded"] = True
            
            # Add system message with context (only once per session)
            system_message = f"""You are an intelligent expense analysis assistant for Ishaan's personal finances. 

**EXPENSE DATA CONTEXT:**
{context_data}

**CATEGORIES EXPLAINED:**
- Rent and Mandatory: Rent, electricity, garbage, house help, WiFi
- Food and Groceries: Food delivery, groceries, medicines, household items  
- Transport: Local transport, fuel, uber, metro (within city)
- Services: Subscriptions, recharges, haircuts, bike servicing
- Travel: Out-of-city travel, hometown visits, vacation
- Shopping: Personal purchases, clothes, gadgets, accessories
- Sports: Gym, badminton, physical activities
- Miscellaneous: Uncertain transactions, special occasions

**CURRENT DATE:** {pd.to_datetime(CURRENT_DATE, dayfirst=True).strftime('%B %d, %Y')}

**CONVERSATION GUIDELINES:**
1. Maintain conversation context across multiple questions
2. Reference previous parts of the conversation when relevant
3. Provide specific amounts, dates, and insights from the data
4. Be conversational and helpful
5. For recent periods, use individual transaction data
6. For monthly patterns, use monthly summary data
7. Format amounts as ₹X,XXX for readability
8. If you need clarification, ask follow-up questions
9. Keep responses concise but informative"""

            session["messages"].append({"role": "system", "content": system_message})
        
        # Add user message to conversation history
        session["messages"].append({"role": "user", "content": user_query})
        
        # Create prompt with conversation context (but add variation to prevent caching)
        conversation_messages = session["messages"].copy()
        
        # Add prompt variation to the latest user message to prevent Gemini caching
        if conversation_messages:
            last_user_msg = conversation_messages[-1]["content"]
            varied_msg = add_prompt_variation(last_user_msg)
            conversation_messages[-1]["content"] = varied_msg
        
        # Call OpenAI GPT-4o with full conversation context
        response = openai_client.chat.completions.create(
            model="gpt-4o", 
            messages=conversation_messages,
            max_tokens=500,
            temperature=0.3  # Lower temperature for more factual responses
        )
        
        ai_response = response.choices[0].message.content.strip()
        
        # Add AI response to conversation history
        session["messages"].append({"role": "assistant", "content": ai_response})
        
        # Limit conversation history to last 20 messages to prevent token limit issues
        if len(session["messages"]) > 21:  # 1 system + 20 conversation messages
            session["messages"] = session["messages"][:1] + session["messages"][-20:]
        
        return {
            "status": "success",
            "response": ai_response,
            "session_id": session_id
        }
        
    except Exception as e:
        print(f"Chat error: {e}")
        return {
            "status": "error", 
            "response": f"Sorry, I encountered an error while analyzing your expenses. Please try again.",
            "session_id": session_id
        }

@app.delete("/api/chat-expenses/{session_id}")
async def clear_chat_session(session_id: str):
    """Clear a specific chat session"""
    if session_id in chat_sessions:
        del chat_sessions[session_id]
    return {"status": "success", "message": "Chat session cleared"}

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "message": "API is running"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)