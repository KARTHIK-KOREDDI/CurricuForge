import os
from huggingface_hub import InferenceClient


def generate_curriculum(api_key: str, subject: str, audience: str,
                        duration: str, additional_instructions: str) -> str:
    if not api_key:
        return "Error: Hugging Face API Key is required."

    model_id = "Qwen/Qwen2.5-7B-Instruct"
    try:
        client = InferenceClient(model=model_id, token=api_key)
        prompt = f"""You are an expert instructional designer. Create a detailed, structured curriculum:

Subject/Topic: {subject}
Target Audience: {audience}
Duration: {duration}
Additional Instructions: {additional_instructions}

Format with markdown. Include:
1. Course Overview and Objectives
2. Weekly/Module breakdown with topics and activities
3. Assessment strategies
4. Recommended learning resources (Must include specific, high-quality books and useful websites for self-study)

Begin with the curriculum directly."""

        messages = [{"role": "user", "content": prompt}]
        response = client.chat_completion(messages=messages, max_tokens=2048, temperature=0.7)
        return response.choices[0].message.content

    except Exception as e:
        err = str(e)
        if "getaddrinfo" in err or "11001" in err or "Name or service not known" in err:
            return (
                "⚠️ **Network Error**: Unable to reach the Hugging Face API.\n\n"
                "**Possible causes:**\n"
                "- No internet connection\n"
                "- Firewall or proxy blocking outbound connections\n"
                "- DNS resolution issue\n\n"
                "**Fix:** Check your internet connection and try again. "
                "If behind a corporate proxy, configure proxy settings."
            )
        return f"⚠️ **API Error:**\n\n{err}"
