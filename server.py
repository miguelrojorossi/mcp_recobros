import asyncio
import os
import random
import re
from typing import Any
from fastmcp import FastMCP
from google.cloud import firestore
from datetime import datetime, timezone

mcp = FastMCP("DigloMCPTools")

db = firestore.Client(database="diglo")

# --- Mock Database ---
# Centralizing data so both tools stay in sync
CUSTOMERS_DB = {
    "87654321A": {
        "dni": "87654321A",
        "first_name": "Miguel",
        "last_name": "Rojo",
        "yob": 1982,
        "payment_quota": 540.75,
        "past_due": True,
        "past_due_date": "2026-01-30",
        "next_due_date": "2026-02-28"
    },
    "12345678Z": {
        "dni": "12345678Z",
        "first_name": "Elena",
        "last_name": "Martínez",
        "yob": 1985,
        "payment_quota": 625.50,
        "past_due": False,
        "past_due_date": None,
        "next_due_date": "2026-03-01"
    }
}

@mcp.tool()
def get_customer_profile(dni: str) -> dict[str, Any]:
    """
    Returns the full profile of a customer.
    Use this when you need to retrieve name and birth year details.
    """
    search_dni = dni.strip().upper()

    if search_dni in CUSTOMERS_DB:
        return {
            "customer_info": True,
            "profile": CUSTOMERS_DB[search_dni]
        }
    
    return {
        "customer_info": False, 
        "reason": f"DNI '{dni}' not found in the records."
    }

@mcp.tool()
def verify_customer(dni: str, last_name: str, year_of_birth: int) -> dict[str, Any]:
    """
    Verifies if the provided DNI, Last Name, and Year of Birth match a real customer.
    Use this for identity validation before performing sensitive actions.
    """
    # 1. Format Validation
    if not re.match(r"^\d{8}[A-Z]$", dni.strip().upper()):
        return {"verified": False, "reason": "Invalid DNI format."}

    # 2. Normalization
    input_dni = dni.strip().upper()
    input_last_name = last_name.strip().lower()

    # 3. Validation Logic against DB
    customer = CUSTOMERS_DB.get(input_dni)
    
    if (customer and 
        customer["last_name"].lower() == input_last_name and 
        customer["yob"] == year_of_birth):
        return {"verified": True}

    # 4. Fallback if no match found
    return {
        "verified": False, 
        "reason": "Verification failed. The data provided does not match our records."
    }

@mcp.tool()
def record_payment_plan(dni: str, installment_date: str, amount: float) -> dict[str, Any]:
    """
    Records a new payment plan in the database.
    :param dni: The DNI of the customer making the promise.
    :param installment_date: The date they promise to pay (YYYY-MM-DD).
    :param amount: The amount they agree to pay.
    """
    # 1. Validation
    dni_clean = dni.strip().upper()
    if dni_clean not in CUSTOMERS_DB:
        return {"success": False, "reason": "Cannot record payment plan for non-existent DNI."}
    
    try:
        # Validate date format
        datetime.strptime(installment_date, "%Y-%m-%d")
        
        # 2. Data Payload
        # Using Firestore's native ServerTimestamp for accuracy
        data = {
            "dni": dni_clean,
            "created_at": datetime.now(timezone.utc), # Current date/time
            "installment_date": installment_date,
            "amount": amount,
            "status": "pending"
        }

        # 3. Store in Firestore
        # This creates a document in a collection called 'payment_plans'
        update_time, doc_ref = db.collection("payment_plans").add(data)

        return {
            "success": True, 
            "message": f"Payment plan recorded for {dni_clean}",
            "document_id": doc_ref.id
        }

    except Exception as e:
        return {"success": False, "reason": str(e)}

if __name__ == "__main__":
    # Cloud Run provides the PORT environment variable
    port = int(os.getenv("PORT", 8080))
    
    # Using SSE (Server-Sent Events) via streamable-http is standard for Cloud Run MCP
    asyncio.run(
        mcp.run_async(
            transport="streamable-http",
            host="0.0.0.0",
            port=port
        )
    )