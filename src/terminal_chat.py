"""
python ./src/terminal_chat.py
"""
from utils.image_prompter import ImagePrompter

def main():
    prompter = ImagePrompter(
        system_prompt="You are a helpful AI assistant",
        model_name="gpt-4o-mini",
    )
    
    playing = True
    while playing:
        user_input = input("Enter your message (or 'exit' to quit): ")
        if user_input.lower() == 'exit':
            playing = False
            continue
        message_dicts = [{"role": "user", "content": user_input}]
        response = prompter.get_completion([message_dicts])
        response = response[0]["content"]
        print("AI Response:", response)

if __name__ == "__main__":
    main()
