import React, { useState, useEffect, useMemo, useRef } from 'react';
import { Transaction, CategorizedExpense, HistoricalData, ExpenseCategory, CategoryAverages } from './types';
// import { parseExcelFile } from './services/fileParser'; // No longer needed
import { CATEGORIES } from './constants';
import WaterfallChart from './components/WaterfallChart';
import TransactionCard from './components/TransactionCard';
import TransactionModal from './components/TransactionModal';
import Navbar from './components/Navbar';
import ExpensesChatbot from './components/ExpensesChatbot';
import { UploadIcon } from './constants';
import { useSwipeable } from 'react-swipeable';

// Mock data for demonstration purposes
const MOCK_HISTORY: HistoricalData = {
    "July 2024": [
        { name: ExpenseCategory.RentAndMandatory, Amount: 50000 },
        { name: ExpenseCategory.FoodAndGroceries, Amount: 15000 },
        { name: ExpenseCategory.Transport, Amount: 5000 },
        { name: ExpenseCategory.Shopping, Amount: 8000 },
        { name: ExpenseCategory.Services, Amount: 3000 },
        { name: ExpenseCategory.Travel, Amount: 12000 },
        { name: ExpenseCategory.Sports, Amount: 2000 },
        { name: ExpenseCategory.Miscellaneous, Amount: 1500 },
    ],
    "June 2024": [
        { name: ExpenseCategory.RentAndMandatory, Amount: 50000 },
        { name: ExpenseCategory.FoodAndGroceries, Amount: 12000 },
        { name: ExpenseCategory.Transport, Amount: 6000 },
        { name: ExpenseCategory.Shopping, Amount: 3000 },
        { name: ExpenseCategory.Services, Amount: 2500 },
        { name: ExpenseCategory.Miscellaneous, Amount: 1000 },
    ]
};

