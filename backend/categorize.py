import pandas as pd
from configs.settings import *
import numpy as np
from openai import OpenAI
from dotenv import load_dotenv
from pydantic import BaseModel
import os
from pydantic import BaseModel
from typing import List

load_dotenv(override=True)
api_key = os.getenv('GEMINI_API_KEY')
gemini = OpenAI(api_key=api_key, base_url="https://generativelanguage.googleapis.com/v1beta/openai/" )

splt = pd.read_parquet(f"./data/processed/splitwise/splitwise_{CURRENT_DATE}.parquet")
paytm = pd.read_parquet(f"./data/processed/paytm/paytm_{CURRENT_DATE}.parquet")
sbi = pd.read_parquet(f"./data/processed/sbi_cc/sbi_{CURRENT_DATE}.parquet")

splt = splt[
                (splt["Date"] >=  pd.to_datetime(PREV_DATE,dayfirst=True))\
                 & (splt["Date"] < pd.to_datetime(CURRENT_DATE,dayfirst=True))
            ].reset_index(drop=True)

paytm = paytm[
                (paytm["datetime"] >=  pd.to_datetime(PREV_DATE,dayfirst=True))\
                 & (paytm["datetime"] < pd.to_datetime(CURRENT_DATE,dayfirst=True))
            ].reset_index(drop=True)

sbi = sbi[
                (sbi["Date"] >=  pd.to_datetime(PREV_DATE,dayfirst=True))\
                 & (sbi["Date"] < pd.to_datetime(CURRENT_DATE,dayfirst=True))
            ].reset_index(drop=True)


def find_and_delete_in_paytm(trans, paytm):
    prompt = "Help me match a given transaction of a splitwise expense from a list of transactions of paytm,"
    prompt +=  " so that the expenses doesnt get double recorded. Transaction can or cannot match."
    prompt += "#Instructions\n"
    prompt += "- Use the columns of date, amount, transaction details, and inbuilt tags used by paytm to match expense. The inbuilt tags are many times false also, so give less weightage to that\n"
    prompt += "- Mind it that date can or cannot match, for all cases - splitwise expense date >= paytm expense date, as first the transaction happens"
    prompt += " and after that only a transaction is registered on splitwise\n"
    prompt += "- Sometimes the amount can be rounded off like 219 will be made an even number like 220 or 218 for easy split between two, but rounding off will be for maximum 1 or 2 rs."
    prompt += "#Example\n"
    prompt += "A transaction of 215 rs on my debit card to zomato on 2nd June will match the expense of 215 rs on my splitwise with description being"
    prompt += "Chicken tikka party. You have to smartly judge for close by date, category and description and ofcourse amount\n"
    prompt += "#Output - Only return the uuid of the sbi transaction if matched and -1 if nothing matches, and nothing else, no fillers, no preamble or context"
    prompt += f"\n#Splitwise transaction\nAmount: {trans.Cost}, Date: {trans.Date}, Description: {trans.Description}\n"
    prompt += "Here are my paytm transaction list\n"

    for trans_upi in paytm.iterrows():
        prompt += f"UUID: {trans_upi[1].uuid}, Date: {trans_upi[1].datetime}, Description: Transaction Details - {trans_upi[1]["Transaction Details"]}, Tags - {trans_upi[1]["Tags"]},  Amount: {abs(trans_upi[1].Amount)}\n"
    
    messages = [{"role":"user","content":prompt}]
    response = gemini.chat.completions.create(model="gemini-2.5-flash", messages=messages)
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
    prompt = "Help me match a given transaction of a splitwise expense from a list of transactions of credit card expenses,"
    prompt +=  " so that the expenses doesnt get double recorded. Transaction can or cannot be matched."
    prompt += "#Instructions\n"
    prompt += "- Use the columns of date, amount, and description to match expense\n"
    prompt += "- Mind it that date can or cannot match, for all cases - splitwise expense date >= sbi expense date, as first the transaction happens"
    prompt += " and after that only a transaction is registered on splitwise\n"
    prompt += "- Sometimes the amount can be rounded off like 219 will be made an even number like 220 or 218 for easy split between two, but rounding off will be for maximum 1 or 2 rs."
    prompt += "#Example\n"
    prompt += "A transaction of 215 rs on my debit card to zomato on 2nd June will match the expense of 215 rs on my splitwise with description being"
    prompt += "Chicken tikka party. You have to smartly judge for close by date, category and description and ofcourse amount\n"
    prompt += "#Output - Only return the uuid of the sbi transaction if matched and -1 if nothing matches, and nothing else, no fillers, no preamble or context"
    prompt += f"\n#Splitwise transaction\nAmount: {trans.Cost}, Date: {trans.Date}, Description: {trans.Description}\n"
    prompt += "Here are my sbi transaction list\n"

    for trans_cc in sbi.iterrows():
        prompt += f"UUID: {trans_cc[1].uuid}, Date: {trans_cc[1].Date}, Payment_made_to: {trans_cc[1].Description}, Amount: {trans_cc[1].Amount}\n"
    
    messages = [{"role":"user","content":prompt}]
    response = gemini.chat.completions.create(model="gemini-2.5-flash", messages=messages)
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
    #TO BE FILLED LATER FOR TESTING ONCE SBI STATEMENT COMES
    temp_pbm = pbm.copy()
    for trans in temp_pbm.iterrows():
        (sbi,matched) = find_and_delete_in_sbi(trans[1], sbi) 
        if not matched:
            (paytm,matched) = find_and_delete_in_paytm(trans[1],paytm)
        
        if matched:
            pbm = pbm[pbm["uuid"] != trans[1].uuid]
            pbm.reset_index(drop=True, inplace=True)
    
    return pbm, sbi, paytm

