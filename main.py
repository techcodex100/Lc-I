import io
import re
import pdfplumber
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse

app = FastAPI(title="LC Draft Import Extractor")

# ---------------------------
# Regex patterns for LC Draft Import
# ---------------------------
FIELD_PATTERNS = {
    "sequence_of_total": r"27\s*:\s*Sequece of Total\s*:\s*([0-9/]+)",
    "form_of_credit": r"40 A\s*:FORM OF DOCUMENTARY CREDIT\s*:\s*([A-Z &/]+)",
    "credit_number": r"20:\s*Document Credit No\.?\s*([A-Z0-9/]+)",
    "date_of_issue": r"31C\s*:\s*DATE OF ISSUE\s*:?\s*([0-9\-A-Z/]+)",
    "applicable_rules": r"40E;?\s*APPLICABLE RULES\s*:\s*([A-Z0-9 ]+)",
    "expiry_date_place": r"31D\s*:\s*DATE AND PLACE OF EXPIRY\s*:\s*([0-9\-]+).*?Place\s*:\s*([A-Za-z ]+)",
    "applicant": r"50:\s*APPLICANT:-\s*([\s\S]*?)59:",
    "beneficiary": r"59:\s*BENEFICIARY\s*([\s\S]*?)32B",
    "currency_amount": r"32B\s*:\s*Foreign Currency & amount\s*:\s*([A-Z ]*\d+[^\n]+)",
    "available_with": r"41D\s*:\s*AVAILABLE.*?:\s*([^\n]+)",
    "drawee": r"42A\s*:\s*DRAWEE\s*:\s*([^\n]+)",
    "drafts_at": r"42C\s*:\s*DRAFTS AT\s*:\s*([^\n]+)",
    "partial_shipments": r"43P\s*:\s*PARTIAL SHIPMENTS\s*:\s*([A-Z]+)",
    "transshipment": r"43T\s*:\s*TRANSHIPMENT\s*:\s*([A-Z]+)",
    "port_of_loading": r"44E:\s*PORT OF LOADING.*?:\s*([A-Za-z ,]+)",
    "port_of_discharge": r"44F:\s*PORT OF DISCHARGE.*?:\s*([A-Za-z ,]+)",
    "latest_date_of_shipment": r"44C:\s*LATEST DATE OF SHIPMENT\s*:\s*([0-9\-]+)",
    "description_of_goods": r"45A\s*:\s*DESCRIPTION OF GOODS\s*:\s*([\s\S]*?)46A",
    "documents_required": r"46A:\s*DOCUMENTS REQUIRED\s*([\s\S]*?)47A",
    "additional_conditions": r"47A\s*:\s*ADDITIONAL CONDITIONS\s*:\s*([\s\S]*?)71B",
    "charges": r"71B\s*:\s*CHARGES\s*:\s*([\s\S]*?)48:",
    "presentation_period": r"48:\s*PERIOD FOR PRESENTATION.*?(\d+\s*DAYS.*?)49:",
    "confirmation": r"49:\s*CONFIRMATION:\s*([A-Z/ ]+)",
    "instructions_to_bank": r"78:\s*INSTRUCTIONS TO THE NEGOTIATING BANK\s*([\s\S]*?)57A",
    "advise_through": r"57A:\s*Advise through\s*:\s*([\s\S]*?)BENEFICIARY BANKER",
    "beneficiary_bank": r"BENEFICIARY BANKER[’'S]* NAME.*?:?\s*([\s\S]*?)$",
}

# ---------------------------
# Extract text from PDF
# ---------------------------
def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    text = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text.append(page_text)
    return "\n".join(text)

# ---------------------------
# Extract data with regex
# ---------------------------
def extract_form_data(file_bytes: bytes, filename: str):
    if not filename.lower().endswith(".pdf"):
        return {"error": "Only PDF files are supported"}

    full_text = extract_text_from_pdf(file_bytes)
    normalized_text = re.sub(r"\s+", " ", full_text)

    extracted_data = {}
    for field, pattern in FIELD_PATTERNS.items():
        match = re.search(pattern, normalized_text, re.IGNORECASE)
        if match:
            if len(match.groups()) > 1:
                extracted_data[field] = " | ".join([g.strip() for g in match.groups() if g])
            else:
                extracted_data[field] = match.group(1).strip()
        else:
            extracted_data[field] = "Not Found"

    return extracted_data

# ---------------------------
# API endpoint
# ---------------------------
@app.post("/extract-form/")
async def extract_form(file: UploadFile = File(...)):
    file_bytes = await file.read()
    extracted_data = extract_form_data(file_bytes, file.filename)
    return JSONResponse(content=extracted_data)
