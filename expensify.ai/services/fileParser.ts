import { Transaction, ExpenseCategory } from '../types';

// This declaration is necessary to inform TypeScript about the XLSX global variable
// loaded from the CDN script in index.html.
declare var XLSX: any;

const isValidCategory = (category: any): category is ExpenseCategory => {
  return Object.values(ExpenseCategory).includes(category);
};

export const parseExcelFile = (file: File): Promise<Transaction[]> => {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();

    reader.onload = (event) => {
      try {
        const data = event.target?.result;
        const workbook = XLSX.read(data, { type: 'binary', cellDates: true });
        const sheetName = workbook.SheetNames[0];
        const worksheet = workbook.Sheets[sheetName];
        const json: any[] = XLSX.utils.sheet_to_json(worksheet);

        const transactions: Transaction[] = json.map((row, index) => {
          if (!row.uuid || !row.Date || row.Amount === undefined) {
            throw new Error(`Row ${index + 2} is missing required fields (uuid, Date, Amount).`);
          }

          const category = isValidCategory(row.Category) ? row.Category : ExpenseCategory.Miscellaneous;
          
          return {
            uuid: String(row.uuid),
            source: row.source || 'Unknown',
            Category: category,
            Date: new Date(row.Date).toLocaleDateString('en-CA'), // YYYY-MM-DD format
            Amount: Number(row.Amount),
            Description: row.Description || '',
            Explanation: row.Explanation || '',
            Comments: row.Comments || '',
          };
        });
        
        resolve(transactions);
      } catch (error) {
        console.error("Error parsing Excel file:", error);
        reject(error);
      }
    };

    reader.onerror = (error) => {
      reject(error);
    };

    reader.readAsBinaryString(file);
  });
};