pbm = splt.loc[splt["paid_by_me"] == True,:]
(pbm, sbi, paytm) = find_and_delete_in_other(pbm, sbi, paytm)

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
4. Don't fully trust Paytm's auto-tags - use context clues"""



class expense(BaseModel):
    uuid: str
    category: str
    confidence: str
    explanation: str


class expenses(BaseModel):
    response: List[expense]

splt_message = ""
for _,row in splt.iterrows():
    splt_message += f"##Transaction{_+1}: UUID - {row["uuid"]}, Date - {row["Date"]},Description - {row["Description"]}, Amount - {row["Cost"]}\n"

splitwise_prompt = f"These below are my splitwise expenses, help me categorize them into 8 given buckets. "
splitwise_prompt += "\n##Buckets:\n\
#Bucket1: Rent and Mandatory - This includes rent (sometimes security also if shifted to a new flat), electricity cost, garbage cost, househelp salary and wifi cost though wifi payment we sometimes do for 3 months or sometimes every month. \
\n#Bucket2: Food and Groceries - This includes expenses related to food, groceries, medicines, or any other household items. All expenses incurred while ordering food from zomato, or swiggy or grocery ordering through the quick commerce apps or any other item bought for household etc goes here.\
\n#Bucket3: Transport - All expenses related to internal transport in gurgaon or delhi goes here, including fuel cost for my bike and all cab/auto/moto services using apps like uber and rapido or metro payment etc \
\n#Bucket4: Services - All service related things which needs subscription and that dont go in food, groceries bucket go here. For example my monthly netflix subscription, haircut, my prepaid jio sim recharge, or any other payments like these for example bike servicing etc.\
\n#Bucket5: Travel - This is for expenses that are related to out of gurgaon(NCR area) travel like my frequent visits to my hometown yamunanagar or out of town travel for vacation etc.\
\n#Bucket6: Shopping - If I buy anything out of my own will like clothes, accessories, gadgets etc using online or offline stores like amazon, myntra etc, then these payments are kept in this bucket\
\n#Bucket7: Sports - This is for expenses incurred due to physical activity or court bookings etc. Some examples are gym payments, badminton court bookings etc.\
\n#Bucket8: Ask - For all the expenses that cant be categorised in the above categories for which I will manually decide"
splitwise_prompt += "If you are unsure for the category bucket, put it in Ask category which means"
splitwise_prompt += "that you will ask me for the category. You will be given a list of transactions"
splitwise_prompt += 'and each transaction contains 3 values - uuid, description put up on splitwise'
splitwise_prompt += 'and amount. Here are the transactions -\n'
splitwise_prompt += f"{splt_message}"
splitwise_prompt += 'Please respond in the provided format only with uuid, category, and a one liner explanation'
splitwise_prompt += 'Bucket name which is category should only be one of the 8 buckets name provided and nothing else. Be careful as the bucket name should be consistent out of given buckets and nothing else'
splitwise_prompt += "for why you categorized this into that specific bucket. I want only this in response and nothing"
splitwise_prompt += "else and no other prefillers or context setting information."

messages = [{"role":"system","content":system_prompt},{"role":"user","content":splitwise_prompt}]
response = gemini.beta.chat.completions.parse(model="gemini-2.5-flash", messages=messages, response_format=expenses)

for expense in response.choices[0].message.parsed.response:
    splt.loc[(splt["uuid"] == expense.uuid),"Category"] = expense.category
    splt.loc[(splt["uuid"] == expense.uuid),"Explanation"] = expense.explanation

paytm = paytm[paytm["Amount"] < 0]
paytm.reset_index(drop=True, inplace=True)
paytm['Amount'] = abs(paytm["Amount"])

paytm_transactions = ""
for _,row in paytm.iterrows():
    paytm_transactions += f"- Transaction{_+1}: **UUID: {row["uuid"]}**, **Datetime: {row["datetime"]}**, **Amount: {row["Amount"]}**, **Transaction Details: {row["Transaction Details"]}**, **Remarks: {row["Remarks"]}**, **Tags: {row["Tags"]}** \n"

paytm_prompt = f"""Categorize these Paytm transactions into the appropriate buckets:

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
- BlaBlaCar return trips to gurgaon(₹550-600) mostly on Mondays (rarely tuesdays), around 10-11 am followed by transport till flat
- Auto/moto to/from travel points

