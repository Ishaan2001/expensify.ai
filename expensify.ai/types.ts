// This declaration is necessary to inform TypeScript about the XLSX global variable
// loaded from the CDN script in index.html.
declare var XLSX: any;

export enum ExpenseCategory {
  RentAndMandatory = 'Rent and Mandatory',
  FoodAndGroceries = 'Food and Groceries',
  Transport = 'Transport',
  Travel = 'Travel',
  Services = 'Services',
  Shopping = 'Shopping',
  Sports = 'Sports',
  Miscellaneous = 'Miscellaneous',
}

export interface Transaction {
  uuid: string;
  source: 'Paytm' | 'SBI' | 'Splitwise';
  Category: ExpenseCategory;
  Date: string; // Storing as string from Excel, can be parsed to Date object
  Amount: number;
  Description: string;
  Explanation: string;
  Comments: string;
}

export interface CategorizedExpense {
  name: ExpenseCategory | 'Total';
  Amount: number;
}

export interface HistoricalData {
  [monthYear: string]: CategorizedExpense[]; // e.g., "July 2024"
}