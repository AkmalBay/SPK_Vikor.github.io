from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict
import uuid
from datetime import datetime, timezone, timedelta
from passlib.context import CryptContext
from jose import JWTError, jwt
import io
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.enums import TA_CENTER, TA_LEFT

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Security
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "your-secret-key-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 1440  # 24 hours

security = HTTPBearer()

# Create the main app
app = FastAPI()
api_router = APIRouter(prefix="/api")

# ============ MODELS ============

class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: str
    nama_lengkap: str
    role: str  # admin or manajer
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserCreate(BaseModel):
    username: str
    password: str
    nama_lengkap: str
    role: str

class UserLogin(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    user: User

class Karyawan(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    nama_karyawan: str
    departemen: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class KaryawanCreate(BaseModel):
    nama_karyawan: str
    departemen: str

class Kriteria(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    kode: str  # C1, C2, C3, C4
    nama: str
    tipe: str  # benefit or cost
    bobot: float  # weight percentage
    deskripsi: str

class BobotUpdate(BaseModel):
    kriteria: List[Dict]  # [{"kode": "C1", "bobot": 25}, ...]

class Penilaian(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    periode: str  # YYYY-MM format
    karyawan_id: str
    C1_value: float
    C2_value: float
    C3_value: float
    C4_value: float
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PenilaianCreate(BaseModel):
    periode: str
    karyawan_id: str
    C1_value: float
    C2_value: float
    C3_value: float
    C4_value: float

class HasilVIKOR(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    periode: str
    karyawan_id: str
    nama_karyawan: str
    S: float
    R: float
    Q: float
    ranking: int
    bobot_kriteria: Dict[str, float]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class VikorCalculateRequest(BaseModel):
    periode: str

# ============ AUTH UTILITIES ============

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if user is None:
        raise credentials_exception
    
    if isinstance(user.get('created_at'), str):
        user['created_at'] = datetime.fromisoformat(user['created_at'])
    
    return User(**user)

def require_role(required_role: str):
    async def role_checker(current_user: User = Depends(get_current_user)):
        if current_user.role != required_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access forbidden. Required role: {required_role}"
            )
        return current_user
    return role_checker

# ============ AUTH ROUTES ============

@api_router.post("/auth/register", response_model=User)
async def register(user_data: UserCreate):
    # Check if username exists
    existing_user = await db.users.find_one({"username": user_data.username})
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    
    # Validate role
    if user_data.role not in ["admin", "manajer"]:
        raise HTTPException(status_code=400, detail="Invalid role. Must be 'admin' or 'manajer'")
    
    # Create user
    hashed_password = get_password_hash(user_data.password)
    user = User(
        username=user_data.username,
        nama_lengkap=user_data.nama_lengkap,
        role=user_data.role
    )
    
    doc = user.model_dump()
    doc['password_hash'] = hashed_password
    doc['created_at'] = doc['created_at'].isoformat()
    
    await db.users.insert_one(doc)
    return user

@api_router.post("/auth/login", response_model=TokenResponse)
async def login(credentials: UserLogin):
    user_doc = await db.users.find_one({"username": credentials.username}, {"_id": 0})
    
    if not user_doc or not verify_password(credentials.password, user_doc.get('password_hash', '')):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
    
    if isinstance(user_doc.get('created_at'), str):
        user_doc['created_at'] = datetime.fromisoformat(user_doc['created_at'])
    
    user_doc.pop('password_hash', None)
    user = User(**user_doc)
    
    access_token = create_access_token(data={"sub": user.id})
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=user
    )

@api_router.get("/auth/me", response_model=User)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user

# ============ KARYAWAN ROUTES (Admin only) ============

@api_router.get("/karyawan", response_model=List[Karyawan])
async def get_karyawan(current_user: User = Depends(get_current_user)):
    karyawan_list = await db.karyawan.find({}, {"_id": 0}).to_list(1000)
    for k in karyawan_list:
        if isinstance(k.get('created_at'), str):
            k['created_at'] = datetime.fromisoformat(k['created_at'])
    return karyawan_list

@api_router.post("/karyawan", response_model=Karyawan)
async def create_karyawan(data: KaryawanCreate, current_user: User = Depends(require_role("admin"))):
    karyawan = Karyawan(**data.model_dump())
    doc = karyawan.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.karyawan.insert_one(doc)
    return karyawan

@api_router.put("/karyawan/{karyawan_id}", response_model=Karyawan)
async def update_karyawan(karyawan_id: str, data: KaryawanCreate, current_user: User = Depends(require_role("admin"))):
    result = await db.karyawan.update_one(
        {"id": karyawan_id},
        {"$set": data.model_dump()}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Karyawan not found")
    
    updated = await db.karyawan.find_one({"id": karyawan_id}, {"_id": 0})
    if isinstance(updated.get('created_at'), str):
        updated['created_at'] = datetime.fromisoformat(updated['created_at'])
    return Karyawan(**updated)

@api_router.delete("/karyawan/{karyawan_id}")
async def delete_karyawan(karyawan_id: str, current_user: User = Depends(require_role("admin"))):
    result = await db.karyawan.delete_one({"id": karyawan_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Karyawan not found")
    return {"message": "Karyawan deleted successfully"}

# ============ KRITERIA ROUTES ============

@api_router.get("/kriteria", response_model=List[Kriteria])
async def get_kriteria(current_user: User = Depends(get_current_user)):
    kriteria_list = await db.kriteria.find({}, {"_id": 0}).to_list(10)
    return kriteria_list

@api_router.put("/kriteria/bobot")
async def update_bobot(data: BobotUpdate, current_user: User = Depends(require_role("manajer"))):
    # Validate total bobot = 100%
    total_bobot = sum(k["bobot"] for k in data.kriteria)
    if abs(total_bobot - 100) > 0.01:
        raise HTTPException(status_code=400, detail=f"Total bobot harus 100%. Saat ini: {total_bobot}%")
    
    # Update each kriteria
    for k in data.kriteria:
        await db.kriteria.update_one(
            {"kode": k["kode"]},
            {"$set": {"bobot": k["bobot"]}}
        )
    
    return {"message": "Bobot kriteria berhasil diupdate"}

# ============ PENILAIAN ROUTES ============

@api_router.get("/penilaian", response_model=List[Penilaian])
async def get_penilaian(periode: Optional[str] = None, current_user: User = Depends(get_current_user)):
    query = {"periode": periode} if periode else {}
    penilaian_list = await db.penilaian.find(query, {"_id": 0}).to_list(1000)
    for p in penilaian_list:
        if isinstance(p.get('created_at'), str):
            p['created_at'] = datetime.fromisoformat(p['created_at'])
    return penilaian_list

@api_router.post("/penilaian", response_model=Penilaian)
async def create_penilaian(data: PenilaianCreate, current_user: User = Depends(require_role("admin"))):
    # Check if already exists
    existing = await db.penilaian.find_one({
        "periode": data.periode,
        "karyawan_id": data.karyawan_id
    })
    
    if existing:
        raise HTTPException(status_code=400, detail="Penilaian untuk karyawan ini di periode tersebut sudah ada")
    
    penilaian = Penilaian(**data.model_dump())
    doc = penilaian.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.penilaian.insert_one(doc)
    return penilaian

@api_router.put("/penilaian/{penilaian_id}", response_model=Penilaian)
async def update_penilaian(penilaian_id: str, data: PenilaianCreate, current_user: User = Depends(require_role("admin"))):
    result = await db.penilaian.update_one(
        {"id": penilaian_id},
        {"$set": data.model_dump()}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Penilaian not found")
    
    updated = await db.penilaian.find_one({"id": penilaian_id}, {"_id": 0})
    if isinstance(updated.get('created_at'), str):
        updated['created_at'] = datetime.fromisoformat(updated['created_at'])
    return Penilaian(**updated)

# ============ VIKOR CALCULATION ============

@api_router.post("/vikor/calculate")
async def calculate_vikor(request: VikorCalculateRequest, current_user: User = Depends(require_role("manajer"))):
    periode = request.periode
    
    # Get all penilaian for this periode
    penilaian_list = await db.penilaian.find({"periode": periode}, {"_id": 0}).to_list(1000)
    if not penilaian_list:
        raise HTTPException(status_code=404, detail="Tidak ada data penilaian untuk periode ini")
    
    # Get kriteria with weights
    kriteria_list = await db.kriteria.find({}, {"_id": 0}).to_list(10)
    kriteria_dict = {k["kode"]: k for k in kriteria_list}
    
    # Extract decision matrix
    alternatives = []
    for p in penilaian_list:
        karyawan = await db.karyawan.find_one({"id": p["karyawan_id"]}, {"_id": 0})
        if karyawan:
            alternatives.append({
                "karyawan_id": p["karyawan_id"],
                "nama_karyawan": karyawan["nama_karyawan"],
                "C1": p["C1_value"],
                "C2": p["C2_value"],
                "C3": p["C3_value"],
                "C4": p["C4_value"]
            })
    
    if not alternatives:
        raise HTTPException(status_code=404, detail="Tidak ada karyawan yang dinilai")
    
    # VIKOR Algorithm
    # Step 1: Determine best (f*) and worst (f-) values
    criteria_codes = ["C1", "C2", "C3", "C4"]
    f_star = {}  # best values
    f_minus = {}  # worst values
    
    for code in criteria_codes:
        values = [alt[code] for alt in alternatives]
        if kriteria_dict[code]["tipe"] == "benefit":
            f_star[code] = max(values)
            f_minus[code] = min(values)
        else:  # cost
            f_star[code] = min(values)
            f_minus[code] = max(values)
    
    # Step 2: Calculate normalized matrix and S, R values
    results = []
    for alt in alternatives:
        normalized = {}
        for code in criteria_codes:
            fij = alt[code]
            if f_star[code] == f_minus[code]:
                normalized[code] = 0
            else:
                if kriteria_dict[code]["tipe"] == "benefit":
                    normalized[code] = (f_star[code] - fij) / (f_star[code] - f_minus[code])
                else:
                    normalized[code] = (fij - f_star[code]) / (f_minus[code] - f_star[code])
        
        # Calculate S (weighted sum)
        S = sum(kriteria_dict[code]["bobot"] / 100 * normalized[code] for code in criteria_codes)
        
        # Calculate R (max weighted)
        R = max(kriteria_dict[code]["bobot"] / 100 * normalized[code] for code in criteria_codes)
        
        results.append({
            "karyawan_id": alt["karyawan_id"],
            "nama_karyawan": alt["nama_karyawan"],
            "S": S,
            "R": R
        })
    
    # Step 3: Calculate Q values
    S_star = min(r["S"] for r in results)
    S_minus = max(r["S"] for r in results)
    R_star = min(r["R"] for r in results)
    R_minus = max(r["R"] for r in results)
    
    v = 0.5  # strategy weight
    
    for r in results:
        if S_star == S_minus:
            Q_part1 = 0
        else:
            Q_part1 = v * (r["S"] - S_star) / (S_minus - S_star)
        
        if R_star == R_minus:
            Q_part2 = 0
        else:
            Q_part2 = (1 - v) * (r["R"] - R_star) / (R_minus - R_star)
        
        r["Q"] = Q_part1 + Q_part2
    
    # Step 4: Rank by Q (ascending)
    results.sort(key=lambda x: x["Q"])
    for idx, r in enumerate(results):
        r["ranking"] = idx + 1
    
    # Save to database
    await db.hasil_vikor.delete_many({"periode": periode})  # Clear old results
    
    bobot_kriteria = {k["kode"]: k["bobot"] for k in kriteria_list}
    
    for r in results:
        hasil = HasilVIKOR(
            periode=periode,
            karyawan_id=r["karyawan_id"],
            nama_karyawan=r["nama_karyawan"],
            S=r["S"],
            R=r["R"],
            Q=r["Q"],
            ranking=r["ranking"],
            bobot_kriteria=bobot_kriteria
        )
        doc = hasil.model_dump()
        doc['created_at'] = doc['created_at'].isoformat()
        await db.hasil_vikor.insert_one(doc)
    
    return {"message": "Perhitungan VIKOR berhasil", "total_karyawan": len(results)}

@api_router.get("/vikor/hasil", response_model=List[HasilVIKOR])
async def get_hasil_vikor(periode: str, current_user: User = Depends(get_current_user)):
    hasil_list = await db.hasil_vikor.find({"periode": periode}, {"_id": 0}).sort("ranking", 1).to_list(1000)
    for h in hasil_list:
        if isinstance(h.get('created_at'), str):
            h['created_at'] = datetime.fromisoformat(h['created_at'])
    return hasil_list

@api_router.get("/vikor/download-pdf")
async def download_pdf(periode: str, current_user: User = Depends(require_role("manajer"))):
    # Get hasil
    hasil_list = await db.hasil_vikor.find({"periode": periode}, {"_id": 0}).sort("ranking", 1).to_list(1000)
    if not hasil_list:
        raise HTTPException(status_code=404, detail="Hasil perhitungan tidak ditemukan")
    
    # Get penilaian data
    penilaian_list = await db.penilaian.find({"periode": periode}, {"_id": 0}).to_list(1000)
    
    # Get kriteria
    kriteria_list = await db.kriteria.find({}, {"_id": 0}).to_list(10)
    kriteria_dict = {k["kode"]: k for k in kriteria_list}
    
    # Create PDF
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    elements = []
    styles = getSampleStyleSheet()
    
    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor('#1e3a8a'),
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    title = Paragraph(f"Laporan Hasil Pemilihan Karyawan Terbaik<br/>Periode: {periode}", title_style)
    elements.append(title)
    elements.append(Spacer(1, 0.2*inch))
    
    # Section 1: Bobot Kriteria
    section_style = ParagraphStyle(
        'SectionTitle',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#1e3a8a'),
        spaceAfter=8,
        fontName='Helvetica-Bold'
    )
    elements.append(Paragraph("1. Bobot Kriteria", section_style))
    
    # Bobot table
    bobot_data = [['Kode', 'Nama Kriteria', 'Tipe', 'Bobot']]
    for k in sorted(kriteria_list, key=lambda x: x['kode']):
        bobot_data.append([k['kode'], k['nama'], k['tipe'].title(), f"{k['bobot']}%"])
    
    bobot_table = Table(bobot_data, colWidths=[0.8*inch, 2.5*inch, 1*inch, 1*inch])
    bobot_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e3a8a')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f1f5f9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey)
    ]))
    elements.append(bobot_table)
    elements.append(Spacer(1, 0.2*inch))
    
    # Section 2: Data Penilaian Karyawan
    elements.append(Paragraph("2. Data Penilaian Karyawan", section_style))
    
    # Penilaian table
    penilaian_data = [['Nama Karyawan', 'C1', 'C2', 'C3', 'C4']]
    karyawan_map = {}
    for p in penilaian_list:
        karyawan = await db.karyawan.find_one({"id": p["karyawan_id"]}, {"_id": 0})
        if karyawan:
            karyawan_map[p["karyawan_id"]] = karyawan["nama_karyawan"]
            penilaian_data.append([
                karyawan["nama_karyawan"],
                str(p["C1_value"]),
                str(p["C2_value"]),
                str(p["C3_value"]),
                str(p["C4_value"])
            ])
    
    penilaian_table = Table(penilaian_data, colWidths=[2*inch, 0.8*inch, 0.8*inch, 0.8*inch, 0.8*inch])
    penilaian_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e3a8a')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f1f5f9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey)
    ]))
    elements.append(penilaian_table)
    elements.append(Spacer(1, 0.2*inch))
    
    # Section 3: Hasil Perhitungan VIKOR
    elements.append(Paragraph("3. Hasil Perhitungan VIKOR", section_style))
    
    text_style = ParagraphStyle(
        'NormalText',
        parent=styles['Normal'],
        fontSize=9,
        spaceAfter=6
    )
    elements.append(Paragraph("Nilai S (Weighted Sum), R (Max Weighted), dan Q (Compromise):", text_style))
    
    # Perhitungan table
    perhitungan_data = [['Nama Karyawan', 'S', 'R', 'Q', 'Ranking']]
    for h in hasil_list:
        perhitungan_data.append([
            h['nama_karyawan'],
            f"{h['S']:.4f}",
            f"{h['R']:.4f}",
            f"{h['Q']:.4f}",
            str(h['ranking'])
        ])
    
    perhitungan_table = Table(perhitungan_data, colWidths=[2*inch, 1*inch, 1*inch, 1*inch, 0.8*inch])
    perhitungan_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e3a8a')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f1f5f9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#fef08a'))
    ]))
    elements.append(perhitungan_table)
    elements.append(Spacer(1, 0.15*inch))
    
    # Penjelasan metode
    note_style = ParagraphStyle(
        'Note',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.grey,
        spaceAfter=4
    )
    elements.append(Paragraph("<b>Keterangan:</b>", note_style))
    elements.append(Paragraph("• Nilai Q yang lebih kecil menunjukkan karyawan yang lebih baik (compromise solution)", note_style))
    elements.append(Paragraph("• Metode VIKOR menggunakan parameter v = 0.5 (balanced strategy)", note_style))
    elements.append(Spacer(1, 0.2*inch))
    
    # Section 4: Hasil Akhir & Kesimpulan
    elements.append(Paragraph("4. Hasil Akhir Ranking", section_style))
    
    # Final ranking table
    final_data = [['Ranking', 'Nama Karyawan', 'Nilai Q']]
    for h in hasil_list[:10]:  # Top 10
        final_data.append([str(h['ranking']), h['nama_karyawan'], f"{h['Q']:.4f}"])
    
    final_table = Table(final_data, colWidths=[1*inch, 3*inch, 1.5*inch])
    final_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e3a8a')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#fef08a')),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    elements.append(final_table)
    elements.append(Spacer(1, 0.2*inch))
    
    # Kesimpulan
    elements.append(Paragraph("5. Kesimpulan", section_style))
    
    kesimpulan_style = ParagraphStyle(
        'Kesimpulan',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=6,
        alignment=TA_LEFT
    )
    
    if hasil_list:
        winner = hasil_list[0]
        kesimpulan_text = f"""
        Berdasarkan hasil perhitungan menggunakan metode VIKOR (VlseKriterijumska Optimizacija I Kompromisno Resenje) 
        untuk periode {periode}, karyawan terbaik adalah <b>{winner['nama_karyawan']}</b> dengan nilai Q sebesar {winner['Q']:.4f}.
        <br/><br/>
        Pemilihan ini didasarkan pada evaluasi terhadap 4 kriteria utama:
        <br/>• C1 (Absensi) dengan bobot {kriteria_dict['C1']['bobot']}%
        <br/>• C2 (Kualitas Hasil Kerja) dengan bobot {kriteria_dict['C2']['bobot']}%
        <br/>• C3 (Kedisiplinan Waktu) dengan bobot {kriteria_dict['C3']['bobot']}%
        <br/>• C4 (Sikap & Kerjasama Tim) dengan bobot {kriteria_dict['C4']['bobot']}%
        <br/><br/>
        Metode VIKOR memberikan solusi kompromi dengan mempertimbangkan kepentingan mayoritas (utility maksimum) 
        dan penyesalan minimum dari lawan. Karyawan dengan ranking tertinggi menunjukkan performa terbaik 
        secara keseluruhan berdasarkan kriteria yang telah ditetapkan.
        """
        elements.append(Paragraph(kesimpulan_text, kesimpulan_style))
    
    elements.append(Spacer(1, 0.3*inch))
    
    # Footer info
    footer_style = ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.grey,
        alignment=TA_CENTER
    )
    elements.append(Paragraph("―――――――――――――――――――――――――――――――――――――――――――", footer_style))
    footer = Paragraph(f"Laporan dibuat pada: {datetime.now(timezone.utc).strftime('%d %B %Y, %H:%M:%S')} UTC<br/>Sistem Pendukung Keputusan - SPK VIKOR", footer_style)
    elements.append(footer)
    
    doc.build(elements)
    buffer.seek(0)
    
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=laporan_vikor_{periode}.pdf"}
    )

