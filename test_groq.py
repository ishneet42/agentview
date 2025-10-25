#!/usr/bin/env python3
"""
Quick test to verify Groq API key works
"""
import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# Initialize Groq client
api_key = os.getenv("GROQ_API_KEY")
print(f"API Key: {api_key[:20]}...")

client = Groq(api_key=api_key)

# Test with a simple completion
print("\n🧪 Testing Groq API...")
print("=" * 60)

try:
    # Test chat completion
    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "user", "content": "Say 'Groq API is working!' in 5 words"}
        ],
        temperature=0.0,
        max_completion_tokens=50
    )
    
    response = completion.choices[0].message.content
    print(f"✅ SUCCESS!")
    print(f"Response: {response}")
    print()
    print("🎉 Groq API key is valid and working!")
    print()
    print("Ready to use Groq Whisper for ultra-fast speech-to-text!")
    print("⚡ Expected latency: <100ms")
    print()
    
except Exception as e:
    print(f"❌ ERROR: {e}")
    print()
    print("Please check your API key in .env file")

print("=" * 60)
