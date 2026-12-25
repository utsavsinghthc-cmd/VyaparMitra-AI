import os, time, requests
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
API_KEY=(os.getenv("WATSONX_API_KEY") or "").strip()
PROJECT_ID=(os.getenv("WATSONX_PROJECT_ID") or "").strip()
BASE_URL=os.getenv("WATSONX_URL","https://au-syd.ml.cloud.ibm.com").rstrip("/")
MODEL_ID=os.getenv("WATSONX_MODEL_ID","meta-llama/llama-3-3-70b-instruct").strip()
_cached_token=None
_token_expiry=0
class WatsonxError(Exception): pass
def get_token():
    global _cached_token,_token_expiry
    if not API_KEY: raise WatsonxError("WATSONX_API_KEY .env file mein missing hai.")
    if _cached_token and time.time() < _token_expiry-60: return _cached_token
    try:
        r=requests.post("https://iam.cloud.ibm.com/identity/token",
          headers={"Content-Type":"application/x-www-form-urlencoded"},
          data={"grant_type":"urn:ibm:params:oauth:grant-type:apikey","apikey":API_KEY},timeout=30)
    except requests.RequestException as e: raise WatsonxError("IBM IAM network error: "+str(e))
    if r.status_code != 200: raise WatsonxError(f"IAM authentication failed ({r.status_code}): {r.text[:350]}")
    j=r.json(); _cached_token=j["access_token"]; _token_expiry=time.time()+int(j.get("expires_in",3600))
    return _cached_token
def ask_watsonx(prompt):
    if not PROJECT_ID: raise WatsonxError("WATSONX_PROJECT_ID .env mein missing hai.")
    payload={"model_id":MODEL_ID,"project_id":PROJECT_ID,
             "messages":[{"role":"user","content":prompt}],
             "max_tokens":750,"temperature":0.35}
    try:
        r=requests.post(f"{BASE_URL}/ml/v1/text/chat?version=2024-10-08",
          headers={"Authorization":"Bearer "+get_token(),"Content-Type":"application/json","Accept":"application/json"},
          json=payload,timeout=90)
    except requests.Timeout: raise WatsonxError("watsonx request timeout ho gaya.")
    except requests.RequestException as e: raise WatsonxError("watsonx network error: "+str(e))
    if r.status_code != 200: raise WatsonxError(f"watsonx request failed ({r.status_code}): {r.text[:500]}")
    data=r.json()
    try: return data["choices"][0]["message"]["content"]
    except (KeyError,IndexError,TypeError): raise WatsonxError("IBM response format unexpected: "+str(data)[:350])