const App: React.FC = () => {
    const [view, setView] = useState<'main' | 'history'>('main');
    const [pendingTransactions, setPendingTransactions] = useState<Transaction[]>([]);
    const [currentMonthData, setCurrentMonthData] = useState<CategorizedExpense[]>([]);
    const [historicalData, setHistoricalData] = useState<HistoricalData>(MOCK_HISTORY);
    const [averages, setAverages] = useState<CategoryAverages>({});
    const [lastModified, setLastModified] = useState<Date | null>(null);
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const [isModalOpen, setIsModalOpen] = useState(false);
    const [modalMode, setModalMode] = useState<'view' | 'edit'>('view');
    const [selectedTransaction, setSelectedTransaction] = useState<Transaction | null>(null);

    const paytmFileRef = useRef<HTMLInputElement>(null);
    const sbiFileRef = useRef<HTMLInputElement>(null);
    const splitwiseFileRef = useRef<HTMLInputElement>(null);
    const receiptFileRef = useRef<HTMLInputElement>(null);
    
    const [selectedFiles, setSelectedFiles] = useState<{
        paytm: File | null;
        sbi: File | null;
        splitwise: File | null;
    }>({ paytm: null, sbi: null, splitwise: null });

    const [receiptFile, setReceiptFile] = useState<File | null>(null);
    const [currentSlide, setCurrentSlide] = useState(0);
    const [isProcessingReceipt, setIsProcessingReceipt] = useState(false);

    const loadCurrentMonthData = async () => {
        try {
            const response = await fetch('http://localhost:8000/api/current-month-data');
            if (response.ok) {
                const result = await response.json();
                // Backend now returns category summaries directly with averages
                setCurrentMonthData(result.transactions || []);
                setAverages(result.averages || {});
            }
        } catch (err) {
            console.error('Failed to load current month data:', err);
        }
    };

    const loadHistoricalData = async () => {
        try {
            const response = await fetch('http://localhost:8000/api/historical-data');
            if (response.ok) {
                const result = await response.json();
                setHistoricalData(result.historical_data);
                // Update averages from historical data endpoint as well
                if (result.averages) {
                    setAverages(result.averages);
                }
            }
        } catch (err) {
            console.error('Failed to load historical data:', err);
        }
    };

    // Load data on component mount
    useEffect(() => {
        loadCurrentMonthData();
        loadHistoricalData();
    }, []);

    useEffect(() => {
        localStorage.setItem('pendingTransactions', JSON.stringify(pendingTransactions));
        localStorage.setItem('currentMonthData', JSON.stringify(currentMonthData));
        localStorage.setItem('historicalData', JSON.stringify(historicalData));
        localStorage.setItem('averages', JSON.stringify(averages));
        if (lastModified) localStorage.setItem('lastModified', lastModified.toISOString());
    }, [pendingTransactions, currentMonthData, historicalData, averages, lastModified]);

    const handleFileSelection = (fileType: 'paytm' | 'sbi' | 'splitwise', event: React.ChangeEvent<HTMLInputElement>) => {
        const file = event.target.files?.[0];
        if (file) {
            setSelectedFiles(prev => ({ ...prev, [fileType]: file }));
        }
    };

    const handleProcessFiles = async () => {
        if (!selectedFiles.paytm || !selectedFiles.sbi || !selectedFiles.splitwise) {
            setError('Please select all three files (Paytm, SBI, Splitwise)');
            return;
        }

        setIsLoading(true);
        setError(null);
        
        try {
            const formData = new FormData();
            formData.append('paytm_file', selectedFiles.paytm);
            formData.append('sbi_file', selectedFiles.sbi);
            formData.append('splitwise_file', selectedFiles.splitwise);

            const response = await fetch('http://localhost:8000/api/process-files', {
                method: 'POST',
                body: formData,
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const result = await response.json();
            setPendingTransactions(prev => [...prev, ...result.transactions]);
            setLastModified(new Date());
            
            // Clear selected files after successful upload
            setSelectedFiles({ paytm: null, sbi: null, splitwise: null });
            if (paytmFileRef.current) paytmFileRef.current.value = '';
            if (sbiFileRef.current) sbiFileRef.current.value = '';
            if (splitwiseFileRef.current) splitwiseFileRef.current.value = '';
            
        } catch (err) {
            setError('Failed to process files. Please check your files and try again.');
            console.error(err);
        } finally {
            setIsLoading(false);
        }
    };

    const handleProcessReceipt = async () => {
        if (!receiptFile) {
            setError('Please select a receipt image');
            return;
        }

        setIsProcessingReceipt(true);
        setError(null);
        
        try {
            // Create fresh FormData with only current receipt
            const formData = new FormData();
            formData.append('receipt_image', receiptFile);

            const response = await fetch('http://localhost:8000/api/process-receipt', {
                method: 'POST',
                body: formData,
            });

            if (!response.ok) {
                const errorResult = await response.json();
                console.error(errorResult["detail"])
                throw new Error(`HTTP error! status: ${errorResult["detail"]}`);
            }

            const result = await response.json();
            setPendingTransactions(prev => [...prev, ...result.transactions]);
            setLastModified(new Date());
            
            // Clear selected receipt after successful upload
            setReceiptFile(null);
            if (receiptFileRef.current) receiptFileRef.current.value = '';
            
        } catch (err) {
            setError('Failed to process receipt. Please check your image and try again.');
            console.error(err);
        } finally {
            setIsProcessingReceipt(false);
        }
    };

    const handleReceiptFileSelection = (event: React.ChangeEvent<HTMLInputElement>) => {
        // Clear any previous error
        setError(null);
        
        const file = event.target.files?.[0];
        if (file) {
            // Set new receipt file (this automatically replaces any previous one)
            setReceiptFile(file);
        } else {
            // Clear if no file selected
            setReceiptFile(null);
        }
    };
    
    const handleApprove = async (uuid: string) => {
        const tx = pendingTransactions.find(t => t.uuid === uuid);
        if(tx) {
            try {
                // Send to API to save in ABSOLUTE_TRUTH.xlsx
                const response = await fetch('http://localhost:8000/api/approve-transaction', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify(tx),
                });

                if (response.ok) {
                    const result = await response.json();
                    
                    // Remove from pending transactions
                    setPendingTransactions(prev => prev.filter(t => t.uuid !== uuid));
                    
                    // Refresh current month data to show updated totals from ABSOLUTE_TRUTH
                    loadCurrentMonthData();
                    
                    // Refresh historical data as well since ABSOLUTE_TRUTH was updated
                    if (result.refresh_history) {
                        loadHistoricalData();
                    }
                } else {
                    setError('Failed to approve transaction');
                }
            } catch (err) {
                setError('Failed to approve transaction');
                console.error(err);
            }
        }
    };

    const handleDecline = async (uuid: string) => {
        try {
            // Call API to decline (just removes from pending, no storage)
            const response = await fetch(`http://localhost:8000/api/decline-transaction/${uuid}`, {
                method: 'DELETE',
            });

            if (response.ok) {
                // Remove from pending transactions
                setPendingTransactions(prev => prev.filter(t => t.uuid !== uuid));
            } else {
                setError('Failed to decline transaction');
            }
        } catch (err) {
            setError('Failed to decline transaction');
            console.error(err);
        }
    };
    
    const openModal = (transaction: Transaction, mode: 'view' | 'edit') => {
        setSelectedTransaction(transaction);
        setModalMode(mode);
        setIsModalOpen(true);
    };

    const handleUpdateTransaction = (updatedTx: Transaction) => {
        setPendingTransactions(prev => prev.map(t => t.uuid === updatedTx.uuid ? updatedTx : t));
        setIsModalOpen(false);
    };

    const currentMonthChartData = useMemo<CategorizedExpense[]>(() => {
        // Use category summaries directly from ABSOLUTE_TRUTH via backend
        const chartData = [...currentMonthData];

        const total = chartData.reduce((sum, item) => sum + item.Amount, 0);
        if (total > 0) {
          chartData.push({ name: 'Total', Amount: total });
        }
        
        return chartData;
    }, [currentMonthData]);

    const [selectedHistoryMonth, setSelectedHistoryMonth] = useState<string>('');
    
    useEffect(() => {
        if (!selectedHistoryMonth && Object.keys(historicalData).length > 0) {
            // Try to find previous month (current month - 1) as default
            const currentDate = new Date();
            const prevMonth = new Date(currentDate.getFullYear(), currentDate.getMonth() - 1, 1);
            
            // Match the exact format used by backend: "August 2025" (strftime('%B %Y'))
            const monthNames = [
                'January', 'February', 'March', 'April', 'May', 'June',
                'July', 'August', 'September', 'October', 'November', 'December'
            ];
            const prevMonthStr = `${monthNames[prevMonth.getMonth()]} ${prevMonth.getFullYear()}`;
            
            const months = Object.keys(historicalData);
            console.log('Available months:', months);
            console.log('Looking for previous month:', prevMonthStr);
            
            // If previous month exists in data, use it; otherwise use latest available month
            if (months.includes(prevMonthStr)) {
                console.log('Found previous month, using:', prevMonthStr);
                setSelectedHistoryMonth(prevMonthStr);
            } else {
                console.log('Previous month not found, using latest:', months[months.length - 1]);
                setSelectedHistoryMonth(months[months.length - 1]);
            }
        }
    }, [historicalData, selectedHistoryMonth]);

    const historyChartData = useMemo<CategorizedExpense[]>(() => {
        if (!selectedHistoryMonth || !historicalData[selectedHistoryMonth]) return [];
        const data = historicalData[selectedHistoryMonth];
        const total = data.reduce((sum, item) => sum + item.Amount, 0);
        return [...data, { name: 'Total', Amount: total }];
    }, [historicalData, selectedHistoryMonth]);

    const MainView = (
        <div className="space-y-6">
            {currentMonthChartData.length > 0 ? (
                <WaterfallChart data={currentMonthChartData} title="Current Month Expenses" lastModified={lastModified} averages={averages} />
            ) : (
                <div className="text-center py-10 bg-neutral-900 rounded-lg">
                    <p className="text-neutral-400">No approved transactions for this month yet.</p>
                    {lastModified && <p className="text-xs text-neutral-500 mt-2">Last Upload: {lastModified.toLocaleString()}</p>}
                </div>
            )}
            
            <div className="bg-neutral-900 p-4 rounded-lg space-y-4">
                <h3 className="text-lg font-bold">Process Transactions</h3>
                
                {/* Slide Navigation */}
                <div className="flex space-x-2 mb-4">
                    <button 
                        onClick={() => setCurrentSlide(0)}
                        className={`px-4 py-2 rounded text-sm font-medium transition-colors ${
                            currentSlide === 0 
                                ? 'bg-orange-500 text-white' 
                                : 'bg-neutral-700 text-neutral-300 hover:bg-neutral-600'
                        }`}
                    >
                        File Upload
                    </button>
                    <button 
                        onClick={() => setCurrentSlide(1)}
                        className={`px-4 py-2 rounded text-sm font-medium transition-colors ${
                            currentSlide === 1 
                                ? 'bg-orange-500 text-white' 
                                : 'bg-neutral-700 text-neutral-300 hover:bg-neutral-600'
                        }`}
                    >
                        Receipt Upload
                    </button>
                </div>

                {/* Swipeable Container */}
                <div className="relative overflow-hidden">
                    <div 
                        className="flex transition-transform duration-300 ease-in-out"
                        style={{ transform: `translateX(-${currentSlide * 100}%)` }}
                    >
                        {/* Slide 1: File Upload */}
                        <div className="w-full flex-shrink-0 space-y-4">
                            <p className="text-sm text-neutral-400">Upload your expense files from all three sources:</p>
                            
                            <div className="space-y-3">
                                <div>
                                    <label className="block text-sm font-medium text-neutral-300 mb-1">Paytm File (.xlsx)</label>
                                    <input 
                                        type="file" 
                                        ref={paytmFileRef} 
                                        onChange={(e) => handleFileSelection('paytm', e)} 
                                        className="w-full text-sm text-neutral-300 file:mr-4 file:py-2 file:px-4 file:rounded file:border-0 file:text-sm file:font-semibold file:bg-orange-500 file:text-white hover:file:bg-orange-600" 
                                        accept=".xlsx, .xls" 
                                    />
                                    {selectedFiles.paytm && <p className="text-xs text-green-400 mt-1">✓ {selectedFiles.paytm.name}</p>}
                                </div>
                                
                                <div>
                                    <label className="block text-sm font-medium text-neutral-300 mb-1">SBI File (.pdf)</label>
                                    <input 
                                        type="file" 
                                        ref={sbiFileRef} 
                                        onChange={(e) => handleFileSelection('sbi', e)} 
                                        className="w-full text-sm text-neutral-300 file:mr-4 file:py-2 file:px-4 file:rounded file:border-0 file:text-sm file:font-semibold file:bg-orange-500 file:text-white hover:file:bg-orange-600" 
                                        accept=".pdf" 
                                    />
                                    {selectedFiles.sbi && <p className="text-xs text-green-400 mt-1">✓ {selectedFiles.sbi.name}</p>}
                                </div>
                                
                                <div>
                                    <label className="block text-sm font-medium text-neutral-300 mb-1">Splitwise File (.csv)</label>
                                    <input 
                                        type="file" 
                                        ref={splitwiseFileRef} 
                                        onChange={(e) => handleFileSelection('splitwise', e)} 
                                        className="w-full text-sm text-neutral-300 file:mr-4 file:py-2 file:px-4 file:rounded file:border-0 file:text-sm file:font-semibold file:bg-orange-500 file:text-white hover:file:bg-orange-600" 
                                        accept=".csv" 
                                    />
                                    {selectedFiles.splitwise && <p className="text-xs text-green-400 mt-1">✓ {selectedFiles.splitwise.name}</p>}
                                </div>
                            </div>
                            
                            <button 
                                onClick={handleProcessFiles} 
                                disabled={isLoading || !selectedFiles.paytm || !selectedFiles.sbi || !selectedFiles.splitwise} 
                                className="w-full flex items-center justify-center bg-orange-500 hover:bg-orange-600 text-white font-bold py-3 px-4 rounded transition-colors disabled:bg-neutral-600 disabled:text-neutral-400"
                            >
                                <UploadIcon/> {isLoading ? 'Processing Files...' : 'Process All Files'}
                            </button>
                        </div>

                        {/* Slide 2: Receipt Upload */}
                        <div className="w-full flex-shrink-0 space-y-4">
                            <p className="text-sm text-neutral-400">Upload receipts/documents (images, PDF, Word, text files) for AI processing:</p>
                            
                            <div className="space-y-3">
                                <div>
                                    <label className="block text-sm font-medium text-neutral-300 mb-1">Receipt/Document</label>
                                    <div className="relative">
                                        <input 
                                            type="file" 
                                            ref={receiptFileRef} 
                                            onChange={handleReceiptFileSelection}
                                            className="w-full text-sm text-neutral-300 file:mr-4 file:py-2 file:px-4 file:rounded file:border-0 file:text-sm file:font-semibold file:bg-orange-500 file:text-white hover:file:bg-orange-600" 
                                            accept="image/*,.pdf,.doc,.docx,.txt,.rtf"
                                        />
                                        {receiptFile && <p className="text-xs text-green-400 mt-1">✓ {receiptFile.name}</p>}
                                    </div>
                                </div>
                                
                                {receiptFile && (
                                    <div className="bg-neutral-800 p-3 rounded">
                                        <p className="text-xs text-neutral-400 mb-2">Preview:</p>
                                        {receiptFile.type.startsWith('image/') ? (
                                            <img 
                                                src={URL.createObjectURL(receiptFile)} 
                                                alt="Receipt preview" 
                                                className="max-w-full h-40 object-contain rounded"
                                            />
                                        ) : (
                                            <div className="flex items-center space-x-2">
                                                <div className="w-12 h-12 rounded flex items-center justify-center text-white text-xs font-bold" 
                                                     style={{
                                                         backgroundColor: 
                                                             receiptFile.type === 'application/pdf' ? '#dc2626' :
                                                             receiptFile.type.includes('word') || receiptFile.name.endsWith('.doc') || receiptFile.name.endsWith('.docx') ? '#2563eb' :
                                                             receiptFile.type === 'text/plain' || receiptFile.name.endsWith('.txt') ? '#059669' :
                                                             receiptFile.name.endsWith('.rtf') ? '#7c3aed' :
                                                             '#6b7280'
                                                     }}>
                                                    {receiptFile.type === 'application/pdf' ? 'PDF' :
                                                     receiptFile.type.includes('word') || receiptFile.name.endsWith('.doc') || receiptFile.name.endsWith('.docx') ? 'DOC' :
                                                     receiptFile.type === 'text/plain' || receiptFile.name.endsWith('.txt') ? 'TXT' :
                                                     receiptFile.name.endsWith('.rtf') ? 'RTF' :
                                                     'DOC'}
                                                </div>
                                                <p className="text-sm text-neutral-300">{receiptFile.name}</p>
                                            </div>
                                        )}
                                    </div>
                                )}
                            </div>
                            
                            <button 
                                onClick={handleProcessReceipt} 
                                disabled={isProcessingReceipt || !receiptFile} 
                                className="w-full flex items-center justify-center bg-orange-500 hover:bg-orange-600 text-white font-bold py-3 px-4 rounded transition-colors disabled:bg-neutral-600 disabled:text-neutral-400"
                            >
                                <UploadIcon/> {isProcessingReceipt ? 'Processing Receipt...' : 'Process Receipt'}
                            </button>
                        </div>
                    </div>
                </div>
                
                {error && <p className="text-red-400 text-sm">{error}</p>}
            </div>

            {pendingTransactions.length > 0 && (
                <div className="space-y-3">
                    <h3 className="text-lg font-bold px-4">For Your Review ({pendingTransactions.length})</h3>
                    <div className="space-y-3 max-h-[50vh] overflow-y-auto pr-2">
                        {pendingTransactions.map(tx => (
                            <TransactionCard
                                key={tx.uuid}
                                transaction={tx}
                                onApprove={handleApprove}
                                onDecline={handleDecline}
                                onView={(t) => openModal(t, 'view')}
                                onEdit={(t) => openModal(t, 'edit')}
                                onAddComment={(t) => openModal(t, 'edit')}
                            />
                        ))}
                    </div>
                </div>
            )}
        </div>
    );

    const HistoryView = (
        <div className="space-y-6">
             <div className="bg-neutral-900 p-4 rounded-lg">
                <label htmlFor="month-select" className="block text-sm font-medium text-neutral-300 mb-2">Select Month:</label>
                <select 
                    id="month-select"
                    value={selectedHistoryMonth} 
                    onChange={e => setSelectedHistoryMonth(e.target.value)}
                    className="w-full bg-neutral-800 text-white p-2 rounded border border-neutral-700"
                >
                    {Object.keys(historicalData).map(month => <option key={month} value={month}>{month}</option>)}
                </select>
            </div>
            {historyChartData.length > 0 ? (
                 <WaterfallChart data={historyChartData} title={`${selectedHistoryMonth} Expenses`} averages={averages} />
            ) : (
                <div className="text-center py-10 bg-neutral-900 rounded-lg">
                    <p className="text-neutral-400">No data available for this month.</p>
                </div>
            )}
            
            {/* Expenses Chat Assistant */}
            <ExpensesChatbot />
        </div>
    );

    return (
        <>
            <div className="min-h-screen bg-black text-neutral-200 font-sans">
                <header className="p-4 bg-neutral-900 shadow-md">
                    <h1 className="text-2xl font-bold text-center text-white">Expensify.ai</h1>
                </header>
                <main className="p-4 pb-20">
                    {view === 'main' ? MainView : HistoryView}
                </main>
                <Navbar currentView={view} onSetView={setView} />
            </div>
            <TransactionModal 
                isOpen={isModalOpen}
                onClose={() => setIsModalOpen(false)}
                transaction={selectedTransaction}
                onSave={handleUpdateTransaction}
                mode={modalMode}
            />
        </>
    );
};

export default App;