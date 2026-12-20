"""Manual smoke check: run `python test_llm.py` after adding GROQ_API_KEY to backend/.env."""
from app.ai.llm_client import ask_chat


def main():
    response = ask_chat([
        {"role": "system", "content": "You are CounterCase, a skeptical business opponent."},
        {"role": "user", "content": "I want to build a food delivery app exclusively for college students."},
    ])
    print("\nCOUNTERCASE RESPONSE:\n")
    print(response)


if __name__ == "__main__":
    main()
