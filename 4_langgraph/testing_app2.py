import gradio as gr
from testingexecution2 import testing_execution


# ---------------------------
# Setup Sidekick
# ---------------------------
async def setup():
    sidekick = testing_execution()
    await sidekick.setup()
    return sidekick


# ---------------------------
# Process Message
# ---------------------------
async def process_message(sidekick, message, success_criteria, history):

    # Initialize sidekick if needed
    if sidekick is None:
        sidekick = testing_execution()
        await sidekick.setup()

    # Initialize history
    if history is None:
        history = []

    # Run LangGraph agent
    result = await sidekick.run_superstep(
        message,
        success_criteria,
        history
    )

    # ✅ Direct structured output (NO indexing)
    answer = result.get("answer", "No response generated")
    feedback = result.get("feedback", "No feedback")

    bot_msg = f"{answer}\n\n🧾 {feedback}"

    # Update chat history
    history.append({
        "role": "user",
        "content": message
    })

    history.append({
        "role": "assistant",
        "content": bot_msg
    })

    return history, sidekick, ""


# ---------------------------
# Reset App
# ---------------------------
async def reset():
    sidekick = testing_execution()
    await sidekick.setup()
    return "", "", [], sidekick


# ---------------------------
# Cleanup Resources
# ---------------------------
def free_resources(sidekick):
    print("Cleaning resources...")
    try:
        if sidekick:
            sidekick.cleanup()
    except Exception as e:
        print(f"Cleanup error: {e}")


# ---------------------------
# UI
# ---------------------------
with gr.Blocks(
    title="Sidekick",
    theme=gr.themes.Default(primary_hue="emerald")
) as ui:

    gr.Markdown("# 🧠 Sidekick Personal Co-Worker")

    # State
    sidekick = gr.State(value=None, delete_callback=free_resources)

    chatbot = gr.Chatbot(label="Sidekick", height=400)

    with gr.Row():
        message = gr.Textbox(
            placeholder="Ask Sidekick to perform a task...",
            show_label=False,
            scale=3
        )

        success_criteria = gr.Textbox(
            placeholder="Success criteria (optional)",
            show_label=False,
            scale=2
        )

    with gr.Row():
        go_button = gr.Button("Go!", variant="primary")
        reset_button = gr.Button("Reset", variant="stop")

    # ---------------------------
    # Initialize sidekick on load
    # ---------------------------
    ui.load(
        setup,
        inputs=[],
        outputs=[sidekick]
    )

    # ---------------------------
    # Submit via Enter
    # ---------------------------
    message.submit(
        process_message,
        inputs=[sidekick, message, success_criteria, chatbot],
        outputs=[chatbot, sidekick, message]
    )

    # ---------------------------
    # Submit via Button
    # ---------------------------
    go_button.click(
        process_message,
        inputs=[sidekick, message, success_criteria, chatbot],
        outputs=[chatbot, sidekick, message]
    )

    # ---------------------------
    # Reset
    # ---------------------------
    reset_button.click(
        reset,
        inputs=[],
        outputs=[message, success_criteria, chatbot, sidekick]
    )


# ---------------------------
# Launch
# ---------------------------
ui.launch(inbrowser=True)