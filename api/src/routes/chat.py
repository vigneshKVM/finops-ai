import os
import sys
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db import execute_query, execute_write
from middleware.auth import get_current_user

router = APIRouter(prefix="/chat", tags=["chat"])

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


class CreateThreadRequest(BaseModel):
    title: str = "New conversation"


class SendMessageRequest(BaseModel):
    content: str


@router.post("/threads")
def create_thread(body: CreateThreadRequest, user=Depends(get_current_user)):
    """Creates a new chat thread."""
    result = execute_write(
        "INSERT INTO chat_threads (tenant_id, user_id, title) VALUES (%s, %s, %s) RETURNING id, title, created_at",
        (user["tenant_id"], user["user_id"], body.title)
    )
    return result[0]


@router.get("/threads")
def list_threads(user=Depends(get_current_user)):
    """Lists all chat threads for this user."""
    return execute_query(
        """
        SELECT id, title, created_at
        FROM chat_threads
        WHERE tenant_id = %s AND user_id = %s
        ORDER BY created_at DESC
        """,
        (user["tenant_id"], user["user_id"])
    )


@router.get("/threads/{thread_id}/messages")
def get_messages(thread_id: str, user=Depends(get_current_user)):
    """Returns all messages in a thread."""
    # Verify thread belongs to this user
    threads = execute_query(
        "SELECT id FROM chat_threads WHERE id = %s AND tenant_id = %s AND user_id = %s",
        (thread_id, user["tenant_id"], user["user_id"])
    )
    if not threads:
        raise HTTPException(status_code=404, detail="Thread not found")

    return execute_query(
        "SELECT id, role, content, created_at FROM chat_messages WHERE thread_id = %s ORDER BY created_at ASC",
        (thread_id,)
    )


@router.post("/threads/{thread_id}/messages")
def send_message(thread_id: str, body: SendMessageRequest, user=Depends(get_current_user)):
    """
    Receives a user message, queries the tenant's financial data,
    sends context + question to GPT-4o, and returns the answer.

    This is SQL-based RAG (Retrieval Augmented Generation):
        1. Parse the question for financial entities
        2. Run SQL queries to retrieve relevant records
        3. Send records + question to GPT-4o
        4. Return the answer with citations

    Why not streaming here?
        Streaming (SSE) adds complexity. We start with a simple request/response
        and add streaming in a later iteration when the frontend needs it.
    """
    tenant_id = user["tenant_id"]

    # Verify thread ownership
    threads = execute_query(
        "SELECT id FROM chat_threads WHERE id = %s AND tenant_id = %s AND user_id = %s",
        (thread_id, tenant_id, user["user_id"])
    )
    if not threads:
        raise HTTPException(status_code=404, detail="Thread not found")

    # Save the user message
    execute_write(
        "INSERT INTO chat_messages (thread_id, tenant_id, role, content) VALUES (%s, %s, 'user', %s)",
        (thread_id, tenant_id, body.content)
    )

    # Retrieve relevant financial data for context
    context = _retrieve_context(tenant_id, body.content)

    # Build message history for the LLM
    history = execute_query(
        "SELECT role, content FROM chat_messages WHERE thread_id = %s ORDER BY created_at ASC",
        (thread_id,)
    )

    messages = [
        {
            "role": "system",
            "content": f"""You are a finance operations assistant for an Indian business.
Answer questions about their financial records clearly and specifically.
Always cite the specific invoice numbers, amounts, and dates from the data provided.
If the data doesn't contain enough information to answer, say so explicitly.

Here is the relevant financial data for this query:
{context}
"""
        }
    ]

    # Add conversation history
    for msg in history:
        messages.append({"role": msg["role"], "content": msg["content"]})

    # Call GPT-4o
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        temperature=0.3,
        max_tokens=500,
    )

    answer = response.choices[0].message.content
    tokens_used = response.usage.total_tokens

    # Save the assistant reply
    execute_write(
        "INSERT INTO chat_messages (thread_id, tenant_id, role, content, tokens_used) VALUES (%s, %s, 'assistant', %s, %s)",
        (thread_id, tenant_id, answer, tokens_used)
    )

    return {"content": answer, "tokens_used": tokens_used}


def _retrieve_context(tenant_id: str, question: str) -> str:
    """
    Runs SQL queries to fetch relevant financial records for the question.
    Returns a formatted string to include in the LLM prompt.

    This is the SQL retrieval step of our RAG pipeline.
    We always fetch recent mismatches and invoices — they're the most
    commonly asked about records.
    """
    # Recent mismatches
    mismatches = execute_query(
        """
        SELECT mr.match_status, mr.amount_difference, mr.ai_explanation,
               i.invoice_number, i.vendor_name, i.total_amount, i.issue_date
        FROM match_results mr
        LEFT JOIN invoices i ON i.id = mr.invoice_id
        WHERE mr.tenant_id = %s AND mr.match_status != 'matched'
        ORDER BY mr.created_at DESC
        LIMIT 10
        """,
        (tenant_id,)
    )

    # Recent invoices
    invoices = execute_query(
        """
        SELECT invoice_number, vendor_name, total_amount, issue_date, due_date
        FROM invoices
        WHERE tenant_id = %s
        ORDER BY created_at DESC
        LIMIT 10
        """,
        (tenant_id,)
    )

    context_parts = []

    if mismatches:
        context_parts.append("RECENT MISMATCHES:")
        for m in mismatches:
            context_parts.append(
                f"  - Invoice {m['invoice_number']} from {m['vendor_name']}: "
                f"status={m['match_status']}, amount={m['total_amount']}, "
                f"difference={m['amount_difference']}"
            )

    if invoices:
        context_parts.append("\nRECENT INVOICES:")
        for inv in invoices:
            context_parts.append(
                f"  - {inv['invoice_number']} | {inv['vendor_name']} | "
                f"₹{inv['total_amount']} | {inv['issue_date']}"
            )

    return "\n".join(context_parts) if context_parts else "No financial records found."
