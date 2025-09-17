from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime, timedelta, timezone
import jwt
import bcrypt
from enum import Enum

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Configuration
JWT_SECRET = "your-secret-key-for-security-dashboard"
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Security
security = HTTPBearer()

# Enums
class IncidentSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium" 
    LOW = "low"

class SystemStatus(str, Enum):
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"

# Models
class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: str
    email: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserCreate(BaseModel):
    username: str
    email: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

class SecurityScore(BaseModel):
    score: int
    status: str
    last_updated: datetime
    summary: str

class SecurityIncident(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    severity: IncidentSeverity
    description: str
    affected_system: str
    detected_at: datetime
    status: str = "active"

class SystemStatusItem(BaseModel):
    name: str
    status: SystemStatus
    last_check: datetime
    message: str

class DashboardData(BaseModel):
    security_score: SecurityScore
    active_incidents: List[SecurityIncident]
    system_status: List[SystemStatusItem]
    top_threats: List[str]

# Helper functions
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        
        user = await db.users.find_one({"username": username})
        if user is None:
            raise HTTPException(status_code=401, detail="User not found")
        
        return User(**user)
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")

# Mock data generators
def get_mock_security_score() -> SecurityScore:
    return SecurityScore(
        score=78,
        status="warning",
        last_updated=datetime.now(timezone.utc),
        summary="3 critical alerts require immediate attention"
    )

def get_mock_incidents() -> List[SecurityIncident]:
    incidents = [
        SecurityIncident(
            title="Ransomware behavior detected",
            severity=IncidentSeverity.CRITICAL,
            description="Suspicious file encryption activity detected on accounting workstation",
            affected_system="PC-ACCOUNTING-01",
            detected_at=datetime.now(timezone.utc) - timedelta(minutes=15)
        ),
        SecurityIncident(
            title="Multiple failed login attempts",
            severity=IncidentSeverity.HIGH,
            description="15 failed login attempts from IP 185.234.72.45 (Russia) in 5 minutes",
            affected_system="MAIN-SERVER-01",
            detected_at=datetime.now(timezone.utc) - timedelta(minutes=32)
        ),
        SecurityIncident(
            title="Outdated antivirus signatures",
            severity=IncidentSeverity.MEDIUM,
            description="Antivirus definitions are 5 days old on HR workstation",
            affected_system="HR-LAPTOP-05",
            detected_at=datetime.now(timezone.utc) - timedelta(hours=2)
        ),
        SecurityIncident(
            title="Suspicious USB device activity",
            severity=IncidentSeverity.LOW,
            description="Unknown USB device connected and accessed sensitive directories",
            affected_system="SERVER-01",
            detected_at=datetime.now(timezone.utc) - timedelta(hours=4)
        ),
        SecurityIncident(
            title="Firewall rule violation",
            severity=IncidentSeverity.HIGH,
            description="Unauthorized outbound connection to known malware C&C server",
            affected_system="WORKSTATION-12",
            detected_at=datetime.now(timezone.utc) - timedelta(minutes=8)
        )
    ]
    return incidents

def get_mock_system_status() -> List[SystemStatusItem]:
    return [
        SystemStatusItem(
            name="Endpoint Protection",
            status=SystemStatus.HEALTHY,
            last_check=datetime.now(timezone.utc) - timedelta(minutes=2),
            message="All 47 endpoints reporting normally"
        ),
        SystemStatusItem(
            name="Firewall Monitoring",
            status=SystemStatus.WARNING,
            last_check=datetime.now(timezone.utc) - timedelta(minutes=1),
            message="2 firewall logs delayed, investigating"
        ),
        SystemStatusItem(
            name="Threat Intelligence",
            status=SystemStatus.HEALTHY,
            last_check=datetime.now(timezone.utc) - timedelta(seconds=30),
            message="Feed updated 30 seconds ago"
        ),
        SystemStatusItem(
            name="Backup Status",
            status=SystemStatus.CRITICAL,
            last_check=datetime.now(timezone.utc) - timedelta(hours=1),
            message="Server backup failed - manual intervention required"
        )
    ]

def get_mock_top_threats() -> List[str]:
    return [
        "Blocked 247 malicious websites today",
        "Prevented 18 malware downloads",
        "Stopped 5 phishing attempts",
        "Detected 3 suspicious network connections",
        "Quarantined 12 suspicious files"
    ]

# Authentication routes
@api_router.post("/auth/register", response_model=User)
async def register(user_data: UserCreate):
    # Check if user exists
    existing_user = await db.users.find_one({"username": user_data.username})
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    
    # Hash password and create user
    hashed_password = hash_password(user_data.password)
    user_dict = user_data.dict()
    del user_dict['password']
    user_dict['hashed_password'] = hashed_password
    
    user_obj = User(**user_dict)
    user_doc = user_obj.dict()
    user_doc['hashed_password'] = hashed_password
    
    await db.users.insert_one(user_doc)
    return user_obj

@api_router.post("/auth/login", response_model=Token)
async def login(user_credentials: UserLogin):
    user = await db.users.find_one({"username": user_credentials.username})
    if not user or not verify_password(user_credentials.password, user['hashed_password']):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    
    access_token = create_access_token(data={"sub": user['username']})
    return {"access_token": access_token, "token_type": "bearer"}

@api_router.get("/auth/me", response_model=User)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    return current_user

# Dashboard routes
@api_router.get("/dashboard", response_model=DashboardData)
async def get_dashboard_data(current_user: User = Depends(get_current_user)):
    return DashboardData(
        security_score=get_mock_security_score(),
        active_incidents=get_mock_incidents(),
        system_status=get_mock_system_status(),
        top_threats=get_mock_top_threats()
    )

@api_router.get("/security-score", response_model=SecurityScore)
async def get_security_score(current_user: User = Depends(get_current_user)):
    return get_mock_security_score()

@api_router.get("/incidents", response_model=List[SecurityIncident])
async def get_incidents(current_user: User = Depends(get_current_user)):
    return get_mock_incidents()

@api_router.get("/system-status", response_model=List[SystemStatusItem])
async def get_system_status(current_user: User = Depends(get_current_user)):
    return get_mock_system_status()

@api_router.post("/help-request")
async def request_help(
    incident_id: Optional[str] = None, 
    message: Optional[str] = None,
    current_user: User = Depends(get_current_user)
):
    # In a real system, this would create a ticket for the SOC team
    return {
        "message": "Help request submitted successfully",
        "ticket_id": str(uuid.uuid4()),
        "status": "pending",
        "estimated_response": "Within 15 minutes"
    }

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()