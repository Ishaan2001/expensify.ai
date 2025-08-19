import React, { useState, useEffect } from 'react';
import { Transaction, ExpenseCategory } from '../types';
import { CATEGORIES } from '../constants';

interface TransactionModalProps {
  isOpen: boolean;
  onClose: () => void;
  transaction: Transaction | null;
  onSave: (updatedTransaction: Transaction) => void;
  mode: 'view' | 'edit';
}

const TransactionModal: React.FC<TransactionModalProps> = ({ isOpen, onClose, transaction, onSave, mode }) => {
  const [formData, setFormData] = useState<Transaction | null>(transaction);

  useEffect(() => {
    setFormData(transaction);
  }, [transaction]);

  if (!isOpen || !transaction) return null;

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    if (formData) {
      const { name, value } = e.target;
      // Ensure Amount is stored as a number to prevent calculation errors
      const newValue = name === 'Amount' ? parseFloat(value) || 0 : value;
      setFormData({ ...formData, [name]: newValue });
    }
  };

  const handleSave = () => {
    if (formData) {
      onSave(formData);
    }
  };

  const renderField = (label: string, value: React.ReactNode) => (
    <div className="mb-4">
      <p className="text-sm font-bold text-neutral-400">{label}</p>
      <p className="text-neutral-200">{value}</p>
    </div>
  );

  return (
    <div className="fixed inset-0 bg-black bg-opacity-70 flex items-center justify-center z-50">
      <div className="bg-neutral-900 rounded-lg shadow-xl p-6 w-full max-w-md mx-4">
        <h2 className="text-xl font-bold mb-4 text-white">
          {mode === 'edit' ? 'Modify Transaction' : 'Transaction Details'}
        </h2>
        
        {mode === 'view' ? (
          <div>
            {renderField('UUID', transaction.uuid)}
            {renderField('Amount', `₹${transaction.Amount.toLocaleString()}`)}
            {renderField('Date', new Date(transaction.Date).toDateString())}
            {renderField('Category', transaction.Category)}
            {renderField('Source', transaction.source)}
            {renderField('Description', transaction.Description || 'N/A')}
            {renderField('Explanation', transaction.Explanation || 'N/A')}
            {renderField('Comments', transaction.Comments || 'N/A')}
          </div>
        ) : (
          <form onSubmit={(e) => { e.preventDefault(); handleSave(); }}>
            <div className="mb-4">
              <label className="block text-sm font-bold text-neutral-400 mb-2" htmlFor="Amount">Amount</label>
              <input type="number" name="Amount" id="Amount" value={formData?.Amount || ''} onChange={handleInputChange} className="w-full bg-neutral-800 text-white p-2 rounded border border-neutral-700" />
            </div>
            <div className="mb-4">
              <label className="block text-sm font-bold text-neutral-400 mb-2" htmlFor="Category">Category</label>
              <select name="Category" id="Category" value={formData?.Category} onChange={handleInputChange} className="w-full bg-neutral-800 text-white p-2 rounded border border-neutral-700">
                {CATEGORIES.map(cat => <option key={cat} value={cat}>{cat}</option>)}
              </select>
            </div>
            <div className="mb-4">
              <label className="block text-sm font-bold text-neutral-400 mb-2" htmlFor="Comments">Comments</label>
              <textarea name="Comments" id="Comments" value={formData?.Comments || ''} onChange={handleInputChange} className="w-full bg-neutral-800 text-white p-2 rounded border border-neutral-700" rows={3}></textarea>
            </div>
          </form>
        )}
        
        <div className="mt-6 flex justify-end space-x-4">
          <button onClick={onClose} className="bg-neutral-700 hover:bg-neutral-600 text-white font-bold py-2 px-4 rounded transition-colors">
            Close
          </button>
          {mode === 'edit' && (
            <button onClick={handleSave} className="bg-orange-500 hover:bg-orange-600 text-white font-bold py-2 px-4 rounded transition-colors">
              Save Changes
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

export default TransactionModal;