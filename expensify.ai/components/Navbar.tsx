import React from 'react';

interface NavbarProps {
    currentView: 'main' | 'history';
    onSetView: (view: 'main' | 'history') => void;
}

const Navbar: React.FC<NavbarProps> = ({ currentView, onSetView }) => {
    const navItemClasses = "text-center w-full p-4 transition-colors duration-300 h-full flex items-center justify-center";
    const activeClasses = "bg-neutral-800 text-white";
    const inactiveClasses = "bg-neutral-900 hover:bg-neutral-800 text-neutral-400";

    return (
        <div className="fixed bottom-0 left-0 right-0 h-16 bg-neutral-900 shadow-lg flex justify-around items-center">
            <button
                onClick={() => onSetView('main')}
                className={`${navItemClasses} ${currentView === 'main' ? activeClasses : inactiveClasses}`}
            >
                Current Month
            </button>
            <button
                onClick={() => onSetView('history')}
                className={`${navItemClasses} ${currentView === 'history' ? activeClasses : inactiveClasses}`}
            >
                History
            </button>
        </div>
    );
};

export default Navbar;