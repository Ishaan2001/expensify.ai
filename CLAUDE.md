# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a personal expense management system with integrated backend API and frontend that processes financial data from multiple sources (Paytm UPI, SBI Credit Card, Splitwise) and categorizes transactions using AI. The system consists of:

1. **FastAPI Backend**: Integrated API server with data processing, categorization, and persistence
2. **React Frontend**: Web interface for transaction review and visualization with real-time processing
3. **File-Based Persistence**: ABSOLUTE_TRUTH.xlsx for approved transactions with incremental data building

## Architecture

### Current System (Integrated API Architecture)
- **API Server**: `api_server.py` - FastAPI server that integrates all processing logic
- **Data Processing Functions**: Extracted from original scripts into reusable functions within API
- **Persistence Layer**: ABSOLUTE_TRUTH.xlsx as single source of truth for approved transactions
- **Configuration**: `configs/settings.py` - Contains date ranges (CURRENT_DATE, PREV_DATE)

### Legacy Backend (Python Scripts)
- **Original Scripts**: `main.py` and `backend/` modules - standalone processing scripts
- **Note**: These are now superseded by the integrated API server but contain the core processing logic

### Frontend (React/TypeScript)
- **Main App**: `expensify.ai/App.tsx` - Transaction review interface with API integration
- **Components**: Transaction cards, waterfall charts, modals for detailed views
- **API Integration**: Direct file upload to backend API, no intermediate Excel processing
- **Build System**: Vite with TypeScript

### Integrated Data Flow
1. **File Upload**: Frontend uploads 3 files (Paytm .xlsx, SBI .pdf, Splitwise .csv) to API
2. **Raw Storage**: API clears and saves files to `data/raw/{source}/` folders
3. **Incremental Processing**: API reads existing processed data, concatenates, deduplicates, saves to `data/processed/{source}/`
4. **AI Categorization**: API processes transactions and assigns to 8 expense buckets
5. **Frontend Display**: Transactions returned to frontend for approval/decline
6. **Persistence**: Approved transactions saved to ABSOLUTE_TRUTH.xlsx with duplicate detection

## Common Commands

### Integrated System (Current)
```bash
# Start API server (backend)
python3 api_server.py
# Server runs on http://localhost:8000

# Start frontend (separate terminal)
cd expensify.ai/
npm run dev
# Frontend runs on http://localhost:5173

# Install backend dependencies
uv sync

# Install frontend dependencies
cd expensify.ai/ && npm install
```

### Legacy System (For Reference)
```bash
# Run standalone processing pipeline
python main.py

# Activate virtual environment
uv run python main.py
```

## Environment Setup

### Backend Requirements
- Python 3.12+
- UV package manager (preferred) or pip
- API Keys: Set `GEMINI_API_KEY` in environment

### Frontend Requirements
- Node.js
- Set `GEMINI_API_KEY` in `expensify.ai/.env.local`

## Data Processing Pipeline

### Input Data Sources
- **Paytm**: UPI transaction statements (Excel format)
- **SBI**: Credit card statements (PDF format) 
- **Splitwise**: Expense sharing data (CSV format)

### Transaction Categories
The system categorizes expenses into 8 buckets:
1. Rent and Mandatory (rent, utilities, house help)
2. Food and Groceries (food delivery, groceries, medicines)
3. Transport (local transport, fuel, ride-sharing)
4. Services (subscriptions, recharges, personal services)
5. Travel (out-of-city travel, hometown visits)
6. Shopping (personal purchases, clothes, gadgets)
7. Sports (gym, court bookings, physical activities)
8. Miscellaneous (uncertain transactions requiring manual review)

### Key Processing Logic
- **Deduplication**: Matches Splitwise expenses with Paytm/SBI transactions to avoid double-counting
- **AI Categorization**: Uses detailed prompts with personal context for accurate expense classification
- **Date Filtering**: Processes transactions within configured date ranges
- **UUID Tracking**: Each transaction gets unique identifier for deduplication

## Key API Endpoints

### File Processing
- `POST /api/process-files` - Upload 3 files for processing (multipart form data)
- `GET /api/health` - API health check

### Transaction Management  
- `POST /api/approve-transaction` - Approve transaction and save to ABSOLUTE_TRUTH.xlsx
- `DELETE /api/decline-transaction/{uuid}` - Decline transaction (remove from processing queue)

### Data Retrieval
- `GET /api/current-month-data` - Get approved transactions for current calendar month
- `GET /api/historical-data` - Get monthly expense summaries from ABSOLUTE_TRUTH.xlsx

## Data Persistence Model

### ABSOLUTE_TRUTH.xlsx Structure
- **Single Source of Truth**: Contains all approved transactions across all time periods
- **Columns**: uuid, source, Category, Date, Amount, Description, Explanation, Comments
- **Duplicate Prevention**: UUID-based deduplication on approval
- **Monthly Views**: System extracts monthly summaries for frontend display

### Incremental Data Processing
- **Raw Files**: Cleared and replaced on each upload in `data/raw/{source}/`
- **Processed Files**: Concatenated with existing data, deduplicated, saved with CURRENT_DATE
- **File Rotation**: Previous processed files deleted when new ones saved
- **Date Management**: CURRENT_DATE/PREV_DATE in `configs/settings.py` control processing windows

## File Structure Notes
- `api_server.py`: Main integrated API server (primary entry point)
- `backend_test/`: Jupyter notebooks for testing processing modules  
- `data/processed/`: Incremental parquet files with date-based naming
- `ABSOLUTE_TRUTH.xlsx`: Single source of truth for approved transactions
- `pyproject.toml`: Contains extensive AI/ML dependencies for data processing

## Development Notes
- **NaN Handling**: API converts pandas NaN values to None for JSON serialization
- **Date Sorting**: Transactions displayed in chronological order (earliest first)
- **Error Handling**: 500 errors often related to indentation or NaN serialization issues
- **CORS**: API configured for localhost:5173 and localhost:3000 frontend access