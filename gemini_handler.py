from PIL import Image
import io
import base64
import requests



# Gemini
GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-1.5-flash",
]

#  Gemini 
def chat_with_gemini(api_key: str, question: str, topic: str = "General", chat_history=None) -> str:
    """
    Calls Gemini via direct REST API using requests.
    Avoids google-genai SDK routing/allowlist issues.
    """
    if not api_key:
        return "GEMINI_AUTH: API key missing"
    try:
        history = ""
        if chat_history is None:
            chat_history = []

        for msg in chat_history[-4:]:
            role = "User" if msg.get("role") == "user" else "Assistant"
            history += f"{role}: {msg.get('content', '')[:150]}\n"

        prompt = f"""You are a knowledgeable AI assistant like ChatGPT. Answer ANY question clearly.
Topic: {topic}. Give a helpful accurate answer in 4-6 sentences.

{history}User: {question}
Assistant:"""

        last_err = ""
        for model in GEMINI_MODELS:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                response = requests.post(
                    url,
                    headers={"Content-Type": "application/json"},
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                    timeout=20,
                )
                if response.status_code == 200:
                    data = response.json()
                    candidates = data.get("candidates", [])

                    if not candidates:
                        continue

                    text = (
                        candidates[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                    )

                    if text:
                        return text.strip()
                last_err = f"{response.status_code}: {response.text[:300]}"
                if response.status_code == 429:
                    return f"GEMINI_QUOTA: {last_err}"
                if response.status_code in [401, 403]:
                    return f"GEMINI_AUTH: Invalid API key — {last_err}"
                if response.status_code == 404:
                    continue  # try next model
            except requests.Timeout:
                last_err = "timeout"
                continue
            except Exception as e:
                last_err = str(e)
                continue

        return f"GEMINI_ERROR: All models failed. Last: {last_err}"

    except Exception as e:
        return f"GEMINI_ERROR: {str(e)}"


# Groq
GROQ_MODELS = [
    "llama-3.1-8b-instant",
    "llama-3.3-70b-versatile",
    "mistral-saba-24b",
    "gemma2-9b-it",
]

def _groq_call(api_key: str, prompt: str, max_tokens: int = 400) -> str:
    """Internal Groq call — tries all models, returns answer or GROQ_ERROR."""
    last_err = ""
    for model in GROQ_MODELS:
        try:
            response = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": max_tokens,
                    "temperature": 0.6,
                },
                timeout=20,
            )
            if response.status_code == 200:
                data = response.json()

                choices = data.get("choices", [])
                if choices:
                    return choices[0]["message"]["content"].strip()

                continue
            last_err = f"{response.status_code} - {response.text[:200]}"
            if response.status_code in [400, 404]:
                continue  # model issue, try next
            if response.status_code == 429:
                return f"GROQ_QUOTA: Rate limit hit"
            return f"GROQ_ERROR: {last_err}"
        except requests.Timeout:
            last_err = "timeout"
            continue
        except Exception as e:
            last_err = str(e)
            continue
    return f"GROQ_ERROR: All models failed. Last: {last_err}"

def chat_with_groq(api_key: str, question: str, topic: str = "General", chat_history=None) -> str:
    if not api_key:
        return "GROQ_AUTH: API key missing"
    history = ""

    if chat_history is None:
        chat_history = []

    for msg in chat_history[-4:]:
        role = "user" if msg.get("role") == "user" else "assistant"
        history += f"{role}: {msg.get('content', '')[:150]}\n"

    prompt = f"""You are a knowledgeable AI assistant. Answer ANY question clearly and helpfully.
Topic: {topic}. Give an accurate answer in 4-6 sentences.

{history}User: {question}
Assistant:"""

    return _groq_call(api_key, prompt, max_tokens=400)


def describe_image_with_groq(api_key: str, question: str, topic: str, image_b64: str) -> str:
    """Describe image using Groq Vision — tries current active vision models."""
    if not api_key:
        return "GROQ_VISION_ERROR: API key missing"

    q = question if question else "Describe this image in detail and explain the key concept shown."
    prompt = f"""You are a helpful teacher analyzing an image for a student.
Topic context: {topic}
Student's question: {q}

Please:
1. Describe what you see in the image
2. Answer the student's question clearly
3. Explain the key concept in simple terms
4. Give a real-life example if helpful
Keep your answer clear and educational (5-6 sentences)."""

    vision_models = [
        "meta-llama/llama-4-maverick-17b-128e-instruct", # primary
        "meta-llama/llama-4-scout-17b-16e-instruct",     # fallback
    ]

    last_err = ""
    for model in vision_models:
        try:
            response = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": model,
                    "messages": [{
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_b64}"
                                }
                            },
                            {
                                "type": "text",
                                "text": prompt
                            },
                        ]
                    }],
                    "max_tokens": 800,
                    "temperature": 0.4,
                },
                timeout=30,
            )
            if response.status_code == 200:
                data = response.json()

                choices = data.get("choices", [])
                if choices:
                    return choices[0]["message"]["content"].strip()

                continue
            last_err = f"{response.status_code}: {response.text[:300]}"
            if response.status_code in [400, 404]:
                continue  # try next model
            if response.status_code == 429:
                return f"GROQ_VISION_ERROR: Rate limit hit — {last_err}"
        except requests.Timeout:
            last_err = "Request timed out"
            continue
        except Exception as e:
            last_err = str(e)
            continue

    return f"GROQ_VISION_ERROR: All vision models failed. Last error: {last_err}"


