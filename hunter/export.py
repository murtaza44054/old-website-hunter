import pandas as pd
from io import BytesIO

def to_csv_bytes(df):
    return df.to_csv(index=False).encode("utf-8-sig")
