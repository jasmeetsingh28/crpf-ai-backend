from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, ForeignKey, JSON
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

Base = declarative_base()

class TenderCriterion(Base):
    __tablename__ = 'tender_criteria'
    
    id = Column(String, primary_key=True) # e.g., "C-003"
    tender_id = Column(String, nullable=False)
    category = Column(String) # "financial", "compliance"
    mandatory = Column(Boolean, default=True)
    metric = Column(String) # "annual_turnover", "gst_registration"
    operator = Column(String) # ">=", "=="
    target_value = Column(JSON) # e.g., 50000000 or "valid"
    
    # Relationship to evidence (The Evidence Graph Edges)
    evidence = relationship("BidderEvidence", back_populates="criterion")

class BidderEvidence(Base):
    __tablename__ = 'bidder_evidence'
    
    id = Column(String, primary_key=True) # e.g., "E-017"
    bidder_id = Column(String, nullable=False)
    criterion_id = Column(String, ForeignKey('tender_criteria.id'))
    document_hash = Column(String)
    extracted_value = Column(JSON)
    extraction_method = Column(String) # "llm+regex"
    confidence = Column(Float)
    evidence_reason = Column(String)
    officer_id = Column(String)
    
    criterion = relationship("TenderCriterion", back_populates="evidence")

# Setup Database Connection (Change credentials as needed)
# Setup Database Connection
import urllib.parse

# Safely encode your password so the '@' doesn't break the connection
safe_password = urllib.parse.quote_plus("Password@123")

# Setup Database Connection using the safe_password variable
engine = create_engine(f'postgresql://postgres:{safe_password}@localhost:5433/crpf_db')

Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine)
