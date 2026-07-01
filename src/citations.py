import re
from collections import defaultdict

def extract_and_format_citations(text: str) -> str:
    """
    Extracts raw row_ids like [call_detail_records.xlsx__Outgoing__Row_14201] 
    or [jail_bookings.csv__Row_47] from the text.
    Removes them from the main text and generates a formatted Sources block.
    """
    # Regex to find our injected row IDs
    # Format might be: [file.ext__SheetName__Row_X] or [file.ext__Row_X]
    # We will just look for [*__*__*] or [*__*] but let's be more specific based on ingestion logic
    # Ingestion generates: [filename__Sheet_sheetname__Row_idx] or [filename__Row_idx]
    
    # We'll use a broad regex for anything in brackets that looks like our ID
    # Pattern: [filename.ext__(Sheet_name__)?Row_number]
    pattern = r'\[([^\]]+\.(?:csv|xlsx)__(?:Sheet_[^\]]+__)?Row_\d+)\]'
    
    matches = re.findall(pattern, text)
    
    if not matches:
        return text + "\n\nSources:\n- No specific rows cited."
        
    # Remove citations from the main text to clean it up
    clean_text = re.sub(pattern, '', text)
    # Also clean up any loose brackets that might have been left if the LLM formatted it weirdly
    clean_text = re.sub(r'\[\s*\]', '', clean_text)
    
    # Group citations
    citations_dict = defaultdict(list)
    
    for match in matches:
        parts = match.split('__')
        
        if len(parts) == 3: # Excel with sheet
            file_name = parts[0]
            sheet_name = parts[1].replace('Sheet_', '')
            row = parts[2].replace('Row_', '')
            key = f"{file_name} → Sheet '{sheet_name}'"
            citations_dict[key].append(int(row))
        elif len(parts) == 2: # CSV
            file_name = parts[0]
            row = parts[1].replace('Row_', '')
            key = f"{file_name}"
            citations_dict[key].append(int(row))
            
    # Format the sources block
    sources = []
    for key, rows in citations_dict.items():
        # Deduplicate and sort rows
        sorted_rows = sorted(list(set(rows)))
        row_strs = [str(r) for r in sorted_rows]
        
        if len(row_strs) > 5:
            row_text = f"Rows {', '.join(row_strs[:5])} and {len(row_strs) - 5} more..."
        else:
            if len(row_strs) == 1:
                row_text = f"Row {row_strs[0]}"
            else:
                row_text = f"Rows {', '.join(row_strs)}"
                
        sources.append(f"- {key} → {row_text}")
        
    formatted_sources = "Sources:\n" + "\n".join(sources)
    
    return clean_text.strip() + "\n\n" + formatted_sources
