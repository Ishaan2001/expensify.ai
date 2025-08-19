import React from 'react';
import { ExpenseCategory } from './types';

export const CATEGORIES: ExpenseCategory[] = [
  ExpenseCategory.RentAndMandatory,
  ExpenseCategory.FoodAndGroceries,
  ExpenseCategory.Transport,
  ExpenseCategory.Travel,
  ExpenseCategory.Services,
  ExpenseCategory.Shopping,
  ExpenseCategory.Sports,
  ExpenseCategory.Miscellaneous,
];

// Rainbow color scheme for categories
export const CATEGORY_COLORS: Record<ExpenseCategory, string> = {
  [ExpenseCategory.RentAndMandatory]: '#ef4444', // Red
  [ExpenseCategory.FoodAndGroceries]: '#f97316', // Orange
  [ExpenseCategory.Travel]: '#eab308', // Yellow
  [ExpenseCategory.Transport]: '#22c55e', // Green
  [ExpenseCategory.Services]: '#3b82f6', // Blue
  [ExpenseCategory.Shopping]: '#6366f1', // Indigo
  [ExpenseCategory.Sports]: '#8b5cf6', // Violet
  [ExpenseCategory.Miscellaneous]: '#ec4899', // Pink/Magenta
};

export const CheckIcon = () => (
  <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
  </svg>
);

export const XIcon = () => (
  <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
  </svg>
);

export const DotsVerticalIcon = () => (
  <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 5v.01M12 12v.01M12 19v.01" />
  </svg>
);

export const UploadIcon = () => (
  <svg xmlns="http://www.w3.org/2000/svg" className="h-6 w-6 mr-2" fill="none" viewBox="0 0 24 24" stroke="currentColor">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
  </svg>
);