# ============ INIT DATA (First time setup) ============

@api_router.post("/init-data")
async def init_data():
    # Check if kriteria already exists
    existing_kriteria = await db.kriteria.count_documents({})
    if existing_kriteria > 0:
        return {"message": "Data sudah diinisialisasi"}
    
    # Insert default kriteria
    kriteria_defaults = [
        {
            "id": str(uuid.uuid4()),
            "kode": "C1",
            "nama": "Absensi",
            "tipe": "cost",
            "bobot": 25.0,
            "deskripsi": "Jumlah ketidakhadiran/keterlambatan (semakin rendah semakin baik)"
        },
        {
            "id": str(uuid.uuid4()),
            "kode": "C2",
            "nama": "Kualitas Hasil Kerja",
            "tipe": "benefit",
            "bobot": 30.0,
            "deskripsi": "Penilaian atasan (1-5, semakin tinggi semakin baik)"
        },
        {
            "id": str(uuid.uuid4()),
            "kode": "C3",
            "nama": "Kedisiplinan Waktu (Deadline)",
            "tipe": "benefit",
            "bobot": 25.0,
            "deskripsi": "Penilaian atasan (1-5, semakin tinggi semakin baik)"
        },
        {
            "id": str(uuid.uuid4()),
            "kode": "C4",
            "nama": "Sikap & Kerjasama Tim",
            "tipe": "benefit",
            "bobot": 20.0,
            "deskripsi": "Penilaian atasan (1-5, semakin tinggi semakin baik)"
        }
    ]
    
    await db.kriteria.insert_many(kriteria_defaults)
    return {"message": "Kriteria default berhasil diinisialisasi"}

# Include router
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()