**Bucket 6: Shopping**
- Personal purchases: clothes, gadgets, accessories
- Amazon, Myntra, etc.

**Bucket 7: Sports**
- Gym, badminton court bookings, physical activities

**Bucket 8: Ask**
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
Category: [exact bucket name or "Ask"]
Confidence: [0-100]
Reason for chosing: [one-line explanation]

## FINAL REMINDERS:
- Use only the exact 8 bucket names listed above
- When in even slight doubt, choose "Ask"
- Large or even slightly mysterious amounts → "Ask" category
- Focus on transaction details and context clues over auto-tags
"""

messages = [{"role":"system","content":system_prompt},{"role":"user","content":paytm_prompt}]
response = gemini.beta.chat.completions.parse(model="gemini-2.5-pro", messages=messages, response_format=expenses)

for expense in response.choices[0].message.parsed.response:
    paytm.loc[(paytm["uuid"] == expense.uuid),"Category"] = expense.category
    paytm.loc[(paytm["uuid"] == expense.uuid),"Explanation"] = expense.explanation
    print(expense)

sbi_message = ""
for _,row in sbi.iterrows():
    sbi_message += f"##Transaction{_+1}: UUID - {row["uuid"]}, Date - {row["Date"]}, Description - {row["Description"]}, Amount - {row["Amount"]}\n"

sbi_prompt = f"These below are my personal sbi credit card expenses, help me categorize them into 8 given buckets. "
sbi_prompt += "\n##Buckets:\n\
#Bucket1: Rent and Mandatory - This includes rent (sometimes security also if shifted to a new flat), electricity cost, garbage cost, househelp salary and wifi cost though wifi payment we sometimes do for 3 months or sometimes every month. \
\n#Bucket2: Food and Groceries - This includes expenses related to food, groceries, medicines, or any other household items. All expenses incurred while ordering food from zomato, or swiggy or grocery ordering through the quick commerce apps or any other item bought for household etc goes here.\
\n#Bucket3: Transport - All expenses related to internal transport in gurgaon or delhi goes here, including fuel cost for my bike and all cab/auto/moto services using apps like uber and rapido or metro payment etc \
\n#Bucket4: Services - All service related things which needs subscription and that dont go in food, groceries bucket go here. For example my monthly netflix subscription, haircut, my prepaid jio sim recharge, or any other payments like these for example bike servicing etc.\
\n#Bucket5: Travel - This is for expenses that are related to out of gurgaon(NCR area) travel like my frequent visits to my hometown yamunanagar or out of town travel for vacation etc.\
\n#Bucket6: Shopping - If I buy anything out of my own will like clothes, accessories, gadgets etc using online or offline stores like amazon, myntra etc, then these payments are kept in this bucket\
\n#Bucket7: Sports - This is for expenses incurred due to physical activity or court bookings etc. Some examples are gym payments, badminton court bookings etc.\
\n#Bucket8: Ask - For all the expenses that cant be categorised in the above categories for which I will manually decide"
sbi_prompt += "If you are unsure for the category bucket, put it in Ask category which means"
sbi_prompt += "that you will ask me for the category. You will be given a list of transactions"
sbi_prompt += 'and each transaction contains 3 values - uuid, description put up on splitwise'
sbi_prompt += 'and amount. Here are the transactions -\n'
sbi_prompt += f"{sbi_message}"
sbi_prompt += 'Please respond in the provided format only with uuid, category, and a one liner explanation'
sbi_prompt += 'Bucket name which is category should only be one of the 8 buckets name provided and nothing else. Be careful as the bucket name should be consistent out of given buckets and nothing else'
sbi_prompt += "for why you categorized this into that specific bucket. I want only this in response and nothing"
sbi_prompt += "else and no other prefillers or context setting information."

messages = [{"role":"system","content":system_prompt},{"role":"user","content":sbi_prompt}]
response = gemini.beta.chat.completions.parse(model="gemini-2.5-flash", messages=messages, response_format=expenses)

for expense in response.choices[0].message.parsed.response:
    sbi.loc[(sbi["uuid"] == expense.uuid),"Category"] = expense.category
    sbi.loc[(sbi["uuid"] == expense.uuid),"Explanation"] = expense.explanation
    print(expense)

paytm.rename(columns = {'datetime':'Date'},inplace=True)
paytm["Description"] = [ f"Transaction Details: {str(row["Transaction Details"])}, Remarks: {row["Remarks"]}, Tags: {row["Tags"]}" for _,row in paytm.iterrows()]

paytm["source"] = "Paytm"
paytm = paytm[["uuid","source","Category","Date","Amount","Description","Explanation"]]

splt["source"] = "Splitwise"
splt["Description"] = [ f"Description: {str(row["Description"])}, Cost: {str(row["Cost"])}, Paid_by_me: {str(row["paid_by_me"])}" for _,row in splt.iterrows()]
splt = splt[["uuid","source","Category","Date","Amount","Description","Explanation"]]

sbi["source"] = "SBI"
sbi["Description"] = [ f"Description: {str(row["Description"])}, Type: {str(row["Type"])}" for _,row in sbi.iterrows()]
sbi = sbi[["uuid","source","Category","Date","Amount","Description","Explanation"]]

transactions_all = pd.concat([splt,paytm,sbi])
transactions_all.loc[:,"Amount"] = abs(transactions_all["Amount"])
transactions_all.reset_index(drop=True,inplace=True)

transactions_all["Comments"] = ""

transactions_all.to_excel(f"./output/Transactions_{CURRENT_DATE}.xlsx",index=False)


    
    