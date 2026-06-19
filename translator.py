import requests
from typing import Optional

# IndicTrans2 API
INDICTRANS2_API_URL = "https://api.dhruva.ai4bharat.org/services/inference/translation"

INDICTRANS2_LANG_CODES = {
    "Hindi":   "hin_Deva",
    "Tamil":   "tam_Taml",
    "Bengali": "ben_Beng",
    "Telugu":  "tel_Telu",
    "Marathi": "mar_Deva",
    "Gujarati":"guj_Gujr",
    "Kannada": "kan_Knda",
    "Odia":    "ory_Orya",
    "Punjabi": "pan_Guru",
    "Urdu":    "urd_Arab",
}

ENGLISH_CODE = "eng_Latn"

HELSINKI_MODELS = {
    "Hindi":   ("Helsinki-NLP/opus-mt-hi-en",  "Helsinki-NLP/opus-mt-en-hi"),
    "Tamil":   ("Helsinki-NLP/opus-mt-ta-en",  "Helsinki-NLP/opus-mt-en-ta"),
    "Bengali": ("Helsinki-NLP/opus-mt-bn-en",  "Helsinki-NLP/opus-mt-en-bn"),
    "Telugu":  ("Helsinki-NLP/opus-mt-te-en",  "Helsinki-NLP/opus-mt-en-mul"),
    "Marathi": ("Helsinki-NLP/opus-mt-mr-en",  "Helsinki-NLP/opus-mt-en-mr"),
    "Gujarati":("Helsinki-NLP/opus-mt-gu-en",  "Helsinki-NLP/opus-mt-en-gu"),
    "Kannada": ("Helsinki-NLP/opus-mt-kn-en",  "Helsinki-NLP/opus-mt-en-mul"),
    "Odia":    ("Helsinki-NLP/opus-mt-or-en",  "Helsinki-NLP/opus-mt-en-mul"),
    "Punjabi": ("Helsinki-NLP/opus-mt-pa-en",  "Helsinki-NLP/opus-mt-en-pa"),
    "Urdu":    ("Helsinki-NLP/opus-mt-ur-en",  "Helsinki-NLP/opus-mt-en-ur"),
}

# IndicTrans2
def translate_indictrans2(text: str, src_lang: str, tgt_lang: str, api_key: str) -> Optional[str]:
    try:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        }

        payload = {
            "input": [{"source": text}],
            "config": {
                "serviceId": "ai4bharat/indictrans2-indic-en-gpu--t4",
                "language": {
                    "sourceLanguage": src_lang,
                    "targetLanguage": tgt_lang,
                },
            },
        }

        response = requests.post(
            INDICTRANS2_API_URL,
            json=payload,
            headers=headers,
            timeout=15
        )

        if response.status_code == 200:
            data = response.json()

            output = data.get("output", [])
            if output and "target" in output[0]:
                return output[0]["target"]

        return None

    except Exception:
        return None


# Helsinki via HuggingFace
def translate_helsinki(text: str, model_name: str, hf_token: str) -> Optional[str]:
    try:
        api_url = f"https://api-inference.huggingface.co/models/{model_name}"
        headers = {"Authorization": f"Bearer {hf_token}"}

        response = requests.post(
            api_url,
            headers=headers,
            json={"inputs": text},
            timeout=20
        )

        if response.status_code != 200:
            return None

        result = response.json()

        if isinstance(result, list) and len(result) > 0:
            return result[0].get("translation_text")

        return None

    except Exception:
        return None


# Native → English
def to_english(text: str, language: str, indictrans_key: str = "", hf_token: str = "") -> str:
    if language == "English":
        return text

    # IndicTrans2 (preferred)
    if indictrans_key and language in INDICTRANS2_LANG_CODES:
        src = INDICTRANS2_LANG_CODES[language]
        result = translate_indictrans2(text, src, ENGLISH_CODE, indictrans_key)
        if result:
            return result

    # Helsinki fallback
    if hf_token and language in HELSINKI_MODELS:
        model_name = HELSINKI_MODELS[language][0]
        result = translate_helsinki(text, model_name, hf_token)
        if result:
            return result

    return text

# English → Native
def to_native(text: str, language: str, indictrans_key: str = "", hf_token: str = "") -> str:
    if language == "English":
        return text

    # IndicTrans2
    if indictrans_key and language in INDICTRANS2_LANG_CODES:
        tgt = INDICTRANS2_LANG_CODES[language]
        result = translate_indictrans2(text, ENGLISH_CODE, tgt, indictrans_key)
        if result:
            return result

    # Helsinki
    if hf_token and language in HELSINKI_MODELS:
        model_name = HELSINKI_MODELS[language][1]
        result = translate_helsinki(text, model_name, hf_token)
        if result:
            return result

    return text