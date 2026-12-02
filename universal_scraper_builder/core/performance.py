"""Small pure helpers for bounded rendering and performance measurement."""
from time import perf_counter

def parent_index(report):
    result={}
    for stage in report.get("stages",[]):
        for record in stage.get("records",[]):
            if record.get("id"):
                result.setdefault(record["id"],record)
    return result

def elapsed_ms(start):
    return max(0.0,(perf_counter()-start)*1000)

def display_rows(rows,limit=5000):
    return rows[:limit]

def preview_refresh_due(page_count,last_rendered,elapsed,interval=0.25):
    """A final flush is always performed by the GUI on worker completion."""
    return page_count>last_rendered and (last_rendered==0 or elapsed>=interval)
