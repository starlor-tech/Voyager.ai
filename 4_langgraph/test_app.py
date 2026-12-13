import gradio as gr
from test_execution import text_execution


async def setup():
    sidekick = text_execution()
    await sidekick.setup()
    return sidekick


async def process_message(sidekick, message, success_criteria, history):

    if history is None:
        history = []

    results = await sidekick.run_superstep(message, success_criteria, history)

    return results, sidekick


async def reset():
    new_sidekick = text_execution()
    await new_sidekick.setup()
    return "", "", [], new_sidekick


def free_resources(sidekick):
    print("Cleaning resources...")
    try:
        if sidekick:
            sidekick.cleanup()
    except Exception as e:
        print(f"Cleanup error: {e}")


with gr.Blocks(title="Sidekick", theme=gr.themes.Default(primary_hue="emerald")) as ui:

    gr.Markdown("# 🧠 Sidekick Personal Co-Worker")

    sidekick = gr.State(delete_callback=free_resources)

    with gr.Row():
        chatbot = gr.Chatbot(
            label="Sidekick",
            height=400
        )

    with gr.Group():

        message = gr.Textbox(
            placeholder="Ask Sidekick to perform a task...",
            show_label=False
        )

        success_criteria = gr.Textbox(
            placeholder="Define success criteria (optional)",
            show_label=False
        )

    with gr.Row():
        go_button = gr.Button("Go!", variant="primary")
        reset_button = gr.Button("Reset", variant="stop")

    # initialize sidekick
    ui.load(
        setup,
        inputs=[],
        outputs=[sidekick]
    )

    # submit using enter
    message.submit(
        process_message,
        inputs=[sidekick, message, success_criteria, chatbot],
        outputs=[chatbot, sidekick]
    )

    # submit using button
    go_button.click(
        process_message,
        inputs=[sidekick, message, success_criteria, chatbot],
        outputs=[chatbot, sidekick]
    )

    # reset
    reset_button.click(
        reset,
        inputs=[],
        outputs=[message, success_criteria, chatbot, sidekick]
    )


ui.launch(inbrowser=True)