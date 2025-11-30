import gradio as gr
import os

demo = None  # allows restart without crashing

def start_game(main_loop, share=False):
    """Start or restart the Gradio chat interface."""
    global demo

    # If the demo is already running, close it before starting again
    if demo is not None:
        try:
            demo.close()
        except Exception:
            pass

    demo = gr.ChatInterface(
        fn=main_loop,
        chatbot=gr.Chatbot(
            height=250,
            placeholder="Type 'start game' to begin your adventure...",
            type="messages",  # ✅ new style
        ),
        textbox=gr.Textbox(
            placeholder="What do you do next?",
            container=False,
            scale=7,
        ),
        title="AI RPG",
        theme="soft",
        examples=["Look around", "Continue the story"],
        cache_examples=False,
    )

    demo.launch(share=share, server_name="0.0.0.0")


# --- Example main game loop ---
def test_main_loop(message, history):
    """Simple test function that echoes what the player types."""
    return f"Entered Action: {message}"


if __name__ == "__main__":
    start_game(test_main_loop)
