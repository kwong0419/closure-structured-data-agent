import os
import re
import pandas as pd
from typing import List, Dict, Tuple

def clean_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize column names: lowercase, replace spaces and special chars with underscores."""
    df.columns = (
        df.columns.str.lower()
        .str.replace(r'[^a-z0-9]+', '_', regex=True)
        .str.strip('_')
    )
    return df

def normalize_phone_numbers(val):
    """Strip non-numeric characters from phone numbers."""
    if pd.isna(val):
        return val
    val_str = str(val)
    # Fast check if it looks like a phone number (contains digits and maybe formatting)
    # For now, let's just aggressively strip non-digits if the column is likely a phone number
    cleaned = re.sub(r'\D', '', val_str)
    # If the result is a standard US number length, return it
    if len(cleaned) >= 7 and len(cleaned) <= 15:
        return cleaned
    return val_str # return original if it doesn't seem like a phone number

def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Apply cleaning logic to the dataframe."""
    df = clean_column_names(df)
    
    # Identify phone number columns heuristically and clean them
    phone_keywords = ['phone', 'number', 'caller', 'contact']
    for col in df.columns:
        if any(kw in col for kw in phone_keywords):
            df[col] = df[col].apply(normalize_phone_numbers)
            
        # Attempt to parse dates if the column looks like a date/timestamp
        if 'date' in col or 'time' in col:
            try:
                # Use mixed format parsing to handle messy dates
                df[col] = pd.to_datetime(df[col], format='mixed', errors='coerce')
            except Exception:
                pass # If it fails entirely, just leave it as is
    
    return df

def ingest_file(file_path: str) -> List[Tuple[str, pd.DataFrame]]:
    """
    Ingest a CSV or XLSX file.
    Returns a list of tuples: (table_name, dataframe)
    """
    file_name = os.path.basename(file_path)
    base_name, ext = os.path.splitext(file_name)
    ext = ext.lower()
    
    # Safe table name prefix
    safe_base = re.sub(r'[^a-zA-Z0-9]', '_', base_name)
    
    tables = []
    
    if ext == '.csv':
        try:
            df = pd.read_csv(file_path)
            table_name = safe_base
            # Inject row_id
            df['row_id'] = [f"[{file_name}__Row_{i+2}]" for i in range(len(df))]
            df = clean_dataframe(df)
            tables.append((table_name, df))
        except Exception as e:
            print(f"Error reading CSV {file_path}: {e}")
            
    elif ext == '.xlsx':
        try:
            # Read all sheets
            xls = pd.ExcelFile(file_path)
            for sheet_name in xls.sheet_names:
                df = pd.read_excel(xls, sheet_name=sheet_name)
                safe_sheet = re.sub(r'[^a-zA-Z0-9]', '_', sheet_name)
                table_name = f"{safe_base}_{safe_sheet}"
                # Inject row_id
                df['row_id'] = [f"[{file_name}__Sheet_{sheet_name}__Row_{i+2}]" for i in range(len(df))]
                df = clean_dataframe(df)
                tables.append((table_name, df))
        except Exception as e:
            print(f"Error reading XLSX {file_path}: {e}")
            
    else:
        print(f"Unsupported file format: {ext}")
        
    return tables

def load_data_directory(directory_path: str) -> Dict[str, pd.DataFrame]:
    """
    Loads all supported files from a directory and returns a dictionary mapping
    table names to DataFrames.
    """
    all_tables = {}
    for root, _, files in os.walk(directory_path):
        for file in files:
            if file.endswith(('.csv', '.xlsx')) and not file.startswith('~'):
                file_path = os.path.join(root, file)
                tables = ingest_file(file_path)
                for table_name, df in tables:
                    all_tables[table_name] = df
    return all_tables
