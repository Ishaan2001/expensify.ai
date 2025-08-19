import React, { useState, useRef, useEffect } from 'react';
import { Transaction } from '../types';
import { CheckIcon, XIcon, DotsVerticalIcon } from '../constants';

interface TransactionCardProps {
  transaction: Transaction;
  onApprove: (uuid: string) => void;
  onDecline: (uuid:string) => void;
  onView: (transaction: Transaction) => void;
  onEdit: (transaction: Transaction) => void;
  onAddComment: (transaction: Transaction) => void;
}

const TransactionCard: React.FC<TransactionCardProps> = ({ transaction, onApprove, onDecline, onView, onEdit, onAddComment }) => {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, []);

  return (
    <div className="bg-neutral-900 p-4 rounded-lg shadow-md flex items-center justify-between animate-fade-in">
      <div className="flex-grow">
        <div className="flex items-center gap-2 mb-1">
            <p className="font-bold text-lg text-white">{transaction.Category}</p>
            <span className="text-xs bg-neutral-800 text-neutral-400 font-medium px-2 py-0.5 rounded-full">{transaction.source}</span>
        </div>
        <p className="text-sm text-neutral-400">{new Date(transaction.Date).toDateString()}</p>
      </div>
      <div className="flex items-center space-x-2">
        <p className="text-xl font-bold text-white mr-4">{`₹${transaction.Amount.toLocaleString()}`}</p>
        <button onClick={() => onApprove(transaction.uuid)} className="p-2 rounded-full bg-green-600 text-white hover:bg-green-500 transition-colors">
          <CheckIcon />
        </button>
        <button onClick={() => onDecline(transaction.uuid)} className="p-2 rounded-full bg-red-700 text-white hover:bg-red-600 transition-colors">
          <XIcon />
        </button>
        <div className="relative" ref={menuRef}>
          <button onClick={() => setMenuOpen(!menuOpen)} className="p-2 rounded-full bg-neutral-700 text-white hover:bg-neutral-600 transition-colors">
            <DotsVerticalIcon />
          </button>
          {menuOpen && (
            <div className="absolute right-0 mt-2 w-48 bg-neutral-800 rounded-md shadow-lg z-10">
              <ul className="py-1">
                <li><a href="#" onClick={(e) => { e.preventDefault(); onAddComment(transaction); setMenuOpen(false); }} className="block px-4 py-2 text-sm text-neutral-200 hover:bg-neutral-700">Add Comment</a></li>
                <li><a href="#" onClick={(e) => { e.preventDefault(); onEdit(transaction); setMenuOpen(false); }} className="block px-4 py-2 text-sm text-neutral-200 hover:bg-neutral-700">Modify</a></li>
                <li><a href="#" onClick={(e) => { e.preventDefault(); onView(transaction); setMenuOpen(false); }} className="block px-4 py-2 text-sm text-neutral-200 hover:bg-neutral-700">See More Details</a></li>
              </ul>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default TransactionCard;