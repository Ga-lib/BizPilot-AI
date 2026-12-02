from __future__ import annotations
import io, os
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from app.services.analytics import analyze_frame, demo_frame

app = FastAPI(title='BizPilot AI API', version='0.1.0', description='Evidence-first business analytics API.')
origins = [x.strip() for x in os.getenv('CORS_ORIGINS', 'http://localhost:3000').split(',') if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=['GET','POST'], allow_headers=['*'])

@app.get('/health')
def health():
    return {'status':'ok','service':'bizpilot-api','version':'0.1.0'}

@app.get('/api/v1/analytics/demo')
def demo_analytics():
    return {'source':'built-in illustrative demo dataset', **analyze_frame(demo_frame())}

@app.post('/api/v1/analytics/csv')
async def analyze_csv(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith('.csv'):
        raise HTTPException(415, 'Upload a .csv file.')
    raw = await file.read()
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(413, 'CSV must be 10 MB or smaller.')
    try:
        frame = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise HTTPException(400, f'Could not parse CSV: {exc}') from exc
    if frame.empty: raise HTTPException(400, 'The CSV has no data rows.')
    if len(frame.columns) > 100: raise HTTPException(400, 'CSV exceeds the 100-column limit.')
    return {'source':file.filename, **analyze_frame(frame)}

@app.get('/')
def root(): return {'name':'BizPilot AI','docs':'/docs','health':'/health'}