# HuggingFace
HF_MODELS = [
    "microsoft/Phi-3-mini-4k-instruct",
    "HuggingFaceH4/zephyr-7b-beta",
    "mistralai/Mistral-7B-Instruct-v0.3",
    "google/flan-t5-large",
]

def chat_with_huggingface(hf_token: str, question: str, topic: str = "General") -> str:
    if not hf_token:
        return "HF_AUTH: Token missing"
    prompt = f"Answer this question clearly in 4-5 sentences.\nTopic: {topic}\nQuestion: {question}\nAnswer:"

    for model in HF_MODELS:
        try:
            response = requests.post(
                f"https://api-inference.huggingface.co/models/{model}",
                headers={"Authorization": f"Bearer {hf_token}"},
                json={
                    "inputs": prompt,
                    "parameters": {"max_new_tokens": 300, "temperature": 0.6, "return_full_text": False},
                },
                timeout=25,
            )
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, dict) and data.get("error"):
                    continue
                text = ""
                if isinstance(data, list) and data:
                    text = data[0].get("generated_text", "").strip()
                elif isinstance(data, dict):
                    text = data.get("generated_text", "").strip()
                if text and len(text) > 20:
                    return text
            if response.status_code in [503, 504]:
                continue  # model loading
        except requests.Timeout:
            continue
        except Exception:
            continue

    return "HF_ERROR: All HuggingFace models unavailable"


# HuggingFace Vision models
HF_VISION_MODELS = [
    "Salesforce/blip-image-captioning-large",   # best for image captioning
    "Salesforce/blip-image-captioning-base",    # lighter fallback
    "nlpconnect/vit-gpt2-image-captioning",     # reliable fallback
]

def describe_image_with_huggingface(hf_token: str, image: Image.Image, question: str = "", topic: str = "General") -> str:
    """
    Use HuggingFace vision models to caption/describe image.
    Then uses a text model to answer the question about it.
    """
    if not hf_token:
        return "HF_VISION_ERROR: Token missing"
    image = image.convert("RGB")

    MAX_SIZE = (1024, 1024)
    image.thumbnail(MAX_SIZE)

    img_buffer = io.BytesIO()
    image.save(img_buffer, format="PNG")
    img_bytes = img_buffer.getvalue()

    caption = ""

    # Step 1: Get image caption using vision model
    for model in HF_VISION_MODELS:
        try:
            response = requests.post(
                f"https://api-inference.huggingface.co/models/{model}",
                headers={"Authorization": f"Bearer {hf_token}"},
                data=img_bytes,
                timeout=25,
            )
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, dict) and data.get("error"):
                    continue
                if isinstance(data, list) and data:
                    caption = data[0].get("generated_text", "").strip()
                elif isinstance(data, dict):
                    caption = data.get("generated_text", "").strip()
                if caption and len(caption) > 5:
                    break
            if response.status_code in [503, 504]:
                continue  # model loading
        except Exception:
            continue

    if not caption:
        return "HF_VISION_ERROR: Could not caption image"

    # Step 2: Use caption + question to generate full explanation
    if question:
        full_prompt = f"An image shows: {caption}\nTopic: {topic}\nStudent question: {question}\nExplain clearly in 4-5 sentences:"
    else:
        full_prompt = f"An image shows: {caption}\nTopic: {topic}\nExplain what this image shows and its key concept in 4-5 sentences for a student:"

    explanation = chat_with_huggingface(hf_token, full_prompt, topic)
    if explanation and not explanation.startswith("HF_ERROR"):
        return f"📷 Image caption: *{caption}*\n\n{explanation}"

    # If text model fails, at least return caption
    return f"📷 Image shows: {caption}"


def analyze_image(
    image: Image.Image,
    question: str = "",
    topic: str = "General",
    groq_key: str = "",
    hf_token: str = "",
) -> str:
    image = image.convert("RGB")

    MAX_SIZE = (1024, 1024)
    image.thumbnail(MAX_SIZE)

    img_buffer = io.BytesIO()
    image.save(img_buffer, format="PNG")
    img_bytes = img_buffer.getvalue()
    img_b64 = base64.b64encode(img_bytes).decode("utf-8")

    prompt_text = (
        f"Explain this image clearly for a student. Topic: {topic}. Question: '{question}'. Answer in 4-5 sentences."
        if question else
        "Describe this image and explain the key concept for a student in 4-5 sentences."
    )

    errors = []

    # 1. Try Groq Vision
    if groq_key:
        groq_result = describe_image_with_groq(groq_key, question or prompt_text, topic, img_b64)
        if groq_result and "GROQ_VISION_ERROR" not in groq_result:
            return groq_result
        errors.append(f"Groq Vision: {groq_result}")
    else:
        errors.append("Groq: no key provided")

    # 2. Try HuggingFace Vision
    if hf_token:
        hf_result = describe_image_with_huggingface(hf_token, image, question, topic)
        if hf_result and "HF_VISION_ERROR" not in hf_result and "HF_ERROR" not in hf_result:
            return hf_result
        errors.append(f"HuggingFace Vision: {hf_result}")
    else:
        errors.append("HuggingFace: no token provided")

    error_detail = " | ".join(errors)
    return f"❌ Image analysis failed.\n\nDetails: {error_detail}"


def analyze_image_with_gemini(
    api_key: str, image: Image.Image,
    question: str = "", topic: str = "General",
    groq_key: str = "", hf_token: str = ""
) -> str:
    """Backward compat wrapper — routes to analyze_image() skipping Gemini."""
    return analyze_image(image, question, topic, groq_key, hf_token)


def init_gemini(api_key: str): pass
def init_groq(api_key: str): pass